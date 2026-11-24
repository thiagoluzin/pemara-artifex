from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.generation.contracts import BACKGROUND_ENGINE_ID
from app.generation.worker import Worker
from app.persistence.database import Database
from services.worker.cinema_continuity import _audio_hashes

from .test_workspace import change, create_project, new_request, upload
from .test_workspace import workspace as workspace


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="requires FFmpeg"
)
def test_local_background_repair_on_existing_clip(workspace, tmp_path: Path):
    client, root = workspace
    project = create_project(client)
    project_id = project["id"]
    path = f"/v1/projects/{project_id}"
    timeline = f"{path}/timeline"
    worker = Worker(Database(root), None, cinema_encoder="libx264")
    worker.tick()

    def add(name, body, mime):
        response = upload(client, project_id, name, body, mime)
        assert response.status_code == 201, response.text
        return response.json()

    frames = []
    for name, x in (("Primeiro", 470), ("Último", 536)):
        image = Image.new("RGB", (1088, 608), (109, 111, 115))
        ImageDraw.Draw(image).rectangle((x, 212, x + 99, 319), fill=(20, 38, 73))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        frames.append(add(f"{name}.png", buffer.getvalue(), "image/png"))

    source = tmp_path / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x6d6f73:s=1088x608:r=24:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=1",
            "-vf",
            "drawbox=x=470:y=212:w=100:h=108:color=0x142649:t=fill:enable='lt(n,12)',"
            "drawbox=x=536:y=212:w=100:h=108:color=0x142649:t=fill:enable='gte(n,12)',"
            "drawbox=x=494:y=184:w=24:h=24:color=0x808286:t=fill,"
            "drawbox=x=712:y=184:w=24:h=24:color=0x808286:t=fill",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-c:a",
            "aac",
            "-pix_fmt",
            "yuv420p",
            str(source),
        ],
        check=True,
        timeout=20,
    )
    media = add("Take.mp4", source.read_bytes(), "video/mp4")
    revision = client.get(path).json()["project"]["revision"]
    scene = change(client, "POST", path + "/scenes", revision, title="Cenário")
    take = change(
        client,
        "POST",
        path + f"/scenes/{scene['entityId']}/takes",
        scene["projectRevision"],
        title="Ação",
    )
    version_url = path + f"/cinema/takes/{take['entityId']}/versions"
    original_version = client.post(
        version_url, json=new_request(assetId=media["id"])
    ).json()
    response = client.post(
        f"{version_url}/{original_version['id']}/review",
        json=new_request(sha256=media["sha256"], status="APPROVED"),
    )
    assert response.status_code == 200, response.text

    created = client.post(timeline, json=new_request(width=1088, height=608)).json()
    before = change(
        client,
        "PATCH",
        timeline,
        created["revision"],
        operations=[
            {
                "op": "add",
                "trackId": created["tracks"][0]["id"],
                "assetId": media["id"],
                "takeVersionId": original_version["id"],
                "startFrame": 7,
                "sourceInFrame": 5,
                "sourceOutFrame": 20,
            }
        ],
    )
    clip = before["clips"][0]
    repair_url = f"{timeline}/background-repairs"
    request = new_request(
        clipId=clip["id"],
        expectedRevision=before["revision"],
        contentKind="live_action",
        firstFrameAssetId=frames[0]["id"],
        lastFrameAssetId=frames[1]["id"],
        area={"left": 405, "top": 266, "right": 620, "bottom": 470},
    )
    queued = client.post(repair_url, json=request)
    assert queued.status_code == 202, queued.text
    job_id = queued.json()["jobId"]
    assert queued.json()["engineId"] == BACKGROUND_ENGINE_ID
    assert client.post(repair_url, json=request).json()["jobId"] == job_id
    worker.tick()
    restored = client.get(
        repair_url, params={"clipId": clip["id"], "assetId": media["id"]}
    ).json()
    completed = restored["job"]
    assert completed["status"] == "COMPLETED", completed
    receipt = completed["receipt"]
    assert receipt["backgroundRepair"]["frames"] == 24
    assert receipt["backgroundRepair"]["audioTracks"] == 1
    assert receipt["backgroundRepair"]["changedLumaPixelFrames"] > 0
    assert receipt["engineVersion"] is None and receipt["modelIdentifiers"] == []
    assert (
        receipt["replacesAssetId"] == media["id"]
        and receipt["humanReviewStatus"] == "PENDING"
    )
    corrected = tmp_path / "corrected.mp4"
    corrected.write_bytes(client.get(receipt["previewUrl"]).content)
    assert hashlib.sha256(corrected.read_bytes()).hexdigest() == receipt["sha256"]
    assert _audio_hashes("ffmpeg", source, 10) == _audio_hashes("ffmpeg", corrected, 10)
    base_frame, corrected_frame = [_frame(file) for file in (source, corrected)]
    assert (
        corrected_frame.getpixel((505, 194))[0] + 10
        < base_frame.getpixel((505, 194))[0]
    )
    for point in ((722, 194), (505, 237)):
        assert (
            abs(corrected_frame.getpixel(point)[0] - base_frame.getpixel(point)[0]) < 4
        )
    assert client.get(timeline).json()["timeline"] == before

    operation = {"op": "apply_background_repair", "clipId": clip["id"], "jobId": job_id}
    wrong = client.patch(
        timeline,
        json=new_request(
            expectedRevision=before["revision"],
            operations=[{**operation, "sha256": "0" * 64}],
        ),
    )
    assert wrong.json()["error"]["code"] == "BACKGROUND_REPAIR_MISMATCH"
    after = change(
        client,
        "PATCH",
        timeline,
        before["revision"],
        operations=[
            {**operation, "sha256": receipt["sha256"]},
        ],
    )
    corrected_clip = after["clips"][0]
    assert corrected_clip == {
        **clip,
        "assetId": receipt["artifactId"],
        "takeVersionId": corrected_clip["takeVersionId"],
    }
    assert corrected_clip["takeVersionId"] != clip["takeVersionId"]
    assert (
        client.get(timeline, params={"revision": before["revision"]}).json()["timeline"]
        == before
    )
    versions = client.get(path + "/cinema").json()["versions"]
    version = next(
        item for item in versions if item["id"] == corrected_clip["takeVersionId"]
    )
    assert (
        version["status"] == "APPROVED"
        and version["parentVersionId"] == original_version["id"]
    )


def _frame(path: Path) -> Image.Image:
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-threads:v",
            "1",
            "pipe:1",
        ],
        timeout=10,
    )
    return Image.frombytes("RGB", (1088, 608), raw)
