"""Exercise the worker's cut, rejection and authorized retake with real local media."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw
import pytest

from services.worker.cinema_continuity import file_sha256
from services.worker.cinema_review import (
    ColorDrift,
    ColorProbe,
    RetakeRequest,
    ReviewPolicy,
    TakeReview,
    _inspect_opening,
    _plan_cuts,
    finish_h3_take,
    inspect_fixed_take,
    request_retake,
)


pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
    reason="requires FFmpeg",
)


def _fixture_take(
    path: Path,
    *,
    bad_light: bool = False,
    audio: bool = False,
    dissolve: bool = False,
    background_covered: bool = False,
) -> None:
    frames = []
    for i in range(124):
        frame = Image.new("RGB", (128, 72), (109, 111, 115))
        draw = ImageDraw.Draw(frame)
        if bad_light:
            draw.rectangle((96, 12, 117, 37), fill=(163, 138, 118))
        if background_covered and 20 <= i < 40:
            draw.rectangle((107, 12, 118, 37), fill=(12, 12, 12))
        x = 8 if dissolve else 8 + min(max(i - 36, 0), 18) + min(max(i - 90, 0), 18)
        draw.rectangle((x, 24, x + 18, 48), fill=(18, 40, 73))
        if dissolve:
            closing = Image.new("RGB", frame.size, (109, 111, 115))
            ImageDraw.Draw(closing).rectangle((44, 24, 62, 48), fill=(18, 40, 73))
            frame = Image.blend(frame, closing, i / 123)
        frames.append(frame.tobytes())
    inputs = (
        ["-f", "lavfi", "-i", "sine=sample_rate=48000:duration=5.166667", "-c:a", "aac"]
        if audio
        else []
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            "128x72",
            "-framerate",
            "24",
            "-i",
            "pipe:0",
            *inputs,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movie_timescale",
            "48000",
            str(path),
        ],
        input=b"".join(frames),
        check=True,
        timeout=20,
    )


@pytest.fixture
def scene(tmp_path: Path) -> tuple[Path, Path, ReviewPolicy]:
    plate = tmp_path / "plate.png"
    mask = tmp_path / "mask.png"
    Image.new("RGB", (128, 72), (109, 111, 115)).save(plate)
    matte = Image.new("L", (128, 72), 0)
    matte.paste(255, (5, 8, 122, 58))
    matte.save(mask)
    return (
        plate,
        mask,
        ReviewPolicy(
            (6, 20, 75, 53), (ColorProbe("wall beside the actor", (99, 15, 114, 34)),)
        ),
    )


def test_rejects_new_light_retries_once_and_cuts_holds(
    tmp_path: Path, scene: tuple[Path, Path, ReviewPolicy]
) -> None:
    plate, mask, policy = scene
    original, retry, final = (
        tmp_path / name for name in ("original.mp4", "retry.mp4", "final.mp4")
    )
    _fixture_take(original, bad_light=True)
    _fixture_take(retry)
    captured = []

    def render_retry(request: RetakeRequest) -> Path:
        assert not final.exists()
        captured.append(request)
        return retry

    original_hash = file_sha256(original)
    result = finish_h3_take(
        original,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        encoder="libx264",
        render_retry=render_retry,
        authorized_retries=1,
    )
    assert result.status == "review_ready"
    assert len(captured) == 1
    assert captured == [result.attempts[0].correction]
    assert captured[0].attempt == 2
    assert captured[0].review.long_holds
    assert {issue.kind for issue in captured[0].review.color_drifts} == {
        "luma",
        "chroma",
    }
    assert "wall beside the actor" in captured[0].additional_prompt
    assert "opening reference's brightness" in captured[0].additional_prompt
    assert "opening reference's color" in captured[0].additional_prompt
    assert "direction" not in captured[0].additional_prompt
    assert all(
        issue.box == policy.background[0].box
        for issue in captured[0].review.color_drifts
    )
    assert "continuous natural motion" in captured[0].additional_prompt
    kept = result.attempts[1].review.keep_frames
    assert kept and len(kept) > 1 and kept[0][0] > 0
    report = inspect_fixed_take(final, plate, policy)
    assert report.frames == sum(end - start for start, end in kept) < 124
    assert report.fps == "24"
    assert not report.reject and not report.long_holds
    assert file_sha256(final) == result.output_sha256
    assert file_sha256(original) == original_hash


def test_persistent_drift_returns_no_preview_and_consumes_only_the_authorized_retry(
    tmp_path: Path,
    scene: tuple[Path, Path, ReviewPolicy],
) -> None:
    plate, mask, policy = scene
    bad, final = tmp_path / "bad.mp4", tmp_path / "final.mp4"
    _fixture_take(bad, bad_light=True)
    called = []

    def still_bad(request: RetakeRequest) -> Path:
        called.append(request.attempt)
        return bad

    unapproved = finish_h3_take(
        bad,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        render_retry=still_bad,
        encoder="libx264",
    )
    assert not called and unapproved.status == "needs_retake"

    def waiting(request: RetakeRequest) -> None:
        called.append(request.attempt)

    deferred = finish_h3_take(
        bad,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        render_retry=waiting,
        authorized_retries=1,
        encoder="libx264",
    )
    assert called == [2] and deferred.status == "waiting_for_retry"
    assert deferred.attempts[0].correction and not final.exists()
    called.clear()

    retried = finish_h3_take(
        bad,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        render_retry=still_bad,
        authorized_retries=1,
        encoder="libx264",
    )
    assert called == [2] and len(retried.attempts) == 2
    assert retried.status == "needs_retake" and retried.output_sha256 is None
    assert not final.exists()


def test_hold_with_original_audio_requests_new_motion_without_cutting_the_audio(
    tmp_path: Path,
    scene: tuple[Path, Path, ReviewPolicy],
) -> None:
    plate, mask, policy = scene
    original, final = tmp_path / "dialogue.mp4", tmp_path / "final.mp4"
    _fixture_take(original, audio=True)
    outcome = finish_h3_take(
        original,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        encoder="libx264",
    )
    audit = outcome.attempts[0].review
    longest = max(end - start for start, end in audit.long_holds)
    assert Fraction(longest) / Fraction(audit.fps) > 1
    assert audit.trim_blocker == "audio_present" and audit.keep_frames is None
    assert outcome.status == "needs_retake"
    assert not final.exists()


def test_pose_dissolve_is_rejected_with_stable_lighting(
    tmp_path: Path, scene: tuple[Path, Path, ReviewPolicy]
) -> None:
    plate, mask, policy = scene
    source, final = tmp_path / "double.mp4", tmp_path / "final.mp4"
    _fixture_take(source, dissolve=True)
    outcome = finish_h3_take(
        source,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        encoder="libx264",
    )
    attempt = outcome.attempts[0]
    assert outcome.status == "needs_retake" and not final.exists()
    assert attempt.review.pose_blends and not attempt.review.color_drifts
    assert (
        attempt.correction
        and "one clear, coherent pose" in attempt.correction.additional_prompt
    )


@pytest.mark.parametrize(
    ("offset", "expected_note"),
    [
        (lambda i: i // 4, "slow_motion"),
        (lambda i: 2 if i >= 36 else 0, "uncertain_motion"),
    ],
)
def test_small_displacements_are_preserved(offset, expected_note) -> None:
    poses = []
    for i in range(72):
        frame = Image.new("L", (112, 120), 155)
        x = 12 + offset(i)
        ImageDraw.Draw(frame).rectangle((x, 45, x + 24, 69), fill=45)
        poses.append(frame)
    holds, keep, blocker, notes = _plan_cuts(poses, Fraction(24), 1.1, False)
    assert not holds and keep is None and blocker is None
    assert [(note.kind, note.frames) for note in notes] == [(expected_note, (0, 72))]


def test_covered_background_becomes_review_note_without_requesting_a_retake(
    tmp_path: Path,
    scene: tuple[Path, Path, ReviewPolicy],
) -> None:
    plate, mask, policy = scene
    policy = replace(policy, preserve_holds=True)
    source, final = tmp_path / "covered.mp4", tmp_path / "final.mp4"
    _fixture_take(source, background_covered=True)
    calls = []
    outcome = finish_h3_take(
        source,
        plate,
        mask,
        final,
        policy,
        content_kind="live_action",
        encoder="libx264",
        render_retry=lambda prompt: calls.append(prompt),
        authorized_retries=1,
    )
    assert outcome.status == "review_ready" and not calls
    report = outcome.attempts[0].review
    assert report.frames == 124 and not report.color_drifts and not report.keep_frames
    assert any(note.kind == "preserved_hold" for note in report.notes)
    covered = [note for note in report.notes if note.kind == "unstable_background"]
    assert (
        covered
        and covered[0].frames == (20, 40)
        and covered[0].box == policy.background[0].box
    )


def test_correction_after_cut_uses_the_source_timeline() -> None:
    drift = ColorDrift(
        "background left of the moving subject",
        "luma",
        (20, 30),
        24,
        (8.0, 0.0, 0.0),
        (6, 5, 22, 21),
    )
    review = TakeReview("a" * 64, "b" * 64, "24", 60, (), (drift,), None, None)
    request = request_retake(review, 2, source_frames=((12, 36), (48, 84)))
    assert "1.33 to 1.50 s, 2.00 to 2.25 s" in request.additional_prompt
    assert "(6, 5" not in request.additional_prompt
    assert request.review.color_drifts[0].frames == (20, 30)


def test_prompt_keeps_brief_highlight_in_a_darker_background_region() -> None:
    region = "background above the moving subject"
    dark = ColorDrift(region, "luma", (0, 124), 24, (-5.258, 0.0, 0.0))
    bright = ColorDrift(region, "luma", (113, 116), 114, (4.293, 0.0, 0.0))
    review = TakeReview("a" * 64, "b" * 64, "24", 124, (), (dark, bright), None, None)
    prompt = request_retake(review, 2).additional_prompt
    assert f"brightness on the {region}" in prompt
    assert "brighter patch" in prompt and "4.71 to 4.83 s" in prompt


def test_guided_opening_rejects_a_lost_composition_without_treating_relight_as_shape() -> (
    None
):
    first = Image.new("L", (112, 120), 156)
    ImageDraw.Draw(first).rectangle((20, 15, 76, 103), fill=62)
    shifted_light = first.point(lambda value: value + 18)
    assert _inspect_opening([shifted_light] * 10, first, Fraction(24)) is None

    wrong = Image.new("L", first.size, 156)
    ImageDraw.Draw(wrong).rectangle((1, 74, 24, 106), fill=62)
    mismatch = _inspect_opening([wrong] * 10, first, Fraction(24))
    assert mismatch and mismatch.frames == (0, 6)
    review = TakeReview(
        "a" * 64, "b" * 64, "24", 124, (), (), None, None, opening_mismatch=mismatch
    )
    assert review.reject
    assert (
        "exact opening composition during 0.00 to 0.25 s"
        in request_retake(review, 2).additional_prompt
    )
