from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.generation.worker import Worker
from app.persistence.database import Database
from services.worker.cinema_continuity import _audio_hashes, _probe

from .test_workspace import create_project, new_request, upload
from .test_workspace import workspace as workspace


def filmed_wall(
    path: Path,
    size: tuple[int, int],
    fps: int,
    duration: int,
    moving: bool,
    stain: bool,
) -> tuple[int, int, int]:
    width, height = size
    frames = fps * duration
    rng = np.random.default_rng(20261124)
    wall = np.full((height + 40, width + 160, 3), 126, np.uint8)
    for _ in range(420):
        x, y = (
            int(rng.integers(1, wall.shape[1] - 13)),
            int(rng.integers(1, wall.shape[0] - 13)),
        )
        color = int(rng.integers(103, 152))
        cv2.rectangle(
            wall,
            (x, y),
            (x + int(rng.integers(4, 12)), y + int(rng.integers(4, 12))),
            (color, color, color),
            -1,
        )
    patch_x, patch_y = round(width * 0.53), round(height * 0.37)
    yy, xx = np.ogrid[: wall.shape[0], : wall.shape[1]]
    glow = (
        np.exp(
            -((xx - patch_x) ** 2 + (yy - patch_y) ** 2) / (2 * (width * 0.038) ** 2)
        )
        * 24
    )
    at = round(frames * 0.46)
    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgr24",
        "-video_size",
        f"{width}x{height}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=415:sample_rate=48000:duration={duration}",
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-threads:v",
        "2",
        "-c:a",
        "aac",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        assert process.stdin
        with process.stdin:
            for index in range(frames):
                x = round(index * 0.42) if moving else 0
                panel = wall[:height, x : x + width].copy()
                if abs(index - at) <= fps * 0.28:
                    delta = (
                        glow[:height, x : x + width]
                        if stain
                        else np.full((height, width), 14)
                    )
                    panel = np.clip(
                        panel.astype(np.float32) + delta[:, :, None], 0, 255
                    ).astype(np.uint8)
                actor_x = width // 8 + round(index * 0.7)
                cv2.rectangle(
                    panel,
                    (actor_x, height // 2),
                    (actor_x + 58, height - 14),
                    (83, 61, 34),
                    -1,
                )
                process.stdin.write(panel.tobytes())
        assert process.wait(timeout=30) == 0
    return at, patch_x - (round(at * 0.42) if moving else 0), patch_y


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="requires FFmpeg"
)
@pytest.mark.parametrize(
    ("size", "fps", "duration", "moves", "stain"),
    [
        ((640, 360), 30, 7, True, True),
        ((480, 272), 25, 7, False, True),
        ((1280, 720), 24, 11, True, True),
        ((640, 360), 30, 7, True, False),
    ],
    ids=["pan_30fps", "fixed_25fps", "pan_720p_11s", "global_light"],
)
def test_automatic_background_applies_native_revision(
    workspace, tmp_path, size, fps, duration, moves, stain
):
    client, root = workspace
    source = tmp_path / "source.mp4"
    frame, x, y = filmed_wall(source, size, fps, duration, moves, stain)
    project = create_project(client)
    url = f"/v1/projects/{project['id']}/timeline"
    source_bytes = source.read_bytes()
    loaded = upload(client, project["id"], "Original.mp4", source_bytes, "video/mp4")
    assert loaded.status_code == 201, loaded.text
    asset = loaded.json()
    started = client.post(url, json=new_request(width=size[0], height=size[1])).json()
    response = client.patch(
        url,
        json=new_request(
            expectedRevision=1,
            operations=[
                {
                    "op": "add",
                    "trackId": started["tracks"][0]["id"],
                    "assetId": asset["id"],
                    "startFrame": 15,
                    "sourceInFrame": 9,
                    "sourceOutFrame": 150,
                }
            ],
        ),
    )
    assert response.status_code == 200, response.text
    before = response.json()
    scheduled = client.get(url).json()["backgroundJobs"]
    assert len(scheduled) == 1 and scheduled[0]["status"] == "QUEUED"
    assert (
        client.post(
            url + "/background-repairs/automatic", json={"expectedRevision": 2}
        ).status_code
        == 202
    )
    worker = Worker(Database(root), None, cinema_encoder="libx264")
    worker.tick()
    state = client.get(url).json()
    assert len(state["backgroundJobs"]) == 1
    completion = state["backgroundJobs"][0]
    assert completion["status"] == "COMPLETED", completion
    if not stain:
        assert completion["stage"] == "BACKGROUND_NO_VERIFIED_CHANGE"
        assert state["timeline"] == before
        return
    repair = completion["receipt"]
    assert repair["application"]["status"] == "APPLIED"
    assert repair["backgroundRepair"]["correctedFrames"] >= 8
    assert bool(repair["backgroundRepair"]["trackedFrames"]) == moves
    assert (
        repair["fps"] == fps and repair["backgroundRepair"]["frames"] == fps * duration
    )
    assert repair["humanReviewStatus"] == "PENDING"
    assert state["history"][0]["source"] == "automatic"
    assert state["timeline"]["clips"] == [
        {**before["clips"][0], "assetId": repair["artifactId"]}
    ]
    assert client.get(url, params={"revision": 2}).json()["timeline"] == before
    assert client.get(asset["previewUrl"]).content == source_bytes
    corrected = tmp_path / "corrected.mp4"
    corrected.write_bytes(client.get(repair["previewUrl"]).content)
    assert _probe(corrected, "ffprobe", 20) == _probe(source, "ffprobe", 20)
    assert _audio_hashes("ffmpeg", corrected, 20) == _audio_hashes("ffmpeg", source, 20)
    original_frame, fixed_frame = [
        _read_at(path, frame) for path in (source, corrected)
    ]
    center = (slice(y - 3, y + 4), slice(x - 3, x + 4))
    assert float(original_frame[center].mean()) - float(fixed_frame[center].mean()) > 8
    actor_y = size[1] * 3 // 4
    actor_x = size[0] // 8 + round(frame * 0.7) + 24
    assert (
        np.max(
            np.abs(
                original_frame[actor_y, actor_x].astype(int)
                - fixed_frame[actor_y, actor_x].astype(int)
            )
        )
        <= 4
    )
    assert (
        client.post(
            url + "/background-repairs/automatic", json={"expectedRevision": 3}
        ).status_code
        == 202
    )
    assert len(client.get(url).json()["backgroundJobs"]) == 1
    restored = client.post(
        url + "/restore", json=new_request(expectedRevision=3, sourceRevision=2)
    )
    assert restored.status_code == 200, restored.text
    assert (
        client.post(
            url + "/background-repairs/automatic", json={"expectedRevision": 4}
        ).status_code
        == 202
    )
    worker.tick()
    restored_snapshot = client.get(url).json()
    assert restored_snapshot["timeline"]["clips"] == before["clips"]
    assert len(restored_snapshot["backgroundJobs"]) == 1


def _read_at(path: Path, frame: int) -> np.ndarray:
    video = cv2.VideoCapture(str(path))
    try:
        assert video.set(cv2.CAP_PROP_POS_FRAMES, frame)
        ok, result = video.read()
        assert ok
        return result
    finally:
        video.release()
