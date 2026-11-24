"""Compose an H3 take with a fixed plate wherever the motion mask is zero."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from dataclasses import dataclass, replace
from fractions import Fraction
from math import lcm
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

if __package__:
    from .cinema_background import write_background_mattes
else:
    from cinema_background import write_background_mattes

MASK_FILTER = (
    "[1:v:0]format=gbrp[plate];"
    "[2:v:0]format=gbrp[mask];"
    "[plate][actor][mask]maskedmerge=planes=7[composed]"
)


@dataclass(frozen=True)
class VideoClock:
    width: int
    height: int
    fps: Fraction
    frames: int


def _run(command: list[str], *, timeout: float) -> str:
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if completed.returncode:
        detail = completed.stderr.strip()[-2000:]
        raise ValueError(
            f"{Path(command[0]).name} falhou ({completed.returncode}): {detail}"
        )
    return completed.stdout


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _probe(path: Path, ffprobe: str, timeout: float) -> tuple[VideoClock, list[dict]]:
    prefix = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe", "-f", "mov"]
    metadata = json.loads(
        _run(
            [
                *prefix,
                "-show_entries",
                "stream=codec_type,codec_name,width,height,avg_frame_rate,time_base,start_time,duration,duration_ts",
                "-of",
                "json",
                str(path),
            ],
            timeout=timeout,
        )
    )
    streams = metadata.get("streams", [])
    videos = [stream for stream in streams if stream.get("codec_type") == "video"]
    if len(videos) != 1:
        raise ValueError("O take precisa ter uma única faixa de vídeo.")
    video = videos[0]
    fps = Fraction(video["avg_frame_rate"])
    if fps <= 0:
        raise ValueError("A cadência do take é inválida.")
    frame_data = json.loads(
        _run(
            [
                *prefix,
                "-select_streams",
                "v:0",
                "-show_entries",
                "frame=best_effort_timestamp",
                "-of",
                "json",
                str(path),
            ],
            timeout=timeout,
        )
    ).get("frames", [])
    time_base = Fraction(video["time_base"])
    if not frame_data or any(
        int(frame["best_effort_timestamp"]) * time_base != Fraction(index) / fps
        for index, frame in enumerate(frame_data)
    ):
        raise ValueError(
            "A composição exige um take CFR com timecode iniciado em zero."
        )
    if int(video["duration_ts"]) * time_base != Fraction(len(frame_data)) / fps:
        raise ValueError(
            "A duração da faixa de vídeo precisa conter todos os quadros completos."
        )
    clock = VideoClock(video["width"], video["height"], fps, len(frame_data))
    return clock, [stream for stream in streams if stream.get("codec_type") == "audio"]


def _prepare_composition(
    plate: Path,
    mask: Path,
    source: VideoClock,
    region: tuple[int, int, int, int] | None,
    *,
    guard_only: bool = False,
) -> tuple[VideoClock, int, str]:
    with Image.open(plate) as plate_image:
        if (
            plate_image.format != "PNG"
            or plate_image.mode != "RGB"
            or getattr(plate_image, "is_animated", False)
        ):
            raise ValueError("O cenário precisa ser um PNG RGB estático.")
        plate_image.load()
        width, height = plate_image.size
    if width % 2 or height % 2:
        raise ValueError(
            "A largura e a altura do cenário precisam ser pares para o MP4 de entrega."
        )
    if region is None and (width, height) != (source.width, source.height):
        raise ValueError(
            "A geometria do take e do cenário precisa coincidir em um take sem recorte."
        )

    with Image.open(mask) as matte:
        if (
            matte.format != "PNG"
            or matte.mode != "L"
            or matte.size != (width, height)
            or getattr(matte, "is_animated", False)
        ):
            raise ValueError(
                "A máscara precisa ser um PNG cinza estático de 8 bits na geometria do cenário."
            )
        counts = matte.histogram()
        bounds = matte.getbbox()
        if (not counts[0] and not guard_only) or not counts[255] or bounds is None:
            raise ValueError(
                "A máscara precisa conter áreas fixas em preto e áreas móveis em branco."
            )

    actor_filter = "[0:v:0]format=gbrp"
    if region is not None:
        x, y, region_width, region_height = region
        if (
            x < 0
            or y < 0
            or region_width <= 0
            or region_height <= 0
            or x + region_width > width
            or y + region_height > height
            or region_width * source.height != region_height * source.width
        ):
            raise ValueError(
                "O recorte precisa caber no cenário e manter a proporção do take."
            )
        left, top, right, bottom = bounds
        if (
            left < x
            or top < y
            or right > x + region_width
            or bottom > y + region_height
        ):
            raise ValueError("O recorte precisa cobrir toda a área móvel da máscara.")
        actor_filter += f",scale={region_width}:{region_height}:flags=lanczos,pad={width}:{height}:{x}:{y}"

    return (
        VideoClock(width, height, source.fps, source.frames),
        counts[0],
        actor_filter + "[actor];" + MASK_FILTER,
    )


def _audio_hashes(ffmpeg: str, path: Path, timeout: float) -> str:
    return _run(
        [
            ffmpeg,
            "-hide_banner",
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-f",
            "mov",
            "-i",
            str(path),
            "-map",
            "0:a",
            "-c",
            "copy",
            "-f",
            "streamhash",
            "-hash",
            "sha256",
            "-",
        ],
        timeout=timeout,
    )


def compose_locked_take(
    take: Path,
    plate: Path,
    mask: Path,
    destination: Path,
    *,
    content_kind: str,
    camera: str,
    region: tuple[int, int, int, int] | None = None,
    keep_frames: tuple[tuple[int, int], ...] | None = None,
    background_guard: Path | None = None,
    ffmpeg: str = "ffmpeg",
    ffprobe: str = "ffprobe",
    encoder: str = "h264_nvenc",
    timeout: float = 180,
) -> dict:
    """Compose one accepted, fixed-camera setup. All paths come from trusted local assets."""
    if content_kind not in {"live_action", "mixed", "animation"}:
        raise ValueError("Defina o tipo da produção antes da composição.")
    if camera != "fixed":
        raise ValueError("Use a composição apenas em um plano de câmera fixa.")
    if encoder not in {"h264_nvenc", "libx264"}:
        raise ValueError("Codificador H.264 não suportado.")
    take, plate, mask = (path.resolve(strict=True) for path in (take, plate, mask))
    destination = destination.absolute()
    if (
        destination.suffix.lower() != ".mp4"
        or destination.exists()
        or destination.is_symlink()
    ):
        raise ValueError("Escolha um arquivo MP4 de destino novo.")
    if take.suffix.lower() != ".mp4" or not all(
        path.is_file() for path in (take, plate, mask)
    ):
        raise ValueError(
            "O take MP4, o cenário e a máscara precisam existir como arquivos locais."
        )

    if background_guard is not None:
        background_guard = background_guard.resolve(strict=True)
    inputs = (take, plate, mask) + ((background_guard,) if background_guard else ())
    original_hashes = tuple(file_sha256(path) for path in inputs)
    source, audio = _probe(take, ffprobe, timeout)
    clock, protected, filtergraph = _prepare_composition(
        plate,
        mask,
        source,
        region,
        guard_only=background_guard is not None and region is None,
    )
    rate = str(clock.fps)
    output_label = "[composed]"
    if keep_frames is not None:
        if audio:
            raise ValueError("O recorte automático requer um take sem faixa de áudio.")
        previous_end = 0
        for start, end in keep_frames:
            if not previous_end <= start < end <= clock.frames:
                raise ValueError(
                    "Os intervalos de corte precisam respeitar a ordem dos quadros."
                )
            previous_end = end
        if not keep_frames:
            raise ValueError("O corte precisa manter quadros do take.")
        selection = "+".join(
            f"between(n,{start},{end - 1})" for start, end in keep_frames
        )
        filtergraph += f";[composed]select='{selection}',setpts=N/({rate}*TB)[trimmed]"
        clock = replace(clock, frames=sum(end - start for start, end in keep_frames))
        output_label = "[trimmed]"
    video_timescale = str(clock.fps.numerator * 512)
    movie_timescale = str(
        lcm(
            1000,
            clock.fps.numerator,
            *(Fraction(s["time_base"]).denominator for s in audio),
        )
    )
    common = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
    ]
    encoding = (
        [
            "-c:v",
            "h264_nvenc",
            "-preset",
            "p7",
            "-tune",
            "hq",
            "-rc",
            "constqp",
            "-qp",
            "14",
        ]
        if encoder == "h264_nvenc"
        else ["-c:v", "libx264", "-preset", "medium", "-crf", "12"]
    )
    with TemporaryDirectory(prefix="artifex-plate-", dir=destination.parent) as work:
        draft = Path(work) / "video.mp4"
        background = None
        if background_guard:
            mask_video = Path(work) / "mask.gray"
            background = write_background_mattes(
                take,
                plate,
                mask,
                background_guard,
                mask_video,
                region=region or (0, 0, clock.width, clock.height),
                frames=source.frames,
                ffmpeg=ffmpeg,
                timeout=timeout,
            )
            mask_input = [
                "-framerate",
                rate,
                "-f",
                "rawvideo",
                "-pixel_format",
                "gray",
                "-video_size",
                f"{clock.width}x{clock.height}",
                "-i",
                str(mask_video),
            ]
        else:
            mask_input = [
                "-framerate",
                rate,
                "-f",
                "image2",
                "-pattern_type",
                "none",
                "-i",
                str(mask),
            ]
        _run(
            [
                *common,
                "-f",
                "mov",
                "-i",
                str(take),
                "-framerate",
                rate,
                "-f",
                "image2",
                "-pattern_type",
                "none",
                "-i",
                str(plate),
                *mask_input,
                "-filter_complex_threads",
                "2",
                "-filter_complex",
                filtergraph,
                "-map",
                output_label,
                "-an",
                "-frames:v",
                str(clock.frames),
                "-r",
                rate,
                "-fps_mode",
                "cfr",
                *encoding,
                "-pix_fmt",
                "yuv420p",
                "-video_track_timescale",
                video_timescale,
                "-movie_timescale",
                movie_timescale,
                "-movflags",
                "+faststart",
                str(draft),
            ],
            timeout=timeout,
        )

        staged = draft
        if audio:
            staged = Path(work) / "muxed.mp4"
            _run(
                [
                    *common,
                    "-f",
                    "mov",
                    "-i",
                    str(draft),
                    "-f",
                    "mov",
                    "-i",
                    str(take),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a",
                    "-c",
                    "copy",
                    "-video_track_timescale",
                    video_timescale,
                    "-movie_timescale",
                    movie_timescale,
                    "-movflags",
                    "+faststart",
                    str(staged),
                ],
                timeout=timeout,
            )
            if _audio_hashes(ffmpeg, take, timeout) != _audio_hashes(
                ffmpeg, staged, timeout
            ):
                raise ValueError("A faixa de áudio divergiu da origem.")

        actual, actual_audio = _probe(staged, ffprobe, timeout)
        audio_fields = ("codec_name", "time_base", "start_time", "duration_ts")
        if actual != clock or [
            tuple(s[key] for key in audio_fields) for s in actual_audio
        ] != [tuple(s[key] for key in audio_fields) for s in audio]:
            raise ValueError(
                "A exportação alterou geometria, cadência, duração ou áudio."
            )
        if tuple(file_sha256(path) for path in inputs) != original_hashes:
            raise ValueError(
                "O take, o cenário ou a máscara foi alterado durante a operação."
            )
        output_sha = file_sha256(staged)
        os.link(staged, destination)
    return {
        "source_sha256": original_hashes[0],
        "plate_sha256": original_hashes[1],
        "mask_sha256": original_hashes[2],
        "output_sha256": output_sha,
        "width": clock.width,
        "height": clock.height,
        "fps": rate,
        "frames": clock.frames,
        "video_duration_seconds": str(Fraction(clock.frames) / clock.fps),
        "content_kind": content_kind,
        "camera": camera,
        "region": region,
        "retained_source_frames": keep_frames,
        "protected_pixels_per_frame": protected,
        "total_pixels_per_frame": clock.width * clock.height,
        "audio_tracks": len(audio),
        "encoder": encoder,
        **(
            {"background_protection": {**background, "guardSha256": original_hashes[3]}}
            if background
            else {}
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--take", required=True, type=Path)
    parser.add_argument("--plate", required=True, type=Path)
    parser.add_argument("--mask", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--content-kind", required=True, choices=("live_action", "mixed", "animation")
    )
    parser.add_argument("--camera", required=True, choices=("fixed",))
    parser.add_argument(
        "--region", type=int, nargs=4, metavar=("X", "Y", "WIDTH", "HEIGHT")
    )
    args = parser.parse_args()
    region = None
    if args.region:
        x, y, width, height = args.region
        region = (x, y, width, height)
    result = compose_locked_take(
        args.take,
        args.plate,
        args.mask,
        args.out,
        content_kind=args.content_kind,
        camera=args.camera,
        region=region,
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
