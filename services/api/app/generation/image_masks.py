"""Immutable image masks and pixel-preserving Imago edits."""

import hashlib
import io
import json

from PIL import Image, ImageChops, ImageOps, PngImagePlugin

from app.persistence.assets import asset_view, require_asset
from app.timeline.media import verified_source
from app.workspace.errors import WorkspaceError
from app.workspace.media import PNG


def source_row(assets, source_id):
    assets.preview(source_id)
    with assets.database.transaction() as conn:
        row = require_asset(conn, source_id)
    if (
        row["kind"] != "image"
        or json.loads(row["origin_json"]).get("type") == "imago_mask"
    ):
        raise WorkspaceError(
            422, "MASK_SOURCE_INVALID", "Escolha uma imagem original da biblioteca."
        )
    return row


def masks_for(assets, source_id):
    source = source_row(assets, source_id)
    with assets.database.transaction() as conn:
        rows = conn.execute(
            """SELECT * FROM assets WHERE project_id=? AND json_extract(origin_json,'$.type')='imago_mask'
               AND json_extract(origin_json,'$.sourceAssetId')=? ORDER BY created_at DESC, id DESC""",
            (source["project_id"], source_id),
        ).fetchall()
    return [asset_view(row) for row in rows]


def save_mask(assets, source_id, request_id, content):
    source = source_row(assets, source_id)
    check_source_format(assets.source(source))
    size = json.loads(source["metadata_json"])
    try:
        with Image.open(io.BytesIO(content), formats=["PNG"]) as picture:
            if (
                picture.size != (size["width"], size["height"])
                or picture.is_animated
                or "A" not in picture.getbands()
            ):
                raise ValueError
            alpha = picture.getchannel("A")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise WorkspaceError(
            422,
            "MASK_INVALID",
            "Use uma seleção PNG com transparência e as dimensões do original.",
        ) from exc
    if alpha.getbbox() is None:
        raise WorkspaceError(422, "MASK_EMPTY", "Pinte a área que deseja alterar.")
    mask = Image.new("LA", alpha.size, (255, 0))
    mask.putalpha(alpha)
    info = PngImagePlugin.PngInfo()
    info.add_text("artifex_source", source_id)
    origin = {
        "type": "imago_mask",
        "sourceAssetId": source_id,
        "sourceSha256": source["sha256"],
    }
    stage = assets.stage(
        source["project_id"], f"Máscara-{source_id[:8]}.png", PNG, None
    )
    try:
        mask.save(stage.source, format="PNG", pnginfo=info)
        with stage.source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return assets.register(
            source["project_id"],
            request_id,
            stage,
            digest,
            stage.source.stat().st_size,
            derivation=origin,
        )
    finally:
        stage.cleanup()


def check_source_format(path):
    with path.open("rb") as stream:
        header = stream.read(25)
    with Image.open(path) as image:
        supported = image.mode in ("RGB", "RGBA", "P", "L", "LA", "1")
    if not supported or (header.startswith(b"\x89PNG") and header[24] > 8):
        raise WorkspaceError(
            422,
            "MASK_COLOR_DEPTH",
            "A edição por máscara aceita imagens RGB ou em cinza de até oito bits por canal.",
        )


def resolve(assets, project_id, source_id, mask_id):
    source = source_row(assets, str(source_id))
    with assets.database.transaction() as conn:
        mask = require_asset(conn, str(mask_id))
    origin = json.loads(mask["origin_json"])
    if (
        source["project_id"] != str(project_id)
        or mask["project_id"] != str(project_id)
        or origin.get("type") != "imago_mask"
        or origin.get("sourceAssetId") != source["id"]
        or origin.get("sourceSha256") != source["sha256"]
    ):
        raise WorkspaceError(
            422,
            "MASK_SOURCE_MISMATCH",
            "A máscara precisa pertencer à imagem e ao projeto selecionados.",
        )
    return source, mask


def load_inputs(assets, job, request):
    source, mask = resolve(
        assets,
        job["project_id"],
        request["referenceAssetIds"][0],
        request["maskAssetId"],
    )
    original = load_original(assets, source)
    with Image.open(verified_source(assets, mask)) as saved:
        matte = saved.getchannel("A")
    bounds = matte.getbbox()
    if original.size != matte.size or not bounds:
        raise ValueError("Máscara e original incompatíveis.")
    left, top, right, bottom = bounds
    padding = max(24, max(right - left, bottom - top) // 4)
    crop = (
        max(0, left - padding),
        max(0, top - padding),
        min(original.width, right + padding),
        min(original.height, bottom + padding),
    )
    return original, matte, crop


def load_original(assets, source):
    path = verified_source(assets, source)
    check_source_format(path)
    with Image.open(path) as image:
        original = ImageOps.exif_transpose(image)
        return original.convert(
            "RGBA"
            if "A" in original.getbands() or "transparency" in original.info
            else "RGB"
        )


def fit_box(size, target):
    w, h = size
    tw, th = target
    factor = min(tw / w, th / h)
    nw, nh = max(1, round(w * factor)), max(1, round(h * factor))
    x, y = (tw - nw) // 2, (th - nh) // 2
    return x, y, x + nw, y + nh


def guide(assets, job, request, profile):
    original, _, crop = load_inputs(assets, job, request)
    patch = original.crop(crop).convert("RGB")
    target = (profile["nativeWidth"], profile["nativeHeight"])
    area = fit_box(patch.size, target)
    image = Image.new("RGB", target, (112, 112, 112))
    image.paste(
        patch.resize((area[2] - area[0], area[3] - area[1]), Image.Resampling.LANCZOS),
        area,
    )
    return image


def compose(assets, job, request, content, profile):
    original, matte, crop = load_inputs(assets, job, request)
    patch_size = (crop[2] - crop[0], crop[3] - crop[1])
    native = (profile["nativeWidth"], profile["nativeHeight"])
    box = fit_box(patch_size, native)
    with Image.open(io.BytesIO(content), formats=["PNG"]) as generated:
        scale_x, scale_y = generated.width / native[0], generated.height / native[1]
        area = tuple(v * s for v, s in zip(box, (scale_x, scale_y, scale_x, scale_y)))
        patch = generated.convert("RGB").resize(
            patch_size, Image.Resampling.LANCZOS, box=area
        )
    rgb = original.convert("RGB")
    result = rgb.copy()
    result.paste(patch, crop, matte.crop(crop))
    red, green, blue = ImageChops.difference(rgb, result).split()
    changed = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    outside = matte.point(lambda value: 255 if value == 0 else 0)
    if ImageChops.multiply(changed, outside).getbbox():
        raise ValueError("A composição alterou pixels protegidos.")
    count = sum(changed.histogram()[1:])
    if not count:
        raise WorkspaceError(
            422, "MASK_NO_CHANGE", "O motor não produziu mudança visível na seleção."
        )
    if original.mode == "RGBA":
        result.putalpha(original.getchannel("A"))
    output = io.BytesIO()
    result.save(output, "PNG", icc_profile=original.info.get("icc_profile"))
    return output.getvalue(), {
        "sourceAssetId": request["referenceAssetIds"][0],
        "maskAssetId": request["maskAssetId"],
        "changedPixels": count,
        "outsideChangedPixels": 0,
        "width": result.width,
        "height": result.height,
    }
