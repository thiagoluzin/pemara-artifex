from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from sys import platform
from time import monotonic

from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, _input_options

from .contracts import FPS
from .media import probe
from .store import end_frame

SAMPLE_RATE = 48000
TIMEOUT = 300
CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if platform == "win32" else 0


class ExportCanceled(Exception):
    pass


@dataclass(frozen=True)
class MediaInput:
    path: Path
    mime: str
    has_audio: bool
    sha256: str


def _command(
    state: dict,
    assets: dict[str, MediaInput],
    output: Path,
    *,
    seek_near_trim: bool = False,
    encoder: str = "libx264",
    film_part: bool = False,
) -> tuple[list[str], bool]:
    ffmpeg = shutil.which("ffmpeg.exe" if platform == "win32" else "ffmpeg")
    if not ffmpeg:
        raise WorkspaceError(
            503,
            "MEDIA_TOOLS_UNAVAILABLE",
            "FFmpeg precisa estar disponível para exportar.",
        )
    width, height = state["width"], state["height"]
    duration = state["durationFrames"]
    samples_per_frame = SAMPLE_RATE // FPS
    sample_count = duration * samples_per_frame
    track_kinds = {track["id"]: track["kind"] for track in state["tracks"]}
    args = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-xerror",
        "-filter_complex_threads",
        "2",
    ]
    filters, picture, audio = [], [], []
    last = 0
    aspect = f"({width}/{height})"
    # Native video sizes round to model block boundaries (e.g. 1088x608 for 16:9).
    # Cover within 1% of the target aspect. Fit wider aspect changes without cropping.
    fit_width = f"if(lte(abs(dar/{aspect}-1),0.01),lte(dar,{aspect}),gte(dar,{aspect}))"
    format_video = (
        f"scale=w='if({fit_width},{width},-2)':h='if({fit_width},-2,{height})':"
        "reset_sar=1:flags=lanczos,"
        f"crop=w='min(iw,{width})':h='min(ih,{height})',"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
    )

    def gap(frames: int) -> None:
        if frames:
            label = f"gap{len(picture)}"
            filters.append(
                f"color=black:s={width}x{height}:r={FPS},trim=end_frame={frames},setpts=PTS-STARTPTS[{label}]"
            )
            picture.append(f"[{label}]")

    for index, clip in enumerate(state["clips"]):
        media = assets[clip["assetId"]]
        media_type = MEDIA_BY_MIME[media.mime]
        options = (
            _input_options(media_type)
            if media_type.kind != "image"
            else [
                "-protocol_whitelist",
                "file",
                "-f",
                "image2",
                "-pattern_type",
                "none",
                "-loop",
                "1",
                "-framerate",
                str(FPS),
            ]
        )
        first, out = clip["sourceInFrame"], clip["sourceOutFrame"]
        time_filter = f"setpts=PTS-STARTPTS,fps={FPS}"
        if seek_near_trim and first >= 2 * FPS:
            # Keep a small preroll and align the seek to the timeline grid.
            seconds = first // FPS - 1
            args.extend(["-ss", str(seconds)])
            first -= seconds * FPS
            out -= seconds * FPS
            time_filter = f"fps={FPS}:start_time=0"  # PTS already shifted by the seek.
        if seek_near_trim:
            args.extend(["-t", f"{(out + FPS) / FPS:.9f}"])
        args.extend(["-threads", "1", *options, "-i", str(media.path)])
        timeline_start = clip["startFrame"]
        if track_kinds[clip["trackId"]] == "video":
            gap(timeline_start - last)
            last = end_frame(clip)
            label = f"picture{index}"
            filters.append(
                f"[{index}:V:0]{time_filter},trim=start_frame={first}:end_frame={out},"
                f"setpts=PTS-STARTPTS,{format_video}[{label}]"
            )
            picture.append(f"[{label}]")
        if media.has_audio and clip["volume"] > 0:
            label = f"sound{index}"
            filters.append(
                f"[{index}:a:0]aresample={SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"atrim=start_sample={first * samples_per_frame}:end_sample={out * samples_per_frame},"
                f"asetpts=PTS-STARTPTS,volume={clip['volume']},adelay={timeline_start * samples_per_frame}S:all=1[{label}]"
            )
            audio.append(f"[{label}]")
    gap(duration - last)
    filters.append("".join(picture) + f"concat=n={len(picture)}:v=1:a=0[outv]")
    if audio:
        filters.append(
            f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=end_sample={sample_count}[bed]"
        )
        filters.append(
            "[bed]"
            + "".join(audio)
            + f"amix=inputs={len(audio) + 1}:duration=first:normalize=0,"
            "alimiter=limit=0.95:level=false:latency=true[outa]"
        )
    elif film_part:
        filters.append(f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=end_sample={sample_count}[outa]")
    args.extend(["-filter_complex", ";".join(filters), "-map", "[outv]"])
    if film_part:
        args.extend(["-map", "[outa]", "-c:a", "pcm_s16le", "-ar", str(SAMPLE_RATE)])
    elif audio:
        args.extend(
            ["-map", "[outa]", "-c:a", "aac", "-b:a", "192k", "-ar", str(SAMPLE_RATE)]
        )
    args.extend(
        [
            *([] if film_part else ["-frames:v", str(duration)]),
            "-r",
            str(FPS),
            "-c:v",
            encoder,
            *(
                ["-preset", "p6", "-rc", "vbr", "-cq", "18", "-b:v", "0"]
                if encoder == "h264_nvenc"
                else ["-threads", "2", "-preset", "veryfast", "-crf", "18"]
            ),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            "-f",
            "mov" if film_part else "mp4",
            "-n",
            str(output),
        ]
    )
    return args, bool(audio)


def inspect_output(output: Path, state: dict, has_audio: bool, *, film_part: bool = False) -> dict:
    data = probe(output)
    try:
        video = next(
            stream for stream in data["streams"] if stream["codec_type"] == "video"
        )
        audio = next(
            (stream for stream in data["streams"] if stream["codec_type"] == "audio"),
            None,
        )
        duration = float(data["format"]["duration"])
        if (
            (video["width"], video["height"]) != (state["width"], state["height"])
            or video["codec_name"] != "h264"
            or Fraction(video["avg_frame_rate"]) != FPS
            or int(video["nb_frames"]) != state["durationFrames"]
            or abs(duration - state["durationFrames"] / FPS) > 1 / FPS
            or (audio is not None) != has_audio
            or (
                audio
                and (
                    audio["codec_name"] != ("pcm_s16le" if film_part else "aac")
                    or int(audio["sample_rate"]) != SAMPLE_RATE
                    or (film_part and Fraction(audio["time_base"]) * int(audio["duration_ts"]) * FPS != state["durationFrames"])
                )
            )
        ):
            raise ValueError
    except (KeyError, StopIteration, TypeError, ValueError, ZeroDivisionError) as exc:
        raise WorkspaceError(
            422,
            "EXPORT_OUTPUT_INVALID",
            "A exportação divergiu da duração ou do formato da montagem.",
        ) from exc
    with output.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "sha256": digest,
        "bytes": output.stat().st_size,
        "width": video["width"],
        "height": video["height"],
        "fps": FPS,
        "frames": int(video["nb_frames"]),
        "durationSeconds": duration,
        "videoCodec": video["codec_name"],
        "audioCodec": audio["codec_name"] if audio else None,
    }


def render(
    output: Path,
    state: dict,
    assets: dict[str, MediaInput],
    canceled,
    *,
    content_kind: str,
) -> dict:
    encoder = "h264_nvenc" if content_kind in ("live_action", "mixed") else "libx264"
    args, audio = _command(state, assets, output, encoder=encoder)
    run_encoder(args, canceled, TIMEOUT)
    return {**inspect_output(output, state, audio), "videoEncoder": encoder}


def run_encoder(args: list[str], canceled, timeout: float) -> None:
    with subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
    ) as process:
        deadline = monotonic() + timeout
        while True:
            try:
                status = process.wait(timeout=0.4)
                break
            except subprocess.TimeoutExpired:
                if canceled() or monotonic() > deadline:
                    process.terminate()
                    process.wait(timeout=8)
                    if canceled():
                        raise ExportCanceled
                    raise WorkspaceError(
                        504,
                        "EXPORT_TIMEOUT",
                        "A exportação excedeu o tempo de processamento.",
                    )
    if status != 0:
        raise WorkspaceError(
            422,
            "EXPORT_FFMPEG_FAILED",
            "O FFmpeg não conseguiu montar os clipes desta revisão.",
        )
