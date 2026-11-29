"""Measure directional covers at two edit boundaries using original frame timestamps."""

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from app.workspace.errors import WorkspaceError
from app.workspace.media import MP4, _input_options, _run

from .contracts import FPS

WINDOW = 2 * FPS
MAX_SAMPLES = 240


def decode(path: Path, first: int, end: int):
    with TemporaryDirectory(prefix="artifex-cut-") as temporary:
        directory = Path(temporary)
        _run(
            "ffmpeg",
            [
                "-v",
                "error",
                "-nostdin",
                "-threads",
                "1",
                "-filter_threads",
                "1",
                "-ss",
                f"{first / FPS:.9f}",
                *_input_options(MP4),
                "-i",
                str(path),
                "-t",
                f"{(end - first) / FPS:.9f}",
                "-map",
                "0:V:0",
                "-an",
                "-vf",
                "scale=96:64:flags=area",
                "-fps_mode",
                "passthrough",
                "-frames:v",
                str(MAX_SAMPLES + 1),
                "-enc_time_base",
                "1:1000000",
                "-frame_pts",
                "1",
                "-c:v",
                "ppm",
                "-f",
                "image2",
                str(directory / "%d.ppm"),
            ],
        )
        files = sorted(directory.glob("*.ppm"), key=lambda item: int(item.stem))
        if len(files) > MAX_SAMPLES:
            raise WorkspaceError(
                422,
                "CUT_SAMPLE_LIMIT",
                "O trecho excede 240 quadros por janela de análise.",
            )
        if not files:
            raise WorkspaceError(
                422,
                "CUT_NO_FRAMES",
                "O trecho selecionado não contém quadros decodificáveis.",
            )
        tiles = []
        for item in files:
            frame = cv2.imdecode(
                np.frombuffer(item.read_bytes(), np.uint8), cv2.IMREAD_COLOR
            )
            if frame is None:
                raise WorkspaceError(
                    422, "CUT_FRAME_INVALID", "Falha ao ler um quadro da análise."
                )
            tiles.append(cv2.resize(frame, (12, 8), interpolation=cv2.INTER_AREA))
        times = np.array([first / FPS + int(item.stem) / 1e6 for item in files])
        return times, np.asarray(tiles, dtype=np.int16)


@dataclass
class Cover:
    frame: int
    direction: str
    speed: float  # fractions of picture width or height per second
    color: np.ndarray
    coverage: float


def covers(times, tiles, first, end, opening):
    ticks = np.floor(times * FPS + 0.5).astype(int)
    # The 24 fps assembly keeps the last source image assigned to each tick.
    # Faster source images still contribute evidence of the moving edge.
    visible = np.r_[ticks[1:] != ticks[:-1], True]
    # Traverse towards a covered frame in both cases. Reverse the inferred
    # direction on the incoming shot to express motion in playback order.
    if opening:
        times, tiles, ticks, visible = (
            times[::-1],
            tiles[::-1],
            ticks[::-1],
            visible[::-1],
        )
    result = []
    for i in range(3, len(times)):
        tick = int(ticks[i])
        if not visible[i] or not first <= tick < end:
            continue
        color = np.median(tiles[i], axis=(0, 1))
        near = np.max(np.abs(tiles[: i + 1] - color), axis=3) < 19
        coverage = near[-1].mean()
        if coverage < 0.82:
            continue
        # Start at the last mostly uncovered image. A flat shot and an
        # instantaneous switch to black offer no moving boundary to match.
        clear = np.flatnonzero(near.mean(axis=(1, 2)) < 0.22)
        if not len(clear):
            continue
        start = clear[-1]
        elapsed = np.abs(times[start : i + 1] - times[start])
        for axis, names in ((1, ("esquerda", "direita")), (2, ("cima", "baixo"))):
            strips = near[start:].mean(axis=axis) >= 0.65
            valid = ~strips[0] & strips[-1]
            if valid.mean() < 0.7:
                continue
            position = (np.flatnonzero(valid) + 0.5) / len(valid)
            arrival = elapsed[np.argmax(strips[:, valid], axis=0)]
            if np.ptp(arrival) < 0.06 or len(np.unique(arrival)) < 3:
                continue
            correlation = np.corrcoef(position, arrival)[0, 1]
            if abs(correlation) < 0.90:
                continue
            slope = np.polyfit(position, arrival, 1)[0]
            direction = names[int((slope > 0) != opening)]
            result.append(
                Cover(tick, direction, 1 / abs(slope), color, float(coverage))
            )
    return result


def suggest(pair):
    sides = []
    for index, (clip, path) in enumerate(pair):
        first, end = clip["sourceInFrame"], clip["sourceOutFrame"]
        if index:
            end = min(end, first + WINDOW)
        else:
            first = max(first, end - WINDOW)
        times, tiles = decode(path, first, end)
        sides.append(covers(times, tiles, first, end, opening=bool(index)))
    best = None
    for left in sides[0]:
        for right in sides[1]:
            color_delta = float(np.max(np.abs(left.color - right.color)))
            ratio = max(left.speed, right.speed) / min(left.speed, right.speed)
            if left.direction != right.direction or ratio > 2 or color_delta > 25:
                continue
            trimmed = (
                pair[0][0]["sourceOutFrame"]
                - left.frame
                - 1
                + right.frame
                - pair[1][0]["sourceInFrame"]
            )
            rank = (
                color_delta / 25
                + ratio
                - 1
                + 2
                - left.coverage
                - right.coverage
                + trimmed / (4 * WINDOW)
            )
            if best is None or rank < best[0]:
                best = (rank, left, right)
    if best is None:
        return {"status": "no_match"}
    _, left, right = best
    return {
        "status": "suggested",
        "leftOutFrame": left.frame + 1,
        "rightInFrame": right.frame,
        "direction": left.direction,
        "coveragePercent": round(100 * min(left.coverage, right.coverage)),
    }
