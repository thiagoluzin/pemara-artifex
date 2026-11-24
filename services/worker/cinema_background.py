"""Protect a verified fixed-camera background wherever it remains visible."""

from pathlib import Path
from subprocess import PIPE, run
from tempfile import TemporaryFile

from PIL import Image, ImageChops, ImageFilter


def visible_background(current: Image.Image, plate: Image.Image) -> Image.Image:
    luma, blue, red = ImageChops.difference(current.convert("YCbCr"), plate).split()
    near_luma = luma.point(lambda value: 255 if value <= 32 else 0)
    near_chroma = ImageChops.lighter(blue, red).point(
        lambda value: 255 if value <= 10 else 0
    )
    return ImageChops.multiply(near_luma, near_chroma).filter(ImageFilter.MinFilter(3))


def write_background_mattes(
    take: Path,
    plate: Path,
    mask: Path,
    guard: Path,
    output: Path,
    *,
    region: tuple[int, int, int, int],
    frames: int,
    ffmpeg: str,
    timeout: float,
) -> dict[str, int]:
    x, y, width, height = region
    box = x, y, x + width, y + height
    with Image.open(plate) as image:
        plate_size = image.size
        surface = image.crop(box).convert("YCbCr")
    with Image.open(mask) as image:
        activity = image.crop(box)
    local_repair = activity.getextrema() == (255, 255)
    with Image.open(guard) as image:
        if image.format != "PNG" or image.mode != "L" or image.size != plate_size:
            raise ValueError("A proteção do cenário precisa ter a geometria do quadro.")
        trusted = image.crop(box)
    # Pixels outside the crop remain locked by the original composition contract.
    matte = Image.new("L", plate_size)
    stride = width * height * 3
    protected = []
    changed_luma_pixels = 0
    with TemporaryFile(dir=output.parent) as decoded:
        result = run(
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
                str(take),
                "-map",
                "0:v:0",
                "-an",
                "-vf",
                f"scale={width}:{height}:flags=lanczos",
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-threads:v",
                "1",
                "pipe:1",
            ],
            stdout=decoded,
            stderr=PIPE,
            timeout=timeout,
            check=False,
        )
        if result.returncode or decoded.tell() != stride * frames:
            raise ValueError("O vídeo diverge da cadência da máscara quadro a quadro.")
        decoded.seek(0)
        with output.open("xb") as target:
            for _ in range(frames):
                current = Image.frombytes("RGB", (width, height), decoded.read(stride))
                anchored = ImageChops.multiply(
                    visible_background(current, surface), trusted
                )
                if local_repair:
                    luma = ImageChops.difference(
                        current.convert("YCbCr"), surface
                    ).getchannel("Y")
                    differences = luma.point(lambda value: 255 if value >= 3 else 0)
                    changed_luma_pixels += sum(
                        ImageChops.multiply(differences, anchored).histogram()[128:]
                    )
                alpha = ImageChops.multiply(activity, ImageChops.invert(anchored))
                matte.paste(alpha, (x, y))
                target.write(matte.tobytes())
                protected.append(matte.histogram()[0])
    return {
        "minProtectedPixels": min(protected),
        "maxProtectedPixels": max(protected),
        **({"changedLumaPixelFrames": changed_luma_pixels} if local_repair else {}),
    }
