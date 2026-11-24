"""Regression coverage for the fixed-camera plate compositor."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image
import pytest

from services.worker.cinema_continuity import compose_locked_take, file_sha256


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
    reason="requires the ARTIFEX FFmpeg tools",
)
@pytest.mark.parametrize("region", [None, (16, 8, 32, 32)])
def test_fixed_camera_keeps_the_plate_and_native_clock(
    tmp_path: Path,
    region: tuple[int, int, int, int] | None,
) -> None:
    raw, plate, mask, final = (
        tmp_path / name for name in ("raw.mp4", "plate.png", "mask.png", "final.mp4")
    )
    size = "48x48" if region else "64x48"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=red:s={size}:r=24:d=0.53",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=0.53",
            "-vf",
            "drawbox=x=0:y=0:w=iw:h=ih:color=lime:t=fill:enable='gte(t,0.25)'",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movie_timescale",
            "48000",
            str(raw),
        ],
        check=True,
    )
    opening = Image.new("RGB", (64, 48), (0, 0, 255))
    opening.save(plate)
    matte = Image.new("L", opening.size, 0)
    matte.paste(255, (20, 12, 44, 36))
    matte.save(mask)

    source_sha = file_sha256(raw)
    options = {"content_kind": "live_action", "camera": "fixed", "encoder": "libx264"}
    if region:
        with pytest.raises(ValueError, match="toda a área móvel"):
            compose_locked_take(
                raw, plate, mask, final, region=(32, 8, 32, 32), **options
            )
        assert not final.exists()

    result = compose_locked_take(raw, plate, mask, final, region=region, **options)
    assert result["source_sha256"] == file_sha256(raw) == source_sha
    assert result["output_sha256"] == file_sha256(final)
    assert (result["width"], result["height"]) == opening.size
    assert result["frames"] == 13
    assert result["fps"] == "24"
    assert result["video_duration_seconds"] == "13/24"
    assert result["region"] == region
    assert result["audio_tracks"] == 1
    assert result["protected_pixels_per_frame"] == 64 * 48 - 24 * 24

    decoded = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(final),
            "-map",
            "0:v:0",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    frame_bytes = 64 * 48 * 3
    assert len(decoded) == 13 * frame_bytes
    for offset in range(0, len(decoded), frame_bytes):
        image = Image.frombytes(
            "RGB", opening.size, decoded[offset : offset + frame_bytes]
        )
        assert image.getpixel((12, 24))[2] > 240
        expected_channel = 0 if offset // frame_bytes < 6 else 1
        assert image.getpixel((32, 24))[expected_channel] > 240
        assert image.getpixel((50, 24))[2] > 240
    with pytest.raises(ValueError, match="destino novo"):
        compose_locked_take(raw, plate, mask, final, region=region, **options)


def test_moving_camera_is_outside_the_plate_contract(tmp_path: Path) -> None:
    requested = tmp_path / "clip.mp4"
    with pytest.raises(ValueError, match="câmera fixa"):
        compose_locked_take(
            requested,
            requested,
            requested,
            requested,
            content_kind="live_action",
            camera="moving",
        )
    with pytest.raises(ValueError, match="tipo da produção"):
        compose_locked_take(
            requested,
            requested,
            requested,
            requested,
            content_kind="unknown",
            camera="fixed",
        )
    assert not requested.exists()


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
    reason="requires the ARTIFEX FFmpeg tools",
)
def test_background_protection_tracks_occlusion_and_restores_brightness(
    tmp_path: Path,
) -> None:
    raw, plate, mask, guard, final = (
        tmp_path / name
        for name in ("raw.mp4", "plate.png", "mask.png", "guard.png", "final.mp4")
    )
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x8a8c8e:s=64x48:r=24",
            "-vf",
            "drawbox=x=16:y=16:w=12:h=16:color=navy:t=fill:enable='lt(n,6)',"
            "drawbox=x=36:y=16:w=12:h=16:color=navy:t=fill:enable='gte(n,6)'",
            "-frames:v",
            "13",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(raw),
        ],
        check=True,
        timeout=30,
    )
    Image.new("RGB", (64, 48), (120, 122, 124)).save(plate)
    motion = Image.new("L", (64, 48))
    motion.paste(255, (8, 10, 56, 38))
    motion.save(mask)
    Image.new("L", (64, 48), 255).save(guard)
    result = compose_locked_take(
        raw,
        plate,
        mask,
        final,
        content_kind="live_action",
        camera="fixed",
        encoder="libx264",
        background_guard=guard,
    )
    assert result["frames"] == 13
    protection = result["background_protection"]
    assert protection["guardSha256"] == file_sha256(guard)
    assert protection["minProtectedPixels"] > result["protected_pixels_per_frame"]
    frames = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(final),
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-threads:v",
            "1",
            "pipe:1",
        ],
        timeout=30,
    )
    stride = 64 * 48 * 3
    first = Image.frombytes("RGB", (64, 48), frames[:stride])
    last = Image.frombytes("RGB", (64, 48), frames[-stride:])
    for background, actor in ((first, last), (last, first)):
        location = (42, 24) if background is first else (22, 24)
        assert abs(background.getpixel(location)[0] - 120) <= 5
        assert actor.getpixel(location)[0] < 25
