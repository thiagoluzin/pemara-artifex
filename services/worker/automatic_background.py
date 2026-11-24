"""Detect local luminance changes against geometrically aligned background."""

from __future__ import annotations

import json
import subprocess
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
from math import lcm
from pathlib import Path
from tempfile import TemporaryFile
from typing import BinaryIO
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np
from PIL import Image, ImageOps

from .cinema_continuity import VideoClock, _audio_hashes, _probe, _run

MOV = ["-protocol_whitelist", "file,pipe", "-f", "mov"]
FFMPEG = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error"]


class UnsupportedBackgroundFormat(ValueError):
    pass


class BackgroundCanceled(Exception):
    pass


def _check_progress(progress: Callable[[float], bool], value: float) -> None:
    if not progress(value):
        raise BackgroundCanceled()


@dataclass
class Reference:
    ycc: np.ndarray
    y: np.ndarray
    points: np.ndarray | None

    @classmethod
    def from_bgr(cls, bgr: np.ndarray) -> Reference:
        ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
        y = np.ascontiguousarray(ycc[:, :, 0])
        points = cv2.goodFeaturesToTrack(y, 320, 0.012, 5)
        return cls(ycc, y, points)


@dataclass
class Correction:
    bounds: tuple[int, int, int, int]
    luma: np.ndarray
    moving: bool


def _align(
    reference: Reference, current: Reference
) -> tuple[np.ndarray, np.ndarray, bool] | None:
    if reference.points is None or len(reference.points) < 16:
        return None
    points, seen, _ = cv2.calcOpticalFlowPyrLK(
        reference.y,
        current.y,
        reference.points,
        None,
        winSize=(25, 25),
        maxLevel=3,
    )
    if points is None:
        return None
    back, returned, _ = cv2.calcOpticalFlowPyrLK(
        current.y,
        reference.y,
        points,
        None,
        winSize=(25, 25),
        maxLevel=3,
    )
    if back is None:
        return None
    stable = (seen.ravel() != 0) & (returned.ravel() != 0)
    stable &= np.linalg.norm((back - reference.points).reshape(-1, 2), axis=1) < 0.9
    origin, target = reference.points[stable], points[stable]
    if len(origin) < 16:
        return None
    transform, inliers = cv2.estimateAffinePartial2D(
        origin,
        target,
        method=cv2.RANSAC,
        ransacReprojThreshold=1.4,
        maxIters=500,
        confidence=0.98,
    )
    if transform is None or inliers is None:
        return None
    support = inliers.ravel().astype(bool)
    if support.sum() < 14 or support.mean() < 0.68:
        return None
    height, width = current.y.shape
    span = np.ptp(origin[support].reshape(-1, 2), axis=0)
    scale = np.hypot(*transform[0, :2])
    if np.any(span < np.array([width, height]) * 0.42) or not 0.75 <= scale <= 1.33:
        return None
    displacement = np.linalg.norm(
        (origin[support] - target[support]).reshape(-1, 2), axis=1
    )
    moving = float(np.percentile(displacement, 80)) > 0.55
    if not moving:
        return reference.ycc, np.ones_like(current.y, dtype=bool), False
    warped = cv2.warpAffine(
        reference.ycc, transform, (width, height), flags=cv2.INTER_LINEAR
    )
    overlap = (
        cv2.warpAffine(np.full_like(current.y, 255), transform, (width, height)) == 255
    )
    if overlap.mean() < 0.6:
        return None
    return warped, overlap, True


