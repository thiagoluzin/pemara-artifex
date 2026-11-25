from __future__ import annotations

import hashlib
import io
import json
import subprocess
import wave
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from app.assistant.bridge import _turn_text
from app.assistant.contracts import TurnRequest
from app.generation.contracts import NarrationRequest
from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.generation.sonus_profile import SELECTION, SonusRegistry
from app.generation.sonus_references import require_voice_reference
from app.generation.sonus_seedvc import MODEL_SHA, SeedVCRegistry
from app.generation.worker import Worker
from app.main import create_app
from app.persistence.assets import Assets
from app.persistence.database import Database
from app.timeline.exports import Exports
from app.workspace.errors import WorkspaceError
from fastapi.testclient import TestClient

from .test_generation import serve_artifex
from .test_timeline import media as media
from .test_workspace import (
    HEADERS,
    ORIGIN,
    create_project,
    new_request,
    upload,
    workspace as workspace,
)

REPO = Path(__file__).resolve().parents[3]
SAMPLE = (
    "A luz do farol atravessa a neblina. O porto desperta devagar na manhã de outono."
)


def write_fixture_wave(path, channels, samples=2 * 44100):
    signal = (np.sin(np.arange(samples) * (2 * np.pi * 440 / 44100)) * 6000).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setparams((channels, 2, 44100, 0, "NONE", "not compressed"))
        output.writeframes(np.repeat(signal, channels).tobytes())


class FixtureDrama(SonusRegistry):
    def __init__(self):
        super().__init__(REPO, REPO)

    @property
    def configured(self):
        return True

    def check(self):
        return super().check() | {"status": "available", "reasons": []}

    def synthesize(self, request, output, keep_running, *, seed, reference):
        assert keep_running()
        write_fixture_wave(output, 1)
        return {"version": "0.2.1", "finishReason": "eos"}


class FixtureSeedVC(SeedVCRegistry):
    @property
    def configured(self):
        return True

    def check(self):
        return super().check() | {"status": "available", "reasons": []}

    def _ready(self):
        return True

    def background_ready(self):
        return True

    def synthesize(self, request, source, reference, output, keep_running, *, seed):
        assert keep_running()
        write_fixture_wave(output, 2, source.media["samples"])
        return {"modelSha256": MODEL_SHA, "outputSamples": source.media["samples"], "wavSha256": hashlib.sha256(output.read_bytes()).hexdigest()}


def _validate_contract(name, payload):
    schema = json.loads((REPO / "contracts" / name).read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(payload)


def _pcm(path):
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "48000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        timeout=15,
    )
    return np.frombuffer(data, dtype="<i2").astype(float)


