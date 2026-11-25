from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from sys import platform

from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import WorkspaceError

MAX_PIXELS = 40_000_000


@dataclass(frozen=True)
class MediaType:
    mime: str
    kind: str
    extension: str
    format: str


PNG = MediaType("image/png", "image", "png", "PNG")
JPEG = MediaType("image/jpeg", "image", "jpg", "JPEG")
WEBP = MediaType("image/webp", "image", "webp", "WEBP")
MP4 = MediaType("video/mp4", "video", "mp4", "mov")
WAV = MediaType("audio/wav", "audio", "wav", "wav")
MP3 = MediaType("audio/mpeg", "audio", "mp3", "mp3")
MEDIA_BY_EXTENSION = {
    media.extension: media for media in (PNG, JPEG, WEBP, MP4, WAV, MP3)
} | {"jpeg": JPEG}
MEDIA_BY_MIME = {media.mime: media for media in MEDIA_BY_EXTENSION.values()}


def upload_type(filename: str, declared_mime: str) -> tuple[str, MediaType]:
    filename = unicodedata.normalize("NFC", filename)
    if (
        not filename
        or len(filename) > 160
        or filename.strip() != filename
        or filename.startswith(".")
        or re.search(r'[<>:"/\\|?*]', filename)
        or any(unicodedata.category(char).startswith("C") for char in filename)
    ):
        raise WorkspaceError(
            422, "FILENAME_INVALID", "Informe apenas o nome do arquivo, com a extensão."
        )
    extension = filename.rpartition(".")[2].lower() if "." in filename else ""
    media = MEDIA_BY_EXTENSION.get(extension)
    if media is None:
        raise WorkspaceError(
            415,
            "FORMAT_UNSUPPORTED",
            "Selecione um arquivo PNG, JPEG, WebP, MP4, WAV ou MP3.",
        )
    declared_mime = declared_mime.partition(";")[0].lower().strip()
    if declared_mime in ("audio/x-wav", "audio/wave", "audio/vnd.wave"):
        declared_mime = WAV.mime
    if declared_mime not in ("", "application/octet-stream", media.mime):
        raise _invalid_media()
    return filename, media


def _invalid_media() -> WorkspaceError:
    return WorkspaceError(
        415,
        "MEDIA_INVALID",
        "O conteúdo do arquivo é inválido ou não corresponde ao formato indicado.",
    )


def inspect_media(media: MediaType, source: Path, thumbnail: Path) -> dict:
    verify_media_signature(media, source)
    if media.kind == "image":
        return _inspect_image(media, source, thumbnail)
    return _inspect_av(media, source, thumbnail)


def verify_media_signature(media: MediaType, source: Path) -> None:
    with source.open("rb") as file:
        header = file.read(16)
    matches = {
        PNG: header.startswith(b"\x89PNG\r\n\x1a\n"),
        JPEG: header.startswith(b"\xff\xd8\xff"),
        WEBP: header.startswith(b"RIFF") and header[8:12] == b"WEBP",
        WAV: header.startswith(b"RIFF") and header[8:12] == b"WAVE",
        MP4: header[4:8] == b"ftyp",
        MP3: header.startswith(b"ID3")
        or (len(header) >= 2 and header[0] == 255 and header[1] & 0xE0 == 0xE0),
    }
    if not matches[media]:
        raise _invalid_media()


def _require_dimensions(width: int, height: int) -> None:
    if width < 1 or height < 1 or width * height > MAX_PIXELS:
        raise WorkspaceError(
            415,
            "MEDIA_DIMENSIONS_UNSUPPORTED",
            "A mídia excede o limite de 40 megapixels por imagem.",
        )