def _detect(
    current: Reference, before: Reference, after: Reference, *, anchored: bool = False
) -> Correction | None:
    first, last = _align(before, current), _align(after, current)
    if first is None or last is None:
        return None
    a, b = first[0].astype(np.float32), last[0].astype(np.float32)
    here = current.ycc.astype(np.float32)
    # The opening of this take represents its intended background exposure.
    # Its ending reference still corroborates the geometry and chroma.
    expected = a if anchored else (a + b) / 2
    residual = here[:, :, 0] - expected[:, :, 0]
    chroma = np.max(np.abs((here - expected)[:, :, 1:]), axis=2)
    reference_diff = np.abs(a - b)
    detail = residual - cv2.GaussianBlur(residual, (0, 0), 2)
    geometry = (
        first[1]
        & last[1]
        & (reference_diff[:, :, 0] <= (14 if anchored else 5))
        & (np.max(reference_diff[:, :, 1:], axis=2) <= 5)
        & (chroma <= 7)
        & (np.abs(detail) <= 4)
        & (np.abs(residual) <= 32)
    )
    if geometry.mean() < 0.32:
        return None
    offset = float(np.median(residual[geometry]))
    if abs(offset) > 3.5:
        return None
    residual -= offset
    smooth = cv2.GaussianBlur(np.where(geometry, residual, 0), (0, 0), 3)
    coverage = cv2.GaussianBlur(geometry.astype(np.float32), (0, 0), 3)
    smooth /= np.maximum(coverage, 0.01)
    support = (np.abs(smooth) >= (3.25 if anchored else 4.5)) & (coverage >= 0.78)
    if support.mean() > 0.12:
        return None
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        support.astype(np.uint8), connectivity=8
    )
    minimum = max(14, round(support.size * (0.00065 if anchored else 0.001)))
    accepted = np.zeros_like(support)
    for part in range(1, count):
        if stats[part, cv2.CC_STAT_AREA] >= minimum:
            accepted |= labels == part
    if not accepted.any():
        return None
    interior = cv2.erode(geometry.astype(np.uint8), np.ones((3, 3), np.uint8)) != 0
    alpha = cv2.GaussianBlur(accepted.astype(np.float32), (0, 0), 1.5)
    correction = np.where(interior & (alpha > 0.075), -smooth * alpha, 0)
    y, x = np.nonzero(np.abs(correction) >= 0.65)
    if x.size < minimum:
        return None
    left, top, right, bottom = (
        int(x.min()),
        int(y.min()),
        int(x.max()) + 1,
        int(y.max()) + 1,
    )
    return Correction(
        (left, top, right, bottom),
        np.clip(np.round(correction[top:bottom, left:right] * 4), -127, 127).astype(
            np.int8
        ),
        first[2] or last[2],
    )


def _repeat(a: Correction, b: Correction) -> bool:
    x1, y1, x2, y2 = a.bounds
    u1, v1, u2, v2 = b.bounds
    overlap = max(0, min(x2, u2) - max(x1, u1)) * max(0, min(y2, v2) - max(y1, v1))
    area = min((x2 - x1) * (y2 - y1), (u2 - u1) * (v2 - v1))
    return overlap >= 0.25 * area and np.sign(a.luma.sum()) == np.sign(b.luma.sum())


@contextmanager
def _process(command: list[str], *, encode: bool = False) -> Iterator[BinaryIO]:
    with TemporaryFile() as error:
        with subprocess.Popen(
            command,
            stdin=subprocess.PIPE if encode else subprocess.DEVNULL,
            stderr=error,
            stdout=subprocess.DEVNULL if encode else subprocess.PIPE,
        ) as process:
            pipe = process.stdin if encode else process.stdout
            assert pipe is not None
            try:
                with pipe:
                    yield pipe
                if process.wait(timeout=45) != 0:
                    raise ValueError("A leitura ou a codificação local do take falhou.")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)


def _decoded(
    path: Path, clock: VideoClock, fmt: str, byte_count: int, scale: str | None = None
) -> Iterator[bytes]:
    command = [
        *FFMPEG,
        *MOV,
        "-noautorotate",
        "-threads",
        "2",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
        "-fps_mode",
        "passthrough",
        *(["-vf", scale, "-filter_threads", "1"] if scale else []),
        "-pix_fmt",
        fmt,
        "-f",
        "rawvideo",
        "-threads:v",
        "1",
        "pipe:1",
    ]
    with _process(command) as stream:
        for _ in range(clock.frames):
            frame = stream.read(byte_count)
            if len(frame) != byte_count:
                raise ValueError("O decodificador entregou um quadro incompleto.")
            yield frame
        if stream.read(1):
            raise ValueError("O decodificador entregou quadros extras.")


def _frame_references(
    paths: Sequence[Path], size: tuple[int, int]
) -> tuple[Reference, ...]:
    references = []
    for path in paths:
        with Image.open(path) as image:
            fitted = ImageOps.fit(
                ImageOps.exif_transpose(image).convert("RGB"),
                size,
                Image.Resampling.LANCZOS,
            )
            references.append(Reference.from_bgr(np.asarray(fitted)[:, :, ::-1]))
    return tuple(references)


