from __future__ import annotations

import hashlib
import socket
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
import uvicorn

from app.assistant.bridge import CodexBridge
from app.config import settings
from app.generation.comfy import ComfyClient, ComfyError
from app.generation.contracts import GenerationRequest, ManualEngine
from app.generation.registry import (
    ENGINE_ID,
    MODEL_FILES,
    PROFILE_ID,
    EngineRegistry,
    LoraIndex,
)
from app.generation.service import GenerationService
from app.generation.worker import Worker
from app.main import create_app
from app.persistence.database import Database
from app.persistence.projects import Projects
from app.workspace.errors import WorkspaceError
from app.workspace.contracts import ProjectCreate

from .fixtures.fake_comfy import FakeComfy


@pytest.fixture
def local_generation(tmp_path, monkeypatch):
    root = tmp_path / "comfy-fixture"
    for category, filename, _ in MODEL_FILES:
        file = root / "models" / category / filename
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"FIXTURE")
    monkeypatch.setattr(
        "app.generation.registry.MODEL_FILES",
        tuple((category, filename, 7) for category, filename, _ in MODEL_FILES),
    )
    from app.generation.registry import ENGINE_FILES
    monkeypatch.setitem(ENGINE_FILES, ENGINE_ID, tuple((folder, name, 7) for folder, name, _ in MODEL_FILES))
    fake = FakeComfy(root)
    fake.start()
    try:
        database = Database(tmp_path / "test-data")
        database.initialize()
        client = ComfyClient(root, port=fake.port)
        service = GenerationService(database, EngineRegistry(client))
        worker = Worker(database, client, gpu_probe=lambda _: 31000)
        worker.tick()
        yield fake, database, service, worker
    finally:
        fake.close()


def make_request(database, **fields):
    project = Projects(database).create(
        ProjectCreate(requestId=uuid4(), name="Fixture ARTIFEX", kind="photo")
    )
    return GenerationRequest.model_validate(
        {
            "requestId": uuid4(),
            "projectId": project["id"],
            "profileId": PROFILE_ID,
            "prompt": "Fotografia de teste de uma xícara.",
            **fields,
        }
    )


def test_capabilities_and_no_fallback(local_generation):
    fake, database, service, _ = local_generation
    request = make_request(database)
    assert service.availability()["status"] == "available"
    assert service.registry.select(request)["engineId"] == ENGINE_ID
    assert (
        service.registry.select(
            request.model_copy(
                update={
                    "engineSelection": ManualEngine(mode="manual", engineId=ENGINE_ID)
                }
            )
        )["engineId"]
        == ENGINE_ID
    )

    with pytest.raises(WorkspaceError, match="ENGINE_NOT_QUALIFIED"):
        service.prepare(
            request.model_copy(
                update={
                    "engineSelection": ManualEngine(
                        mode="manual", engineId="qwen_image"
                    )
                }
            )
        )
    with pytest.raises(WorkspaceError, match="PROFILE_UNSUPPORTED"):
        service.prepare(request.model_copy(update={"aspectRatio": "9:16"}))
    lora = request.model_dump() | {
        "loraSelections": [{"loraId": "a" * 64, "strength": 0.8}]
    }
    with pytest.raises(WorkspaceError, match="LORA_NOT_QUALIFIED"):
        service.prepare(GenerationRequest.model_validate(lora))
    fake.disabled_class = "MiniMaxH3ImageConditioning"
    assert service.registry.check(fresh=True)["status"] == "missing_nodes"
    with pytest.raises(WorkspaceError, match="ENGINE_UNAVAILABLE"):
        service.prepare(request)
    fake.disabled_class = None
    fake.version = "0.43.2"
    assert service.registry.check(fresh=True)["status"] == "incompatible_runtime"
    assert not fake.submissions