def _inspect_image(media: MediaType, source: Path, thumbnail: Path) -> dict:
    try:
        with Image.open(source, formats=[media.format]) as image:
            _require_dimensions(image.width, image.height)
            if getattr(image, "is_animated", False):
                raise WorkspaceError(
                    415,
                    "FORMAT_UNSUPPORTED",
                    "Importe uma imagem estática nesse formato.",
                )
            image.verify()
        with Image.open(source, formats=[media.format]) as image:
            ImageOps.exif_transpose(image, in_place=True)
            metadata = {"width": image.width, "height": image.height}
            image.thumbnail((384, 216), Image.Resampling.LANCZOS)
            image.convert(
                "RGBA"
                if "A" in image.getbands() or "transparency" in image.info
                else "RGB"
            ).save(thumbnail, "WEBP", quality=80)
            return metadata
    except Image.DecompressionBombError as exc:
        raise WorkspaceError(
            415,
            "MEDIA_DIMENSIONS_UNSUPPORTED",
            "A mídia excede o limite de 40 megapixels por imagem.",
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise _invalid_media() from exc


def _input_options(media: MediaType) -> list[str]:
    options = [
        "-protocol_whitelist",
        "file",
        "-max_alloc",
        "67108864",
        "-f",
        media.format,
    ]
    if media == MP4:
        options.extend(("-enable_drefs", "0", "-use_absolute_path", "0"))
    return options


def _inspect_av(media: MediaType, source: Path, thumbnail: Path) -> dict:
    selection = "V:0" if media.kind == "video" else "a:0"
    raw = _run(
        "ffprobe",
        [
            "-v",
            "error",
            "-probesize",
            "5242880",
            "-analyzeduration",
            "5000000",
            *_input_options(media),
            "-select_streams",
            selection,
            "-show_entries",
            "stream=codec_type,codec_name,width,height,duration:format=duration",
            "-of",
            "json",
            str(source),
        ],
        capture=True,
    )
    try:
        data = json.loads(raw)
        stream = data["streams"][0]
        duration = float(stream.get("duration") or data["format"]["duration"])
        if (
            not math.isfinite(duration)
            or duration <= 0
            or stream["codec_type"] != media.kind
        ):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise _invalid_media() from exc
    metadata = {"durationSeconds": duration}
    if media == MP4:
        if stream.get("codec_name") != "h264":
            raise WorkspaceError(
                415,
                "VIDEO_CODEC_UNSUPPORTED",
                "Use um arquivo MP4 com vídeo H.264 para prévia no ARTIFEX.",
            )
        width, height = stream.get("width", 0), stream.get("height", 0)
        _require_dimensions(width, height)
        metadata.update(width=width, height=height)
        _run(
            "ffmpeg",
            [
                "-v",
                "error",
                "-nostdin",
                "-filter_threads",
                "1",
                "-threads",
                "1",
                *_input_options(media),
                "-i",
                str(source),
                "-map",
                "0:V:0",
                "-an",
                "-frames:v",
                "1",
                "-vf",
                "scale=384:216:force_original_aspect_ratio=decrease",
                "-c:v",
                "libwebp",
                "-f",
                "webp",
                str(thumbnail),
            ],
        )
        if not thumbnail.is_file() or thumbnail.stat().st_size == 0:
            raise _invalid_media()
    else:
        _run(
            "ffmpeg",
            [
                "-v",
                "error",
                "-xerror",
                "-nostdin",
                "-threads",
                "1",
                *_input_options(media),
                "-i",
                str(source),
                "-map",
                "0:a:0",
                "-frames:a",
                "1",
                "-f",
                "null",
                "-",
            ],
        )
    return metadata


def _run(name: str, arguments: list[str], *, capture: bool = False) -> bytes:
    executable = shutil.which(f"{name}.exe" if platform == "win32" else name)
    if not executable:
        raise WorkspaceError(
            503,
            "MEDIA_TOOLS_UNAVAILABLE",
            "FFmpeg e ffprobe precisam estar disponíveis para importar áudio ou vídeo.",
        )
    try:
        completed = subprocess.run(
            [executable, *arguments],
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            check=True,
            timeout=12,
            creationflags=subprocess.CREATE_NO_WINDOW if platform == "win32" else 0,
        )
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        raise _invalid_media() from exc
    return completed.stdout if capture else b""
