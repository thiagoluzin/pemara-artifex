"""Measure and finish a fixed-camera H3 candidate before it reaches human review."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil, isfinite
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory, TemporaryFile
from typing import Literal

from PIL import Image, ImageChops, ImageFilter, ImageStat

from .cinema_continuity import _probe, compose_locked_take, file_sha256

Box = tuple[int, int, int, int]
Span = tuple[int, int]  # [start, end) in source frames
BACKGROUND_STRUCTURE_TOLERANCE = 12.0
OPENING_STRUCTURE_TOLERANCE = 22.0


@dataclass(frozen=True)
class ColorProbe:
    name: str
    box: Box


@dataclass(frozen=True)
class ReviewPolicy:
    motion_box: Box
    background: tuple[ColorProbe, ...]
    motion_threshold: float = 1.1
    luma_tolerance: float = 4.0
    chroma_tolerance: float = 4.0
    preserve_holds: bool = False
    verify_opening: bool = False


@dataclass(frozen=True)
class ColorDrift:
    region: str
    kind: Literal["luma", "chroma"]
    frames: Span
    peak_frame: int
    delta_y_cb_cr: tuple[float, float, float]
    box: Box | None = None


@dataclass(frozen=True)
class PoseBlend:
    frames: Span
    lowest_relative_error: float


@dataclass(frozen=True)
class OpeningMismatch:
    frames: Span
    minimum_distance: float


@dataclass(frozen=True)
class ReviewNote:
    kind: Literal[
        "slow_motion", "uncertain_motion", "preserved_hold", "unstable_background"
    ]
    frames: Span
    region: str | None = None
    box: Box | None = None


@dataclass(frozen=True)
class TakeReview:
    sha256: str
    plate_sha256: str
    fps: str
    frames: int
    long_holds: tuple[Span, ...]
    color_drifts: tuple[ColorDrift, ...]
    keep_frames: tuple[Span, ...] | None
    trim_blocker: Literal["no_movement", "audio_present", "visible_jump"] | None
    pose_blends: tuple[PoseBlend, ...] = ()
    notes: tuple[ReviewNote, ...] = ()
    opening_mismatch: OpeningMismatch | None = None

    @property
    def reject(self) -> bool:
        return bool(
            self.color_drifts
            or self.trim_blocker
            or self.pose_blends
            or self.opening_mismatch
        )


@dataclass(frozen=True)
class RetakeRequest:
    attempt: int
    rejected_sha256: str
    review: TakeReview
    additional_prompt: str
    source_frames: tuple[Span, ...] | None = None


@dataclass(frozen=True)
class TakeAttempt:
    source_sha256: str
    review: TakeReview
    after_trim: TakeReview | None
    correction: RetakeRequest | None
    background_protection: dict | None = None


@dataclass(frozen=True)
class TakeOutcome:
    status: Literal["review_ready", "needs_retake", "waiting_for_retry"]
    attempts: tuple[TakeAttempt, ...]
    output_sha256: str | None = None


def _runs(flags: Sequence[bool]) -> Iterator[Span]:
    start = None
    for index, selected in enumerate(flags):
        if selected and start is None:
            start = index
        elif not selected and start is not None:
            yield start, index
            start = None
    if start is not None:
        yield start, len(flags)


def _sample_frames(
    take: Path,
    bounds: Box,
    ffmpeg: str,
    timeout: float,
) -> Iterator[Image.Image]:
    left, top, right, bottom = bounds
    width, height = right - left, bottom - top
    ratio = min(1, 384 / max(width, height))
    size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
    filters = f"format=rgb24,crop={width}:{height}:{left}:{top}:exact=1"
    if size != (width, height):
        filters += f",scale={size[0]}:{size[1]}:flags=area"
    frame_bytes = size[0] * size[1] * 3
    with TemporaryFile() as decoded:
        subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-protocol_whitelist",
                "file,pipe",
                "-f",
                "mov",
                "-i",
                str(take),
                "-map",
                "0:v:0",
                "-vf",
                filters,
                "-an",
                "-fps_mode",
                "passthrough",
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "pipe:1",
            ],
            stdout=decoded,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=True,
        )
        decoded.seek(0)
        for data in iter(lambda: decoded.read(frame_bytes), b""):
            yield Image.frombytes("RGB", size, data)


def _inside_sample(box: Box, bounds: Box, size: tuple[int, int]) -> Box:
    x0, y0, x1, y1 = bounds
    x, y, right, bottom = box
    sx, sy = size[0] / (x1 - x0), size[1] / (y1 - y0)
    return (
        int((x - x0) * sx),
        int((y - y0) * sy),
        min(size[0], ceil((right - x0) * sx)),
        min(size[1], ceil((bottom - y0) * sy)),
    )


def _difference(a: Image.Image, b: Image.Image) -> float:
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def _pose_sample(image: Image.Image, box: Box) -> Image.Image:
    return (
        image.crop(box)
        .convert("L")
        .resize((112, 120), Image.Resampling.BOX)
        .filter(ImageFilter.GaussianBlur(0.8))
    )


def _inspect_opening(
    poses: list[Image.Image], reference: Image.Image, fps: Fraction
) -> OpeningMismatch | None:
    initial = poses[: ceil(fps / 4)]
    # Subtract the mean luminance offset so a relight is not mistaken for a lost composition.
    distance = min(
        2
        * ImageStat.Stat(
            ImageChops.subtract(pose, reference, scale=2, offset=128)
        ).stddev[0]
        for pose in initial
    )
    if distance > OPENING_STRUCTURE_TOLERANCE:
        return OpeningMismatch((0, len(initial)), round(distance, 3))
    return None


def _local_motion(a: Image.Image, b: Image.Image) -> float:
    delta = ImageChops.difference(a, b)
    width, height = delta.size
    tile_means = (
        ImageStat.Stat(
            delta.crop(
                (
                    x * width // 4,
                    y * height // 4,
                    (x + 1) * width // 4,
                    (y + 1) * height // 4,
                )
            )
        ).mean[0]
        for y in range(4)
        for x in range(4)
    )
    return max(ImageStat.Stat(delta).mean[0], max(tile_means) / 4)


def _check_slow_motion(
    poses: list[Image.Image],
    span: Span,
    fps: Fraction,
    threshold: float,
) -> Literal["still", "slow_motion", "uncertain_motion"]:
    start, end = span
    lag = min(end - start - 1, max(2, round(fps / 2)))
    hop = max(1, round(fps / 6))
    offsets = list(range(start, end - lag, hop))
    if offsets[-1] != end - lag - 1:
        offsets.append(end - lag - 1)
    progression = 0
    changed = False
    for t in offsets:
        opening, middle, closing = poses[t], poses[t + lag // 2], poses[t + lag]
        net = _local_motion(opening, closing)
        changed = changed or net >= threshold / 2
        if net >= threshold:
            path = _local_motion(opening, middle) + _local_motion(middle, closing)
            if net >= 0.65 * path:
                progression += 1
    if progression >= max(2, ceil(2 * len(offsets) / 3)):
        return "slow_motion"
    return "uncertain_motion" if changed else "still"


def _detect_pose_blends(
    poses: list[Image.Image], fps: Fraction
) -> tuple[PoseBlend, ...]:
    # A dissolve resembles a weighted average of two poses at the same screen coordinates.
    first, last = poses[0].tobytes(), poses[-1].tobytes()
    opening, closing = fmean(first), fmean(last)
    axes = [
        (index, a - opening, b - closing - (a - opening))
        for index, (a, b) in enumerate(zip(first, last, strict=True))
    ]
    points = [point for point in axes if abs(point[2]) >= 28]
    if len(points) < len(first) / 50:
        return ()
    energy = sum(direction * direction for _, _, direction in points)
    errors = []
    for pose in poses:
        frame = pose.tobytes()
        level = fmean(frame)
        delta = [
            (frame[i] - level - origin, direction) for i, origin, direction in points
        ]
        fraction = sum(value * direction for value, direction in delta) / energy
        if not 0.2 <= fraction <= 0.8:
            errors.append(1.0)
            continue
        errors.append(
            (
                sum((value - fraction * direction) ** 2 for value, direction in delta)
                / energy
            )
            ** 0.5
        )
    return tuple(
        PoseBlend((start, end), round(min(errors[start:end]), 3))
        for start, end in _runs([error < 0.22 for error in errors])
        if end - start >= ceil(fps / 4)
    )


def _plan_cuts(
    poses: list[Image.Image],
    fps: Fraction,
    motion_threshold: float,
    has_audio: bool,
    *,
    preserve_holds: bool = False,
) -> tuple[
    tuple[Span, ...],
    tuple[Span, ...] | None,
    Literal["no_movement", "audio_present", "visible_jump"] | None,
    tuple[ReviewNote, ...],
]:
    last = len(poses) - 1
    if last == 0:
        return (), None, "no_movement", ()
    lag = min(last, max(1, round(fps / 6)))
    normalized = [
        pose.point(lambda px, lift=128 - round(ImageStat.Stat(pose).mean[0]): px + lift)
        for pose in poses
    ]
    motion = [_difference(a, b) for a, b in zip(normalized, normalized[lag:])]
    quiet = [
        motion[min(max(0, frame - lag // 2), len(motion) - 1)] < motion_threshold
        for frame in range(len(poses))
    ]
    holds, notes = [], []
    for span in _runs(quiet):
        if span[1] - span[0] <= fps:
            continue
        evidence = _check_slow_motion(normalized, span, fps, motion_threshold)
        if evidence != "still":
            notes.append(ReviewNote(evidence, span))
        elif preserve_holds:
            notes.append(ReviewNote("preserved_hold", span))
        else:
            holds.append(span)
    holds, notes = tuple(holds), tuple(notes)
    if not holds:
        return (), None, None, notes
    if holds == ((0, len(poses)),):
        return holds, None, "no_movement", notes
    if has_audio:
        return holds, None, "audio_present", notes

    retained = max(1, int(fps / 2))
    cuts = []
    for start, end in holds:
        if start == 0:
            cuts.append((0, end - retained))
        elif end == len(poses):
            cuts.append((start + retained, end))
        else:
            first = start + (retained + 1) // 2
            stop = end - retained // 2
            if _local_motion(poses[first - 1], poses[stop]) > 2 * motion_threshold:
                return holds, None, "visible_jump", notes
            cuts.append((first, stop))
    keep = []
    previous_end = 0
    for start, end in [*cuts, (len(poses), len(poses))]:
        if start > previous_end:
            keep.append((previous_end, start))
        previous_end = end
    return holds, tuple(keep), None, notes


def inspect_fixed_take(
    take: Path,
    plate: Path,
    policy: ReviewPolicy,
    *,
    ffmpeg: str = "ffmpeg",
    ffprobe: str = "ffprobe",
    timeout: float = 180,
) -> TakeReview:
    """Inspect the composed frames. Probes describe background visible during the entire action."""
    take = take.resolve(strict=True)
    plate = plate.resolve(strict=True)
    hashes = file_sha256(take), file_sha256(plate)
    clock, audio = _probe(take, ffprobe, timeout)
    boxes = (policy.motion_box, *(probe.box for probe in policy.background))
    thresholds = (
        policy.motion_threshold,
        policy.luma_tolerance,
        policy.chroma_tolerance,
    )
    if not policy.background or any(not isfinite(t) or t <= 0 for t in thresholds):
        raise ValueError("A revisão requer amostras de fundo e tolerâncias positivas.")
    if len({probe.box for probe in policy.background}) != len(policy.background):
        raise ValueError("Cada amostra do fundo precisa ter uma posição distinta.")
    if any(
        not (0 <= x < r <= clock.width and 0 <= y < b <= clock.height)
        for x, y, r, b in boxes
    ):
        raise ValueError("As regiões de revisão precisam caber no quadro.")
    bounds = (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )
    with Image.open(plate) as opening:
        if opening.size != (clock.width, clock.height):
            raise ValueError(
                "A referência de cor precisa ter a geometria do take composto."
            )
        reference = opening.convert("RGB").crop(bounds)

    poses = []
    expected_pose = None
    swatches: list[list[tuple[float, float, float, float]]] = [
        [] for _ in policy.background
    ]
    for index, frame in enumerate(_sample_frames(take, bounds, ffmpeg, timeout)):
        if index == 0:
            motion_box, *background = [
                _inside_sample(box, bounds, frame.size) for box in boxes
            ]
            resized = reference.resize(frame.size, Image.Resampling.BOX)
            if policy.verify_opening:
                expected_pose = _pose_sample(resized, motion_box)
            approved = resized.convert("YCbCr")
            expected = [
                (patch, ImageStat.Stat(patch).mean)
                for patch in (approved.crop(box) for box in background)
            ]
        poses.append(_pose_sample(frame, motion_box))
        current = frame.convert("YCbCr")
        for box, (base, baseline), region in zip(
            background, expected, swatches, strict=True
        ):
            patch = current.crop(box)
            y, cb, cr = (
                value - target
                for value, target in zip(
                    ImageStat.Stat(patch).mean, baseline, strict=True
                )
            )
            difference = ImageChops.subtract(patch, base, scale=2, offset=128)
            region.append((y, cb, cr, 2 * max(ImageStat.Stat(difference).stddev)))
    if len(poses) != clock.frames or hashes != (file_sha256(take), file_sha256(plate)):
        raise ValueError("Os quadros ou as entradas mudaram durante a revisão.")

    drifts, background_notes = [], []
    minimum_frames = max(1, ceil(clock.fps / 8))
    for probe, deltas in zip(policy.background, swatches, strict=True):
        tests: tuple[tuple[Literal["luma", "chroma"], list[float], float], ...] = (
            ("luma", [abs(y) for y, _, _, _ in deltas], policy.luma_tolerance),
            (
                "chroma",
                [max(abs(cb), abs(cr)) for _, cb, cr, _ in deltas],
                policy.chroma_tolerance,
            ),
        )
        stable = [entry[3] <= BACKGROUND_STRUCTURE_TOLERANCE for entry in deltas]
        concerning = [
            not valid
            and (luma > policy.luma_tolerance or color > policy.chroma_tolerance)
            for valid, luma, color in zip(stable, tests[0][1], tests[1][1], strict=True)
        ]
        background_notes.extend(
            ReviewNote("unstable_background", (start, end), probe.name, probe.box)
            for start, end in _runs(concerning)
            if end - start >= minimum_frames
        )
        for kind, errors, tolerance in tests:
            for start, end in _runs(
                [
                    valid and error > tolerance
                    for valid, error in zip(stable, errors, strict=True)
                ]
            ):
                if end - start >= minimum_frames:
                    peak = max(range(start, end), key=errors.__getitem__)
                    y, cb, cr, _ = deltas[peak]
                    drifts.append(
                        ColorDrift(
                            probe.name,
                            kind,
                            (start, end),
                            peak,
                            (round(y, 3), round(cb, 3), round(cr, 3)),
                            probe.box,
                        )
                    )

    holds, keep, blocker, motion_notes = _plan_cuts(
        poses,
        clock.fps,
        policy.motion_threshold,
        bool(audio),
        preserve_holds=policy.preserve_holds,
    )
    return TakeReview(
        *hashes,
        str(clock.fps),
        clock.frames,
        holds,
        tuple(drifts),
        keep,
        blocker,
        _detect_pose_blends(poses, clock.fps),
        (*motion_notes, *background_notes),
        _inspect_opening(poses, expected_pose, clock.fps) if expected_pose else None,
    )


def _source_spans(span: Span, source_frames: tuple[Span, ...] | None) -> Iterator[Span]:
    if source_frames is None:
        yield span
        return
    offset = 0
    for first, last in source_frames:
        stop = offset + last - first
        start = max(span[0], offset)
        end = min(span[1], stop)
        if start < end:
            yield first + start - offset, first + end - offset
        offset = stop


def request_retake(
    review: TakeReview,
    attempt: int,
    *,
    source_frames: tuple[Span, ...] | None = None,
) -> RetakeRequest:
    fps = Fraction(review.fps)
    instructions = []

    def timed(spans: Sequence[Span]) -> str:
        return ", ".join(
            f"{float(a / fps):.2f} to {float(b / fps):.2f} s"
            for span in spans
            for a, b in _source_spans(span, source_frames)
        )

    if review.long_holds:
        spans = timed(review.long_holds)
        instructions.append(
            f"Keep the intended action progressing with small, continuous natural motion, especially during {spans}. "
            "Begin the movement in the first half second and carry a subtle follow-through to the closing pose."
        )
    if review.pose_blends:
        spans = timed(tuple(blend.frames for blend in review.pose_blends))
        instructions.append(
            f"Show one clear, coherent pose of the subject in each frame. Move through the intermediate positions with continuous physical motion, especially during {spans}."
        )
    if review.opening_mismatch:
        span = timed((review.opening_mismatch.frames,))
        instructions.append(
            f"Match the exact opening composition during {span}. Keep the subject at the opening "
            "reference's screen position and scale, then move continuously from that pose."
        )
    by_region: dict[tuple[str, str], list[ColorDrift]] = {}

    def magnitude(drift: ColorDrift) -> float:
        y, cb, cr = drift.delta_y_cb_cr
        return abs(y) if drift.kind == "luma" else max(abs(cb), abs(cr))

    for drift in review.color_drifts:
        by_region.setdefault((drift.region, drift.kind), []).append(drift)
    for drift in sorted(
        (max(samples, key=magnitude) for samples in by_region.values()),
        key=magnitude,
        reverse=True,
    )[:4]:
        detail = "brightness" if drift.kind == "luma" else "color"
        instructions.append(
            f"Match the opening reference's {detail} on the {drift.region}, especially during {timed((drift.frames,))}."
        )
        if drift.kind == "luma" and drift.delta_y_cb_cr[0] < 0:
            brighter = max(
                (
                    sample
                    for sample in by_region[(drift.region, drift.kind)]
                    if sample.delta_y_cb_cr[0] > 0
                ),
                key=magnitude,
                default=None,
            )
            if brighter is not None:
                instructions.append(
                    "Hold the brighter patch in that area at the opening reference's "
                    f"brightness during {timed((brighter.frames,))}."
                )
    instructions.append(
        "Preserve the same framing, actor, wardrobe, established lighting, and approved reference frames."
    )
    return RetakeRequest(
        attempt, review.sha256, review, " ".join(instructions), source_frames
    )


def finish_h3_take(
    candidate: Path,
    plate: Path,
    mask: Path,
    destination: Path,
    policy: ReviewPolicy,
    *,
    content_kind: str,
    region: tuple[int, int, int, int] | None = None,
    background_guard: Path | None = None,
    render_retry: Callable[[RetakeRequest], Path | None] | None = None,
    authorized_retries: int = 0,
    encoder: str = "h264_nvenc",
) -> TakeOutcome:
    """Finish a take. The authorized job adapter returns None while the retake is pending."""
    if authorized_retries < 0 or (authorized_retries and render_retry is None):
        raise ValueError("A nova geração exige um adaptador de job autorizado.")
    if (
        destination.suffix.lower() != ".mp4"
        or destination.exists()
        or destination.is_symlink()
    ):
        raise ValueError("A revisão automática precisa de um destino MP4 novo.")

    history = []
    original_context = None
    with TemporaryDirectory(prefix="artifex-review-", dir=destination.parent) as folder:
        staged = Path(folder)
        for index in range(authorized_retries + 1):
            options = dict(
                content_kind=content_kind,
                camera="fixed",
                region=region,
                encoder=encoder,
                background_guard=background_guard,
            )
            composed = staged / f"{index}-composto.mp4"
            receipt = compose_locked_take(candidate, plate, mask, composed, **options)
            review = inspect_fixed_take(composed, plate, policy)
            if (
                review.sha256 != receipt["output_sha256"]
                or review.plate_sha256 != receipt["plate_sha256"]
            ):
                raise ValueError("As entradas mudaram desde a composição do take.")
            context = (
                review.fps,
                review.frames,
                review.plate_sha256,
                receipt["mask_sha256"],
                receipt.get("background_protection", {}).get("guardSha256"),
                receipt["audio_tracks"],
            )
            if original_context is None:
                original_context = context
            elif context != original_context:
                raise ValueError(
                    "O retake mudou as referências, a cadência, a duração nativa ou as faixas de áudio."
                )
            after_trim = None
            background_protection = receipt.get("background_protection")
            if not review.reject and review.keep_frames:
                composed = staged / f"{index}-corte.mp4"
                trimmed = compose_locked_take(
                    candidate,
                    plate,
                    mask,
                    composed,
                    keep_frames=review.keep_frames,
                    **options,
                )
                identity_keys = ("source_sha256", "plate_sha256", "mask_sha256")
                if any(trimmed[key] != receipt[key] for key in identity_keys):
                    raise ValueError(
                        "As fontes do take mudaram entre a revisão e o corte."
                    )
                if trimmed.get("background_protection") != background_protection:
                    raise ValueError("A proteção do cenário mudou durante o corte.")
                cut_policy = (
                    replace(policy, verify_opening=False)
                    if review.keep_frames[0][0]
                    else policy
                )
                after_trim = inspect_fixed_take(composed, plate, cut_policy)
                if (
                    after_trim.sha256 != trimmed["output_sha256"]
                    or after_trim.plate_sha256 != trimmed["plate_sha256"]
                ):
                    raise ValueError("As entradas mudaram desde o corte do take.")
            verified = after_trim or review
            if not verified.long_holds and not verified.reject:
                destination.hardlink_to(composed)
                history.append(
                    TakeAttempt(
                        receipt["source_sha256"],
                        review,
                        after_trim,
                        None,
                        background_protection,
                    )
                )
                return TakeOutcome("review_ready", tuple(history), verified.sha256)

            correction = request_retake(
                verified,
                index + 2,
                source_frames=review.keep_frames if after_trim else None,
            )
            history.append(
                TakeAttempt(
                    receipt["source_sha256"],
                    review,
                    after_trim,
                    correction,
                    background_protection,
                )
            )
            if render_retry is not None and index < authorized_retries:
                next_take = render_retry(correction)
                if next_take is None:
                    return TakeOutcome("waiting_for_retry", tuple(history))
                candidate = next_take
    return TakeOutcome("needs_retake", tuple(history))