def test_lora_index_refuses_unbounded_headers_and_preserves_hash(local_generation):
    import json

    fake, _, _, _ = local_generation
    store = fake.root / "models" / "loras"
    store.mkdir()
    metadata = json.dumps(
        {
            "__metadata__": {
                "modelspec.architecture": "other",
                "artifex.model_revision": "earlier",
            }
        }
    ).encode()
    content = len(metadata).to_bytes(8, "little") + metadata + b"fixture"
    (store / "foreign.safetensors").write_bytes(content)
    (store / "invalid.safetensors").write_bytes((9 * 1024**2).to_bytes(8, "little"))
    items = LoraIndex(fake.root).list()
    assert [(item["compatibility"], item["sha256"]) for item in items] == [
        ("incompatible", hashlib.sha256(content).hexdigest())
    ]


def test_wait_for_gpu_and_cancel_without_touching_foreign_queue(local_generation):
    fake, database, service, worker = local_generation
    request = make_request(database)
    job = service.jobs.submit(request, service.registry.select(request))
    foreign_id = str(uuid4())
    fake.queue.append([0, foreign_id, {}, {}, []])
    worker.tick()
    assert service.jobs.get(job["jobId"])["stage"] == "COMFY_QUEUE_BUSY"
    fake.queue.clear()
    worker.gpu_probe = lambda _: 1000
    worker.tick()
    assert service.jobs.get(job["jobId"])["stage"] == "INSUFFICIENT_RESOURCES"
    assert service.jobs.get(job["jobId"])["memory"]["vramFreeMiB"] == 1000
    assert not fake.submissions and not fake.cancellations
    worker.gpu_probe = lambda _: 31000
    worker.tick()
    assert service.jobs.get(job["jobId"])["status"] == "RUNNING"
    fake.queue.append([0, foreign_id, {}, {}, []])
    assert service.jobs.cancel(job["jobId"])["cancellationRequested"]
    worker.tick()
    worker.tick()
    assert service.jobs.get(job["jobId"])["status"] == "CANCELED"
    assert fake.cancellations == [job["jobId"]] and fake.queue[0][1] == foreign_id


def test_worker_reconciles_lost_ack_without_resubmitting(local_generation):
    fake, database, service, worker = local_generation
    request = make_request(database)
    job = service.jobs.submit(request, service.registry.select(request))
    identifier = job["jobId"]
    fake.lose_ack = True
    worker.tick()
    assert service.jobs.get(identifier)["stage"] == "RECONCILING"
    restarted = Worker(database, worker.client, gpu_probe=lambda _: 31000)
    restarted.tick()
    assert service.jobs.get(identifier)["stage"] == "COMFY_PENDING"
    fake.succeed(identifier)
    restarted.tick()
    verified = service.jobs.get(identifier)
    assert verified["status"] == "COMPLETED" and len(fake.submissions) == 1
    assert verified["receipt"]["sha256"] == hashlib.sha256(fake.png).hexdigest()
    assert (
        database.files.root / verified["receipt"]["localRelativePath"]
    ).read_bytes() == fake.png


def test_long_render_waits_for_history_without_resubmission(local_generation, monkeypatch):
    fake, database, service, worker = local_generation
    request = make_request(database)
    job_id = service.jobs.submit(request, service.registry.select(request))["jobId"]
    worker.tick()
    worker.tick()
    with database.transaction(write=True) as conn:
        conn.execute(
            "UPDATE jobs SET updated_at='2020-01-01T00:00:00Z' WHERE id=?", (job_id,)
        )

    def finish_between_reads(prompt_id):
        fake.succeed(prompt_id)
        return None

    with monkeypatch.context() as patch:
        patch.setattr(worker.client, "history", finish_between_reads)
        worker.tick()
    assert service.jobs.get(job_id)["stage"] == "RECONCILING"
    with monkeypatch.context() as patch:

        def offline():
            raise ComfyError("COMFY_UNREACHABLE")

        patch.setattr(worker.client, "runtime", offline)
        patch.setattr("app.generation.worker.RECONCILE_SECONDS", 0)
        worker.tick()
        assert service.jobs.get(job_id)["status"] == "RUNNING"
    worker.tick()
    assert service.jobs.get(job_id)["status"] == "COMPLETED"
    assert len(fake.submissions) == 1


