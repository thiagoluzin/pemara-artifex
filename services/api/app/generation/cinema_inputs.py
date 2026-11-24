"""Resolve approved frame assets and derive the moving area of a fixed shot."""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageStat

from app.persistence.assets import Assets
from app.timeline.media import probe
from app.workspace.errors import WorkspaceError
from app.workspace.media import MP4

from .cinema_profile import FPS, FRAMES, HEIGHT, SIZE, WIDTH, verify_source
from .contracts import BackgroundArea, CinemaRequest

Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class CinemaInputs:
    first: Path
    last: Path
    candidate: Path | None
    hashes: tuple[str, ...]
    guide: Path | None = None


@dataclass(frozen=True)
class ShotPlan:
    region: Box
    motion_box: Box
    background: tuple[tuple[str, Box], ...]
    plate: Path
    mask: Path
    first: Path
    last: Path
    guide: Path | None = None
    background_guard: Path | None = None


@dataclass(frozen=True)
class BackgroundPlan:
    plate: Path
    mask: Path
    guard: Path
    box: Box


def resolve_assets(assets: Assets, request: CinemaRequest) -> CinemaInputs:
    frame_ids = [request.firstFrameAssetId, request.lastFrameAssetId]
    if request.guide:
        frame_ids.append(request.guide.assetId)
    if len(set(frame_ids)) != len(frame_ids):
        raise _invalid()
    candidates = [str(identifier) for identifier in frame_ids]
    if request.candidateAssetId:
        candidates.append(str(request.candidateAssetId))
    paths, hashes = [], []
    for index, identifier in enumerate(candidates):
        meta = assets.get(identifier)
        if meta["projectId"] != str(request.projectId):
            raise WorkspaceError(
                404,
                "ASSET_NOT_FOUND",
                "O ativo precisa pertencer ao projeto do Cinema.",
            )
        if index < len(frame_ids):
            if (
                meta["kind"] != "image"
                or not meta["height"]
                or abs(meta["width"] / meta["height"] - 16 / 9) > 0.03
            ):
                raise _invalid()
        elif (
            meta["mime"] != MP4.mime
            or (meta["width"], meta["height"]) != (WIDTH, HEIGHT)
            or not meta["durationSeconds"]
            or meta["durationSeconds"] > FRAMES / FPS + 0.001
        ):
            raise WorkspaceError(
                422,
                "CINEMA_CANDIDATE_INVALID",
                "Escolha um take curto do perfil Cinema em MP4 H.264 1088 × 608.",
            )
        path, _ = assets.preview(identifier)
        paths.append(path)
        hashes.append(meta["sha256"])
    candidate = paths[-1] if request.candidateAssetId else None
    if request.retakeRequested and candidate:
        if any(
            stream["codec_type"] == "audio" for stream in probe(candidate)["streams"]
        ):
            raise WorkspaceError(
                422,
                "CINEMA_RETAKE_SOURCE_AUDIO",
                "O take tem áudio incorporado. Use uma versão muda e disponha o áudio original na montagem.",
            )
    guide = paths[2] if request.guide else None
    return CinemaInputs(paths[0], paths[1], candidate, tuple(hashes), guide)


def _invalid() -> WorkspaceError:
    return WorkspaceError(
        422,
        "CINEMA_INPUT_INVALID",
        "Selecione dois quadros 16:9 alinhados do mesmo plano de câmera fixa.",
    )


