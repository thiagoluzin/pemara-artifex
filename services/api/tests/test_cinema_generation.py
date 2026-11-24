from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from time import sleep
from uuid import uuid4, UUID

import pytest
from PIL import Image, ImageDraw

from app.generation import cinema_profile
from app.generation.cinema_inputs import resolve_assets, prepare_shot
from app.generation.contracts import (
    AuthorizationInput,
    CinemaRequest,
    generation_payload,
)
from app.generation.worker import Worker
from app.persistence.projects import Projects
from app.workspace.contracts import ProjectCreate
from .test_generation import local_generation, serve_artifex  # noqa: F401


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="requires FFmpeg"
)
@pytest.mark.parametrize(
    ("guided", "requested"),
    [(False, False), (True, False), (False, True)],
    ids=["fl2va", "guided_ref2va", "requested_retake"],
)
def test_cinema_from_conversation_rejects_glow_retries_and_only_registers_verified_take(
    request,
    monkeypatch,
    tmp_path,
    guided,
    requested,
):
    fake, database, service, image_worker = request.getfixturevalue("local_generation")
    models = cinema_profile.MODEL_FILES
    guided_models = cinema_profile.GUIDED_MODEL_FILES
    for folder, model, _, _, _ in {*models, *guided_models}:
        path = fake.root / "models" / folder / model
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"FIXTURE")
    monkeypatch.setattr(
        cinema_profile,
        "MODEL_FILES",
        tuple((folder, name, 7, node, arg) for folder, name, _, node, arg in models),
    )
    monkeypatch.setattr(
        cinema_profile,
        "GUIDED_MODEL_FILES",
        tuple(
            (folder, name, 7, node, arg) for folder, name, _, node, arg in guided_models
        ),
    )
    service.cinema = cinema_profile.CinemaRegistry(image_worker.client)
    worker = Worker(
        database,
        image_worker.client,
        gpu_probe=lambda _: 31000,
        cinema_client=image_worker.client,
        cinema_encoder="libx264",
    )
    project = Projects(database).create(
        ProjectCreate(requestId=uuid4(), name="Revisão Cinema", kind="film")
    )
    w, h = cinema_profile.WIDTH, cinema_profile.HEIGHT
    for name, x in (("first.png", 491), ("last.png", 548), ("guide.png", 520)):
        still = Image.new("RGB", (w, h), (109, 111, 115))
        ImageDraw.Draw(still).rectangle((x, 212, x + 99, 319), fill=(20, 38, 73))
        still.save(tmp_path / name)
    source = tmp_path / "halo.mp4"
    _movie(source, (w, h), (491, 212, 100, 108), 57, glow=True)
    with serve_artifex(database, service, monkeypatch) as http:

        def upload(path: Path, mime: str) -> str:
            response = http.post(
                "/v1/assets",
                params={
                    "projectId": project["id"],
                    "requestId": str(uuid4()),
                    "filename": path.name,
                },
                content=path.read_bytes(),
                headers={"Content-Type": mime},
            )
            assert response.status_code == 201, response.text
            return response.json()["id"]

        capabilities = http.get("/v1/capabilities").json()["cinemaGeneration"]
        assert capabilities["status"] == "available" and capabilities["guideReady"]
        first, last = (
            upload(tmp_path / name, "image/png") for name in ("first.png", "last.png")
        )
        imported = upload(source, "video/mp4")
        data = {
            "projectId": project["id"],
            "firstFrameAssetId": first,
            "lastFrameAssetId": last,
            "candidateAssetId": imported,
            "contentKind": "live_action",
            "automaticRetakes": 0 if requested else 1,
        }
        if requested:
            data["retakeRequested"] = True
        if guided:
            guide = upload(tmp_path / "guide.png", "image/png")
            data["guide"] = {"assetId": guide, "frame": 64}
        conversation, request_id = str(uuid4()), str(uuid4())
        payload = {
            "conversationId": conversation,
            "requestId": request_id,
            "module": "cinema",
            "prompt": "A pessoa se move em frente ao fundo com luz constante.",
            "videoGeneration": {**data, "userApproval": True},
        }
        response = http.post("/v1/codex/turns", json=payload)
        assert response.status_code == 202, response.text
        for _ in range(100):
            state = http.get(f"/v1/codex/turns/{conversation}/{request_id}").json()
            if state["status"] in {"completed", "failed"}:
                break
            sleep(0.05)
        assert state["status"] == "completed" and state["jobId"], state
        identifier = state["jobId"]
        worker.tick()
        if requested:
            running = http.get(f"/v1/generations/{identifier}").json()
            assert running["maxAttempts"] == running["attempt"] == 1
            assert running["status"] == "RUNNING" and running["receipt"] is None
            assert not running["rejectedAttempts"]
        else:
            rejected = http.get(f"/v1/generations/{identifier}").json()
            assert (
                rejected["status"] == "QUEUED"
                and rejected["stage"] == "CINEMA_RETAKE_QUEUED"
            ), rejected
            assert rejected["attempt"] == 2 and rejected["receipt"] is None
            first_rejection = rejected["rejectedAttempts"][0]
            first_review = first_rejection["review"]
            assert first_review["long_holds"] and first_review["color_drifts"]
            assert first_rejection["retryScheduled"]
            assert not fake.submissions
            worker.tick()
        assert len(fake.submissions) == 1
        submission = fake.submissions[0]
        retry_id = submission["prompt_id"]
        if requested:
            assert retry_id == identifier
        else:
            assert UUID(retry_id).version == 5 and retry_id != identifier
        assert (
            submission["prompt"]["7"]["inputs"]["image"]
            == f"artifex/{identifier}/first.png"
        )
        if guided:
            submitted = submission["prompt"]
            assert submitted["guide_middle"]["inputs"]["frame_idx"] == 64
            assert submitted["10"]["class_type"] == "MiniMaxH3ReferenceToVideo"
            assert submitted["1"]["inputs"]["unet_name"] == guided_models[0][1]
            assert (
                submitted["guide_image"]["inputs"]["image"]
                == f"artifex/{identifier}/guide.png"
            )
            assert (fake.root / "input/artifex" / identifier / "guide.png").is_file()
        else:
            assert "guide_middle" not in submission["prompt"]
        if not requested:
            correction = first_rejection["correctionPrompt"]
            assert (
                "opening reference's brightness" in correction
                and "direction" not in correction
            )
            assert " at (" not in correction
            assert submission["prompt"]["10"]["inputs"]["prompt"].endswith(correction)
            assert (
                "continuous natural motion"
                in submission["prompt"]["10"]["inputs"]["prompt"]
            )
        else:
            model_prompt = submission["prompt"]["10"]["inputs"]["prompt"]
            assert model_prompt.startswith(payload["prompt"])
            assert "one continuous movement" in model_prompt
        worker = Worker(
            database,
            image_worker.client,
            gpu_probe=lambda _: 31000,
            cinema_client=image_worker.client,
            cinema_encoder="libx264",
        )
        worker.tick()
        assert len(fake.submissions) == 1

        cinema_request = CinemaRequest(
            requestId=request_id, prompt=payload["prompt"], **data
        )
        plan = prepare_shot(resolve_assets(worker.assets, cinema_request), tmp_path)
        x, y, size, _ = plan.region
        scale = cinema_profile.SIZE / size
        retry = tmp_path / "native.mp4"
        geom = tuple(
            round(value * scale / 2) * 2 for value in (491 - x, 212 - y, 100, 108)
        )
        _movie(
            retry, (cinema_profile.SIZE, cinema_profile.SIZE), geom, round(57 * scale)
        )
        fake.movie = retry.read_bytes()
        fake.succeed(retry_id, video=True)
        worker.tick()
        finished = http.get(f"/v1/generations/{identifier}").json()
        assert finished["status"] == "COMPLETED", finished
        receipt = finished["receipt"]
        if guided:
            assert receipt["quality"]["guide"] == data["guide"]
            assert receipt["workflowId"] == cinema_profile.GUIDED_PROFILE_ID
            assert guide in receipt["sourceAssetIds"]
            protection = receipt["quality"]["backgroundProtection"]
            assert protection["minProtectedPixels"] > 0 and protection["guardSha256"]
        assert receipt["quality"]["sourceReview"]["long_holds"]
        assert not any(
            receipt["quality"]["review"][name]
            for name in ("long_holds", "color_drifts", "pose_blends")
        )
        assert (
            receipt["durationSeconds"] < 5.17
            and receipt["humanReviewStatus"] == "PENDING"
        )
        assert (
            http.get(receipt["previewUrl"], headers={"Range": "bytes=0-31"}).status_code
            == 206
        )
        assert http.get(f"/v1/assets/{imported}/preview").content == source.read_bytes()
        if requested:
            assert receipt["replacesAssetId"] == imported
            assert receipt["artifactId"] != imported
            _replace_after_approval(http, project["id"], imported, receipt)
            return

        clean = tmp_path / "Ação com pausa planejada.mp4"
        _movie(clean, (w, h), (491, 212, 100, 108), 57)
        clean_asset = upload(clean, "video/mp4")
        planned = cinema_request.model_copy(
            update={
                "requestId": uuid4(),
                "candidateAssetId": UUID(clean_asset),
                "pacing": "preserve_holds",
            }
        )
        assert "pacing" not in generation_payload(cinema_request)
        assert ("guide" in generation_payload(cinema_request)) == guided
        assert service.job_id_for(cinema_request) == identifier
        service.prepare(planned)
        service.activate(planned)
        planned_job = service.tool(
            "artifex_create_generation_request",
            AuthorizationInput(authorizationId=planned.requestId),
        )
        service.close(str(planned.requestId))
        worker.tick()
        preserved = http.get(f"/v1/generations/{planned_job['jobId']}").json()
        assert preserved["status"] == "COMPLETED", preserved
        assert (
            preserved["receipt"]["durationSeconds"]
            == cinema_profile.FRAMES / cinema_profile.FPS
        )
        assert preserved["receipt"]["quality"]["pacing"] == "preserve_holds"
        assert "guide" not in preserved["receipt"]["quality"]
        assert any(
            note["kind"] == "preserved_hold"
            for note in preserved["receipt"]["quality"]["review"]["notes"]
        )
        assert len(fake.submissions) == 1