def _scan(
    path: Path,
    clock: VideoClock,
    archive: ZipFile,
    size: tuple[int, int],
    references: Sequence[Path],
    progress: Callable[[float], bool],
) -> dict:
    width, height = size
    lag = min(max(1, round(float(clock.fps) * 1.15)), max(1, clock.frames // 2))
    lag = min(lag, 72)
    minimum_gap = min(lag, max(1, round(float(clock.fps) * 0.35)))
    window: deque[Reference] = deque()
    known = _frame_references(references, size)
    pending: Correction | None = None
    confirmed = False
    source_index = 0
    corrected = 0
    tracked = 0
    intervals: list[list[int]] = []
    with_frames = _decoded(
        path, clock, "bgr24", width * height * 3, f"scale={width}:{height}:flags=area"
    )

    def save(index: int, detection: Correction) -> None:
        nonlocal corrected, tracked
        archive.writestr(
            str(index),
            np.asarray(detection.bounds, dtype="<u4").tobytes()
            + detection.luma.tobytes(),
        )
        corrected += 1
        tracked += int(detection.moving)
        if intervals and intervals[-1][1] == index:
            intervals[-1][1] = index + 1
        elif len(intervals) < 100:
            intervals.append([index, index + 1])

    try:
        for index in range(clock.frames):
            if index % 32 == 0:
                _check_progress(progress, 0.70 * index / clock.frames)
            lower = max(0, index - lag)
            upper = min(clock.frames - 1, index + lag)
            if index > lag:
                window.popleft()
            while source_index <= upper:
                pixels = np.frombuffer(next(with_frames), np.uint8).reshape(
                    height, width, 3
                )
                window.append(Reference.from_bgr(pixels))
                source_index += 1
            frame = window[index - lower]
            candidate = None
            if index - lower >= minimum_gap and upper - index >= minimum_gap:
                candidate = _detect(frame, window[0], window[-1])
            if candidate is None and len(known) == 2:
                candidate = _detect(frame, *known, anchored=True)
            matching = (
                pending is not None
                and candidate is not None
                and _repeat(pending, candidate)
            )
            if pending is not None and (matching or confirmed):
                save(index - 1, pending)
            pending, confirmed = candidate, matching
        if pending is not None and confirmed:
            save(clock.frames - 1, pending)
        for _ in with_frames:
            raise ValueError("O estado do decodificador divergiu da análise.")
    finally:
        with_frames.close()
    return {
        "correctedFrames": corrected,
        "trackedFrames": tracked,
        "frameRanges": intervals,
    }


def _video_format(path: Path) -> dict:
    raw = _run(
        [
            "ffprobe",
            "-v",
            "error",
            *MOV,
            "-select_streams",
            "V:0",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ],
        timeout=60,
    )
    video = json.loads(raw)["streams"][0]
    if (
        video.get("pix_fmt") not in {"yuv420p", "yuvj420p"}
        or video.get("field_order") not in {None, "unknown", "progressive"}
        or any(item.get("rotation") for item in video.get("side_data_list", []))
    ):
        raise UnsupportedBackgroundFormat(
            "O formato nativo de imagem está fora do compositor atual."
        )
    return video


def _encode(
    source: Path,
    output: Path,
    archive: ZipFile,
    size: tuple[int, int],
    clock: VideoClock,
    metadata: dict,
    audio: list[dict],
    encoder: str,
    progress: Callable[[float], bool],
) -> None:
    width, height = clock.width, clock.height
    plane_bytes = width * height
    full_range = (
        metadata.get("color_range") == "pc" or metadata["pix_fmt"] == "yuvj420p"
    )
    fmt = metadata["pix_fmt"]
    colors = []
    for option, field in (
        ("-colorspace", "color_space"),
        ("-color_primaries", "color_primaries"),
        ("-color_trc", "color_transfer"),
        ("-color_range", "color_range"),
    ):
        if metadata.get(field) not in {None, "", "unknown", "unspecified"}:
            colors.extend((option, metadata[field]))
    aspect = metadata.get("sample_aspect_ratio")
    fmt_args = (
        ["-vf", f"setsar={aspect.replace(':', '/')}"]
        if aspect not in {None, "N/A", "0:1", "1:1"}
        else []
    )
    codec_args = (
        ["-preset", "p6", "-tune", "hq", "-rc", "constqp", "-qp", "16"]
        if encoder == "h264_nvenc"
        else ["-preset", "fast", "-crf", "14", "-threads:v", "2"]
    )
    timescale = lcm(
        1000,
        clock.fps.numerator,
        *(Fraction(s["time_base"]).denominator for s in audio),
    )
    command = [
        *FFMPEG,
        "-f",
        "rawvideo",
        "-pixel_format",
        fmt,
        "-video_size",
        f"{width}x{height}",
        "-framerate",
        str(clock.fps),
        "-i",
        "pipe:0",
        *MOV,
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-map",
        "1:a?",
        *fmt_args,
        "-c:v",
        encoder,
        *codec_args,
        "-pix_fmt",
        fmt,
        *colors,
        "-c:a",
        "copy",
        "-video_track_timescale",
        str(clock.fps.numerator * 512),
        "-movie_timescale",
        str(timescale),
        "-movflags",
        "+faststart",
        str(output),
    ]
    indices = set(archive.namelist())
    view_width, view_height = size
    patches = np.zeros((view_height, view_width), dtype=np.float32)
    with _process(command, encode=True) as encoded:
        for index, source_frame in enumerate(
            _decoded(source, clock, fmt, plane_bytes * 3 // 2)
        ):
            if index % 32 == 0:
                _check_progress(progress, 0.70 + 0.26 * index / clock.frames)
            if str(index) in indices:
                record = archive.read(str(index))
                x1, y1, x2, y2 = map(int, np.frombuffer(record[:16], "<u4"))
                patches.fill(0)
                patches[y1:y2, x1:x2] = np.frombuffer(record[16:], np.int8).reshape(
                    y2 - y1, x2 - x1
                )
                delta = cv2.resize(
                    patches, (width, height), interpolation=cv2.INTER_LINEAR
                )
                delta = np.round(delta * (0.25 if full_range else 219 / 1020)).astype(
                    np.int16
                )
                owned = bytearray(source_frame)
                y = np.frombuffer(owned, np.uint8, plane_bytes).reshape(height, width)
                changed = delta != 0
                y[changed] = np.clip(
                    y[changed].astype(np.int16) + delta[changed], 0, 255
                )
                encoded.write(owned)
            else:
                encoded.write(source_frame)


def repair_background(
    source: Path,
    output: Path,
    references: Sequence[Path] = (),
    *,
    encoder: str = "h264_nvenc",
    progress: Callable[[float], bool] = lambda _: True,
) -> dict:
    """Return checked native output and a sparse list of repaired source intervals."""
    cv2.setNumThreads(2)
    _check_progress(progress, 0)
    try:
        clock, audio = _probe(source, "ffprobe", 120)
    except (KeyError, ValueError, IndexError) as error:
        raise UnsupportedBackgroundFormat(
            "O timecode do vídeo não pôde ser preservado pelo compositor."
        ) from error
    if clock.width % 2 or clock.height % 2:
        raise UnsupportedBackgroundFormat(
            "O vídeo precisa ter dimensões pares no perfil H.264 atual."
        )
    metadata = _video_format(source)
    scale = min(1.0, 416 / max(clock.width, clock.height))
    size = max(1, round(clock.width * scale)), max(1, round(clock.height * scale))
    with TemporaryFile(dir=output.parent) as spool:
        with ZipFile(spool, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
            result = _scan(source, clock, archive, size, references, progress)
        if result["correctedFrames"]:
            with ZipFile(spool, "r") as archive:
                _encode(
                    source,
                    output,
                    archive,
                    size,
                    clock,
                    metadata,
                    audio,
                    encoder,
                    progress,
                )
            _check_progress(progress, 0.97)
            actual, result_audio = _probe(output, "ffprobe", 120)
            if (
                actual != clock
                or audio != result_audio
                or (
                    audio
                    and _audio_hashes("ffmpeg", source, 120)
                    != _audio_hashes("ffmpeg", output, 120)
                )
            ):
                raise ValueError(
                    "A composição alterou a duração, a cadência ou o áudio."
                )
    return {
        **result,
        "width": clock.width,
        "height": clock.height,
        "fps": str(clock.fps),
        "frames": clock.frames,
        "audioTracks": len(audio),
    }