def test_sonus_narration_mcp_library_reopen_and_frame_sync(
    tmp_path, monkeypatch, media
):
    registry = FixtureDrama()
    manifest = registry.check()
    database = Database(tmp_path / "sonus-data")
    database.initialize()
    service = GenerationService(database, EngineRegistry(None), sonus=registry)
    worker = Worker(database, None, sonus_registry=registry, gpu_probe=lambda _: 29000)
    worker.tick()
    with serve_artifex(database, service, monkeypatch) as http:
        project_id = create_project(http, "Sonus Aceite")["id"]
        capabilities = http.get("/v1/sonus").json()
        assert capabilities["narration"]["reason"] == "LOCAL_NARRATION_READY"
        assert capabilities["clone"]["engineId"] == "drama3_local"
        engines = http.get("/v1/engines", params={"mediaType": "audio"}).json()["items"]
        narration_engine = next(item for item in engines if "narration" in item["modes"])
        assert narration_engine["capabilities"] == manifest["capabilities"]
        assert "voice_clone" in narration_engine["modes"]
        _validate_contract("engine-manifest.schema.json", narration_engine)
        request = new_request(
            conversationId=str(uuid4()),
            module="sonus",
            prompt="Use o texto de narração confirmado no Sonus.",
            audioGeneration={
                "projectId": project_id,
                "presetId": "locutor",
                "text": SAMPLE,
                "userApproval": True,
            },
        )
        _validate_contract(
            "generation-request.schema.json",
            TurnRequest.model_validate(request)
            .generation_request()
            .model_dump(mode="json"),
        )
        assert SAMPLE not in _turn_text(TurnRequest.model_validate(request))
        invalid = request | {
            "audioGeneration": request["audioGeneration"] | {"userApproval": False}
        }
        assert http.post("/v1/codex/turns", json=invalid).status_code == 422
        posted = http.post("/v1/codex/turns", json=request)
        assert posted.status_code == 202, posted.text
        turn_url = f"/v1/codex/turns/{request['conversationId']}/{request['requestId']}"
        deadline = monotonic() + 15
        while monotonic() < deadline:
            view = http.get(turn_url).json()
            if view["status"] in ("failed", "completed"):
                break
            sleep(0.08)
        assert view["status"] == "completed" and view["jobId"], view
        job = service.jobs.get(view["jobId"])
        assert job["status"] == "QUEUED" and job["mediaType"] == "audio"
        worker.tick()
        completed = service.jobs.get(job["jobId"])
        assert completed["status"] == "COMPLETED", completed
        _validate_contract("job.schema.json", completed)
        receipt = completed["receipt"]
        annotation = receipt["audio"]
        assert (
            receipt["durationSeconds"]
            == annotation["sampleCount"] / annotation["sampleRate"]
        )
        assert (
            receipt["humanReviewStatus"] == "PENDING"
            and max(annotation["waveform"]) > 0.05
        )
        native = http.get(receipt["previewUrl"]).content
        assert hashlib.sha256(native).hexdigest() == receipt["sha256"]
        assert (
            len(
                http.get(
                    "/v1/generations",
                    params={"projectId": project_id, "mediaType": "audio"},
                ).json()["items"]
            )
            == 1
        )
        assert not http.get(
            "/v1/generations", params={"projectId": project_id, "mediaType": "image"}
        ).json()["items"]

        video = upload(http, project_id, *media[1])
        assert video.status_code == 201, video.text
        timeline_url = f"/v1/projects/{project_id}/timeline"
        state = http.post(timeline_url, json=new_request(width=320, height=180)).json()
        tracks = {track["kind"]: track["id"] for track in state["tracks"]}
        edited = http.patch(
            timeline_url,
            json=new_request(
                expectedRevision=1,
                operations=[
                    dict(
                        op="add",
                        trackId=tracks["video"],
                        assetId=video.json()["id"],
                        startFrame=0,
                        sourceOutFrame=72,
                    ),
                    dict(
                        op="add",
                        trackId=tracks["voice"],
                        assetId=receipt["artifactId"],
                        startFrame=24,
                        sourceOutFrame=24,
                    ),
                ],
            ),
        )
        assert edited.status_code == 200, edited.text
        exports = timeline_url + "/exports"
        sent = http.post(exports, json=new_request(revision=2, contentKind="animation"))
        assert sent.status_code == 202, sent.text
        assert Exports(database, Assets(database)).tick()
        mixed = http.get(exports).json()["items"][0]
        assert mixed["status"] == "COMPLETED", mixed
        assert (
            mixed["receipt"]["frames"] == 72
            and mixed["receipt"]["durationSeconds"] == 3
        )
        assert mixed["receipt"]["audioCodec"] == "aac"
        assert (
            mixed["receipt"]["sourceHashes"][receipt["artifactId"]] == receipt["sha256"]
        )
        input_wav = tmp_path / "voice.wav"
        input_wav.write_bytes(native)
        output = tmp_path / "sync.mp4"
        output.write_bytes(http.get(mixed["previewUrl"]).content)
        source, mixed_pcm = _pcm(input_wav), _pcm(output)
        assert np.max(np.abs(mixed_pcm[:44000])) < 24
        assert np.max(np.abs(mixed_pcm[100000:140000])) < 24
        assert np.corrcoef(mixed_pcm[48000:96000], source[:48000])[0, 1] > 0.97

    monkeypatch.setattr(
        "app.config.settings.bridge_token", HEADERS["X-Artifex-Bridge-Token"]
    )
    with TestClient(
        create_app(data_root=database.files.root), base_url=ORIGIN, headers=HEADERS
    ) as reopened:
        library = reopened.get(
            "/v1/assets", params={"projectId": project_id, "kind": "audio"}
        ).json()
        assert [item["id"] for item in library["items"]] == [receipt["artifactId"]]
        assert reopened.get(receipt["previewUrl"]).content == native
        assert reopened.get(f"/v1/generations/{job['jobId']}").json() == completed