def _replace_after_approval(
    http, project_id: str, original: str, receipt: dict
) -> None:
    prefix = f"/v1/projects/{project_id}"

    def call(method, path, expected=200, **fields):
        response = http.request(
            method, prefix + path, json={"requestId": str(uuid4()), **fields}
        )
        assert response.status_code == expected, response.text
        return response.json()

    revision = http.get(prefix).json()["project"]["revision"]
    scene = call("POST", "/scenes", 201, title="Plano fixo", expectedRevision=revision)
    take = call(
        "POST",
        f"/scenes/{scene['entityId']}/takes",
        201,
        title="Virada",
        expectedRevision=scene["projectRevision"],
    )
    url = f"/cinema/takes/{take['entityId']}/versions"
    version = call(
        "POST", url, 201, jobId=receipt["jobId"], assetId=receipt["artifactId"]
    )
    montage = call("POST", "/timeline", 201, width=1088, height=608)
    before = call(
        "PATCH",
        "/timeline",
        expectedRevision=montage["revision"],
        operations=[
            {
                "op": "add",
                "trackId": montage["tracks"][0]["id"],
                "assetId": original,
                "startFrame": 0,
                "sourceInFrame": 24,
                "sourceOutFrame": 124,
            },
        ],
    )
    previous = before["clips"][0]
    operation = [
        {"op": "replace_take", "clipId": previous["id"], "takeVersionId": version["id"]}
    ]
    blocked = call(
        "PATCH",
        "/timeline",
        409,
        expectedRevision=before["revision"],
        operations=operation,
    )
    assert blocked["error"]["code"] == "TAKE_VERSION_NOT_APPROVED"
    call(
        "POST",
        f"{url}/{version['id']}/review",
        status="APPROVED",
        sha256=receipt["sha256"],
    )
    after = call(
        "PATCH", "/timeline", expectedRevision=before["revision"], operations=operation
    )
    assert after["clips"] == [
        {
            **previous,
            "assetId": receipt["artifactId"],
            "takeVersionId": version["id"],
            "sourceInFrame": 0,
            "sourceOutFrame": round(receipt["durationSeconds"] * receipt["fps"]),
        }
    ]
    assert (
        http.get(prefix + "/timeline", params={"revision": before["revision"]}).json()[
            "timeline"
        ]
        == before
    )


def _movie(
    path: Path,
    size: tuple[int, int],
    actor: tuple[int, ...],
    travel: int,
    *,
    glow: bool = False,
) -> None:
    width, height = size
    x, y, w, h = actor
    filters = f"[0:v][1:v]overlay=x='{x}+min(max(n-35,0),24)*{travel}/24':y={y}"
    if glow:
        filters += ",drawbox=x=648:y=200:w=42:h=130:color=0xd6bca6:t=fill"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x6d6f73:s={width}x{height}:r=24",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x142649:s={w}x{h}:r=24",
            "-filter_complex_threads",
            "1",
            "-filter_complex",
            filters,
            "-frames:v",
            "124",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-movie_timescale",
            "48000",
            str(path),
        ],
        check=True,
        timeout=30,
    )