def _opening(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return ImageOps.fit(
            ImageOps.exif_transpose(image).convert("RGB"),
            (WIDTH, HEIGHT),
            Image.Resampling.LANCZOS,
        )


def _activity(
    first: Image.Image, last: Image.Image
) -> tuple[Image.Image, Image.Image, Box]:
    delta = _max_channel_delta(first, last)
    small = delta.resize((WIDTH // 4, HEIGHT // 4), Image.Resampling.BOX)
    changed = small.filter(ImageFilter.MedianFilter(3)).point(
        lambda p: 255 if p >= 17 else 0
    )
    bounds = changed.getbbox()
    if not bounds or changed.histogram()[255] < 16:
        raise _invalid()
    left, top, right, bottom = (coordinate * 4 for coordinate in bounds)
    if max(right - left, bottom - top) > HEIGHT - 64:
        raise _invalid()
    return delta, changed, (left, top, right, bottom)


def _expand(box: Box, margin: int) -> Box:
    x, y, right, bottom = box
    return (
        max(0, x - margin),
        max(0, y - margin),
        min(WIDTH, right + margin),
        min(HEIGHT, bottom + margin),
    )


def _probes(
    first: Image.Image, last: Image.Image, delta: Image.Image, bounds: Box
) -> tuple[tuple[str, Box], ...]:
    left, top, right, bottom = bounds
    strong = delta.filter(ImageFilter.MedianFilter(5)).point(
        lambda p: 255 if p >= 28 else 0
    )
    selected: list[tuple[str, Box]] = []
    positions: set[Box] = set()

    def take_sample(x: int, y: int, label: str) -> bool:
        if not (0 <= x <= WIDTH - 16 and 0 <= y <= HEIGHT - 16):
            return False
        tile = x, y, x + 16, y + 16
        if tile in positions:
            return True
        disagreement = ImageStat.Stat(delta.crop(tile))
        texture = max(
            ImageStat.Stat(anchor.crop(tile).convert("L")).stddev[0]
            for anchor in (first, last)
        )
        if disagreement.mean[0] > 12 or disagreement.stddev[0] > 9 or texture > 18:
            return False
        selected.append((f"background {label}", tile))
        positions.add(tile)
        return True

    for x in range(left, right, max(24, (right - left) // 6)):
        take_sample(x, top - 15, "above the moving subject")
    center = (left + right) / 2
    middle = (right - left) / 6
    for y in range(top, min(HEIGHT - 16, bottom), max(16, (bottom - top) // 12)):
        row = strong.crop(
            (left, max(top, y - 20), right, min(bottom, y + 36))
        ).getbbox()
        if row:
            for x, direction, label in (
                (
                    min(left + row[0] - 17, int(center - middle - 16)),
                    -1,
                    "left of the moving subject",
                ),
                (
                    max(left + row[2] + 1, int(center + middle)),
                    1,
                    "right of the moving subject",
                ),
            ):
                for offset in (0, 8, 16, 24):
                    if take_sample(x + offset * direction, y, label):
                        break
    if not selected:
        raise WorkspaceError(
            422,
            "CINEMA_INPUT_INVALID",
            "Os quadros não têm fundo estável junto à área móvel para a conferência de luz.",
        )
    return tuple(selected)


def _max_channel_delta(a: Image.Image, b: Image.Image) -> Image.Image:
    red, green, blue = ImageChops.difference(a, b).split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def _background_guard(
    first: Image.Image,
    guide: Image.Image,
    delta: Image.Image,
    probes: tuple[tuple[str, Box], ...],
) -> Image.Image:
    """Follow only surfaces connected to verified background swatches."""
    agreement = ImageChops.lighter(delta, _max_channel_delta(first, guide))
    stable = agreement.filter(ImageFilter.MaxFilter(5)).point(
        lambda value: 255 if value <= 20 else 0
    )
    channels = first.convert("YCbCr").split()
    eligible = Image.new("L", first.size)
    seeds = []
    for _, box in probes:
        means = ImageStat.Stat(first.crop(box).convert("YCbCr")).mean
        differences = ImageStat.Stat(agreement.crop(box))
        if differences.mean[0] > 16:
            continue
        samples = [
            channel.point(lambda value: 255 if abs(value - mean) <= radius else 0)
            for channel, mean, radius in zip(channels, means, (25, 9, 9), strict=True)
        ]
        surface = ImageChops.multiply(samples[0], ImageChops.multiply(*samples[1:]))
        eligible = ImageChops.lighter(eligible, surface)
        seeds.append(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2))
    eligible = ImageChops.multiply(stable, eligible)
    for seed in seeds:
        if eligible.getpixel(seed) == 255:
            ImageDraw.floodfill(eligible, seed, 128)
    return eligible.point(lambda value: 255 if value == 128 else 0)


def _verify_inputs(inputs: CinemaInputs) -> None:
    for path, sha256 in zip(
        filter(None, (inputs.first, inputs.last, inputs.guide, inputs.candidate)),
        inputs.hashes,
        strict=True,
    ):
        verify_source(path, sha256)


def prepare_background_repair(
    inputs: CinemaInputs, area: BackgroundArea, folder: Path
) -> BackgroundPlan:
    _verify_inputs(inputs)
    first, last = _opening(inputs.first), _opening(inputs.last)
    delta, _, bounds = _activity(first, last)
    guard = _background_guard(first, first, delta, _probes(first, last, delta, bounds))
    left, top = area.left * WIDTH // 1000, area.top * HEIGHT // 1000
    right = (area.right * WIDTH + 999) // 1000
    bottom = (area.bottom * HEIGHT + 999) // 1000
    box = left, top, right, bottom
    selected = Image.new("L", first.size)
    selected.paste(255, box)
    feather = ImageChops.multiply(
        selected, selected.filter(ImageFilter.GaussianBlur(2))
    )
    local_guard = ImageChops.multiply(guard, feather)
    if not local_guard.getbbox():
        raise WorkspaceError(
            422,
            "BACKGROUND_AREA_UNVERIFIED",
            "A área marcada precisa incluir fundo visível nos dois quadros do plano.",
        )
    plan = BackgroundPlan(
        folder / "plate.png", folder / "mask.png", folder / "local-guard.png", box
    )
    first.save(plan.plate, "PNG")
    Image.new("L", first.size, 255).save(plan.mask, "PNG")
    local_guard.save(plan.guard, "PNG")
    return plan


def prepare_shot(inputs: CinemaInputs, folder: Path) -> ShotPlan:
    _verify_inputs(inputs)
    first, last = _opening(inputs.first), _opening(inputs.last)
    delta, changed, bounds = _activity(first, last)
    probes = _probes(first, last, delta, bounds)
    motion = _expand(bounds, 12)
    left, top, right, bottom = _expand(bounds, 25)
    size = min(HEIGHT, max(right - left, bottom - top))
    x = min(WIDTH - size, max(0, (left + right - size) // 2))
    y = min(HEIGHT - size, max(0, (top + bottom - size) // 2))
    region = x, y, size, size
    box = x, y, x + size, y + size

    support = ImageOps.expand(changed.filter(ImageFilter.MaxFilter(3)), border=1)
    ImageDraw.floodfill(support, (0, 0), 128)
    support = support.crop((1, 1, support.width - 1, support.height - 1)).point(
        lambda pixel: 0 if pixel == 128 else 255
    )
    mask = support.resize(first.size, Image.Resampling.BILINEAR).filter(
        ImageFilter.GaussianBlur(4)
    )
    matte = Image.new("L", first.size, 0)
    matte.paste(mask.crop(box), box[:2])
    aligned_end = Image.composite(last, first, matte)
    paths = tuple(
        folder / name for name in ("plate.png", "mask.png", "first.png", "last.png")
    )
    outputs = (
        first,
        matte,
        first.crop(box).resize((SIZE, SIZE), Image.Resampling.LANCZOS),
        aligned_end.crop(box).resize((SIZE, SIZE), Image.Resampling.LANCZOS),
    )
    for path, image in zip(paths, outputs, strict=True):
        image.save(path, "PNG")
    if inputs.guide is None:
        return ShotPlan(region, motion, probes, *paths)

    guide = _opening(inputs.guide)
    guide_path = folder / "guide.png"
    Image.composite(guide, first, matte).crop(box).resize(
        (SIZE, SIZE), Image.Resampling.LANCZOS
    ).save(guide_path, "PNG")
    guard_path = folder / "background-guard.png"
    guard = _background_guard(first, guide, delta, probes)
    if not guard.getbbox():
        raise WorkspaceError(
            422,
            "CINEMA_INPUT_INVALID",
            "O quadro-guia diverge das referências nas amostras de fundo.",
        )
    guard.save(guard_path, "PNG")
    return ShotPlan(region, motion, probes, *paths, guide_path, guard_path)