def test_confirmed_missing_prompt_expires_after_grace(local_generation, monkeypatch):
    fake, database, service, worker = local_generation
    request = make_request(database)
    job_id = service.jobs.submit(request, service.registry.select(request))["jobId"]
    worker.tick()
    fake.queue.clear()
    monkeypatch.setattr("app.generation.worker.RECONCILE_SECONDS", 0)
    worker.tick()
    assert service.jobs.get(job_id)["stage"] == "RECONCILING"
    worker.tick()
    assert service.jobs.get(job_id)["error"]["code"] == "COMFY_SUBMISSION_UNCONFIRMED"


def test_worker_rejects_output_outside_owned_subfolder(local_generation):
    fake, database, service, worker = local_generation
    request = make_request(database)
    job = service.jobs.submit(request, service.registry.select(request))
    worker.tick()
    fake.succeed(job["jobId"], invalid_output=True)
    worker.tick()
    done = service.jobs.get(job["jobId"])
    assert (
        done["status"] == "FAILED" and done["error"]["code"] == "COMFY_OUTPUT_INVALID"
    )
    assert worker.assets.list(str(request.projectId), None, None, 10)["items"] == []


@contextmanager
def serve_artifex(database, service, monkeypatch, *, timeline_agent=None):
    monkeypatch.setattr(settings, "bridge_token", "workspace-fixture")
    origin = f"http://127.0.0.1:{settings.web_port}"
    headers = {
        "Host": f"127.0.0.1:{settings.web_port}",
        "Origin": origin,
        "X-Artifex-Bridge-Token": settings.bridge_token,
    }
    fixture = Path(__file__).parent / "fixtures" / "app_server.py"
    api_path = Path(__file__).parents[1]
    launcher = f"import runpy,sys; sys.path.insert(0,{str(api_path)!r}); runpy.run_path({str(fixture)!r},run_name='__main__')"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        bridge = CodexBridge(
            True,
            lambda: (sys.executable, "-c", launcher, "chatgpt"),
            generation=service,
            timeline_agent=timeline_agent,
            port=port,
        )
        app = create_app(
            bridge, data_root=database.files.root, generation_service=service
        )
        api = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="warning", ws="none")
        )
        thread = Thread(target=api.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 5
            while not api.started and monotonic() < deadline:
                sleep(0.03)
            assert api.started
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", headers=headers, timeout=15
            ) as http:
                yield http
        finally:
            api.should_exit = True
            thread.join(timeout=8)


def test_conversation_mcp_worker_and_verified_library(local_generation, monkeypatch):
    fake, database, service, worker = local_generation
    request = make_request(database)
    with serve_artifex(database, service, monkeypatch) as http:
        assert (
            http.get("/v1/capabilities").json()["generation"]["status"] == "available"
        )
        tool = {
            "name": "artifex_create_generation_request",
            "arguments": {"authorizationId": str(request.requestId)},
        }
        assert http.post("/v1/internal/artifex-mcp", json=tool).status_code == 403
        mcp = {"X-Artifex-MCP-Token": service.mcp_token}
        assert (
            http.post("/v1/internal/artifex-mcp", json=tool, headers=mcp).status_code
            == 403
        )

        conversation = str(uuid4())
        payload = {
            "conversationId": conversation,
            "requestId": str(request.requestId),
            "module": "imago",
            "prompt": request.prompt,
            "generation": {
                "projectId": str(request.projectId),
                "profileId": PROFILE_ID,
                "userApproval": True,
            },
        }
        response = http.post("/v1/codex/turns", json=payload)
        assert response.status_code == 202, response.text
        for _ in range(100):
            state = http.get(
                f"/v1/codex/turns/{conversation}/{request.requestId}"
            ).json()
            if state["status"] in {"completed", "failed"}:
                break
            sleep(0.05)
        assert state["status"] == "completed" and state["jobId"], state
        identifier = state["jobId"]
        assert (
            http.post("/v1/internal/artifex-mcp", json=tool, headers=mcp).status_code
            == 403
        )
        assert (
            http.get("/v1/generations", params={"projectId": request.projectId}).json()[
                "items"
            ][0]["status"]
            == "QUEUED"
        )
        worker.tick()
        fake.succeed(identifier)
        worker.tick()
        job = http.get(f"/v1/generations/{identifier}").json()
        assert job["status"] == "COMPLETED" and len(fake.submissions) == 1
        assert fake.submissions[0]["prompt"]["4"]["inputs"]["prompt"] == request.prompt
        assert http.get(job["receipt"]["previewUrl"]).content == fake.png