def test_local_voice_consent_revoke_and_leave_original_intact(workspace):
    http, root = workspace
    project = create_project(http)["id"]
    another = create_project(http)["id"]
    path = f"/v1/projects/{project}/sonus/voice-profiles"
    rejected = upload(http, project, "Corrompido.wav", b"invalid audio", "audio/wav")
    assert rejected.status_code == 415
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x80\x01" * 16000)
    original = buffer.getvalue()
    media = upload(http, project, "Amostra de teste.wav", original, "audio/wav")
    assert media.status_code == 201, media.text
    asset = media.json()
    payload = new_request(
        sourceAssetId=asset["id"], ownerReference="self", scope="clone", consent=False,
        label="Voz de teste", transcript="Teste.", allowConversion=True,
    )
    refused = http.post(path, json=payload)
    assert (
        refused.status_code == 403
        and refused.json()["error"]["code"] == "VOICE_CONSENT_REQUIRED"
    )
    payload["consent"] = True
    assert (
        http.post(
            f"/v1/projects/{another}/sonus/voice-profiles", json=payload
        ).status_code
        == 422
    )
    permitted = http.post(path, json=payload)
    assert permitted.status_code == 201, permitted.text
    profile = permitted.json()
    assert (
        profile["consentStatus"] == "ACTIVE" and profile["sourceAssetId"] == asset["id"]
    )
    assert profile["readyForClone"] and profile["readyForConversion"]
    with Database(root).transaction() as conn:
        assert require_voice_reference(conn, Assets(Database(root)), project, profile["id"], conversion=True).sha256 == asset["sha256"]
    assert http.post(path, json=payload).json() == profile
    revoked = http.post(f"{path}/{profile['id']}/revoke").json()
    assert (
        revoked["consentStatus"] == "REVOKED"
        and revoked["revokedAt"]
        and revoked["sourceAssetId"] is None
    )
    assert http.post(path, json=payload).json() == revoked
    assert http.post(f"{path}/{profile['id']}/revoke").json() == revoked
    assert http.get(path).json()["items"] == [revoked]
    assert http.get(asset["previewUrl"]).content == original
    with Database(root).transaction() as conn:
        assert conn.execute(
            "SELECT source_asset_id, source_sha256, transcript FROM sonus_voice_profiles"
        ).fetchone()[:] == (None, None, None)


def test_unavailable_voice_and_corrupt_output_do_not_publish_audio(
    workspace, monkeypatch
):
    http, root = workspace
    project = create_project(http)["id"]
    database = Database(root)
    registry = SonusRegistry()
    service = GenerationService(database, EngineRegistry(None), sonus=registry)
    worker = Worker(database, None, sonus_registry=registry, gpu_probe=lambda _: 29000)
    worker.tick()
    request = NarrationRequest(
        requestId=uuid4(), projectId=project, presetId="grave", text=SAMPLE
    )
    monkeypatch.setattr("app.config.settings.drama3_source", None)
    monkeypatch.setattr("app.config.settings.drama3_models", None)
    assert (
        http.get("/v1/sonus").json()["narration"]["reason"] == "SONUS_RUNTIME_NOT_CONFIGURED"
    )
    registry.source = None
    registry.models = None
    with pytest.raises(WorkspaceError, match="SONUS_RUNTIME_NOT_CONFIGURED"):
        service.prepare(request)
    monkeypatch.setattr(registry, "select", lambda _: SELECTION)
    monkeypatch.setattr(
        registry,
        "synthesize",
        lambda request, path, check, **options: path.write_bytes(b"RIFF corrupt audio"),
    )
    job = service.jobs.submit(request, SELECTION)
    worker.tick()
    failed = service.jobs.get(job["jobId"])
    assert (
        failed["status"] == "FAILED"
        and failed["error"]["code"] == "SONUS_OUTPUT_INVALID"
    )
    assert failed["receipt"] is None
    assert (
        http.get("/v1/assets", params={"projectId": project, "kind": "audio"}).json()[
            "items"
        ]
        == []
    )