def test_queued_job_survives_codex_disconnect_and_api_restart(local_generation, monkeypatch):
    fake, database, service, worker = local_generation
    request = make_request(database)
    payload = {
        "conversationId": str(uuid4()),
        "requestId": str(request.requestId),
        "module": "imago",
        "prompt": "Fixture de queda após a geração",
        "generation": {"projectId": str(request.projectId), "profileId": PROFILE_ID, "userApproval": True},
    }
    url = f"/v1/codex/turns/{payload['conversationId']}/{payload['requestId']}"
    with serve_artifex(database, service, monkeypatch) as http:
        for invalid in (False, 1, "true"):
            blocked = http.post("/v1/codex/turns", json={**payload, "generation": {**payload["generation"], "userApproval": invalid}})
            assert blocked.status_code == 422
        assert http.post("/v1/codex/turns", json=payload).status_code == 202
        for _ in range(100):
            turn = http.get(url).json()
            if turn["status"] == "failed":
                break
            sleep(0.05)
        assert turn["error"] == "CODEX_CONNECTION_LOST" and turn["jobId"]
    job_id = turn["jobId"]
    worker.tick()
    fake.succeed(job_id)
    worker.tick()
    with serve_artifex(database, service, monkeypatch) as http:
        recovered = http.get(url).json()
        assert recovered["jobId"] == job_id and recovered["text"] == ""
        assert http.post("/v1/codex/turns", json=payload).json() == recovered
        assert http.get(f"/v1/generations/{job_id}").json()["status"] == "COMPLETED"
        assert http.get(f"/v1/projects/{request.projectId}").status_code == 200
        assert len(fake.submissions) == 1


def test_sampler_progress_is_scoped_to_running_prompt(local_generation):
    fake, database, service, worker = local_generation
    request = make_request(database)
    identifier = service.jobs.submit(request, service.registry.select(request))["jobId"]
    worker.tick()
    jobs = service.jobs
    jobs.update_live(identifier, str(uuid4()), (3, 6), "wrong")
    assert "live" not in jobs.get(identifier)
    jobs.update_live(identifier, identifier, (3, 6), "partial")
    view = jobs.get(identifier)
    assert view["progress"] == 0.5 and view["live"]["preview"] == "partial"
    jobs.update_live(identifier, identifier, (6, 6), None)
    assert jobs.get(identifier)["progress"] == 0.99
    fake.succeed(identifier)
    worker.tick()
    result = jobs.get(identifier)
    assert result["status"] == "COMPLETED" and result["progress"] == 1
    assert "live" not in result


def test_owner_removed_choices_never_prepare_or_submit_a_replacement(local_generation):
    from app.generation.owner_retirement import RETIRED_PROFILES
    fake, database, service, _ = local_generation
    source = make_request(database)
    for profile in [*RETIRED_PROFILES, "hidream_o1_2k_landscape_v1"]:
        with pytest.raises(WorkspaceError) as caught:
            service.prepare(source.model_copy(update={"profileId": profile}))
        assert caught.value.code == "MODEL_REMOVED_BY_OWNER"
    with pytest.raises(WorkspaceError) as caught:
        service.prepare(source.model_copy(update={"engineSelection": ManualEngine(mode="manual", engineId="hidream_o1")}))
    assert caught.value.code == "MODEL_REMOVED_BY_OWNER"
    assert not fake.submissions
    assert "hidream_o1" not in service.image_registries
