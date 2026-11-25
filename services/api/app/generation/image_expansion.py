"""Generate new borders with ComfyUI and restore the original raster at its offset."""

import io
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from app.workspace.errors import WorkspaceError
from app.workspace.media import MAX_PIXELS

from .image_masks import check_source_format, fit_box, load_original, source_row


def geometry(source_size, margins):
    width, height = source_size
    size = (
        width + margins["left"] + margins["right"],
        height + margins["top"] + margins["bottom"],
    )
    if size[0] * size[1] > MAX_PIXELS:
        raise WorkspaceError(
            422, "EXPANSION_TOO_LARGE", "A tela expandida ultrapassa 40 megapixels."
        )
    return size


def source_for(assets, project_id, source_id, margins):
    source = source_row(assets, str(source_id))
    if source["project_id"] != str(project_id):
        raise WorkspaceError(
            422, "VISUAL_REFERENCE_INVALID", "Escolha uma imagem deste projeto."
        )
    metadata = json.loads(source["metadata_json"])
    geometry((metadata["width"], metadata["height"]), margins)
    check_source_format(assets.source(source))
    return source


def inputs(assets, job, request):
    margins = request["expansion"]
    source = source_for(
        assets, job["project_id"], request["referenceAssetIds"][0], margins
    )
    original = load_original(assets, source)
    return original, geometry(original.size, margins), (margins["left"], margins["top"])


def reflected_canvas(original, margins):
    rgb = original.convert("RGB")
    if original.mode == "RGBA":
        backdrop = Image.new("RGB", original.size, (127, 127, 127))
        backdrop.paste(rgb, mask=original.getchannel("A"))
        rgb = backdrop
    reflected = cv2.copyMakeBorder(
        np.asarray(rgb),
        margins["top"],
        margins["bottom"],
        margins["left"],
        margins["right"],
        cv2.BORDER_REFLECT,
    )
    return Image.fromarray(reflected)


def guide(assets, job, request, profile):
    original, size, offset = inputs(assets, job, request)
    target = profile["nativeWidth"], profile["nativeHeight"]
    box = fit_box(size, target)
    width, height = box[2] - box[0], box[3] - box[1]
    # Alpha of this PNG is the inverse of ComfyUI LoadImage's noise mask.
    silhouette = Image.new("L", size, 0)
    silhouette.paste(
        255, (*offset, offset[0] + original.width, offset[1] + original.height)
    )
    matte = Image.new("L", target, 255)
    matte.paste(silhouette.resize((width, height), Image.Resampling.BILINEAR), box[:2])
    rgb = reflected_canvas(original, request["expansion"])
    frame = Image.new("RGB", target, (127, 127, 127))
    frame.paste(rgb.resize((width, height), Image.Resampling.LANCZOS), box[:2])
    frame.putalpha(matte.filter(ImageFilter.GaussianBlur(6)))
    return frame


def compose(assets, job, request, content, profile):
    original, size, offset = inputs(assets, job, request)
    native = profile["nativeWidth"], profile["nativeHeight"]
    box = fit_box(size, native)
    with Image.open(io.BytesIO(content), formats=["PNG"]) as generated:
        scale = (generated.width / native[0], generated.height / native[1]) * 2
        region = tuple(v * s for v, s in zip(box, scale))
        result = generated.convert(original.mode).resize(
            size, Image.Resampling.LANCZOS, box=region
        )
    # Blend the outermost source texture into the synthesis over eight output pixels.
    # For RGBA, the synthesized margins are opaque and the original alpha is copied below.
    blend = Image.new("L", size, 255)
    draw = ImageDraw.Draw(blend)
    x, y = offset
    for distance in range(7, 0, -1):
        draw.rectangle(
            (
                x - distance,
                y - distance,
                x + original.width - 1 + distance,
                y + original.height - 1 + distance,
            ),
            fill=round(255 * distance / 8),
        )
    result = Image.composite(
        result.convert("RGB"), reflected_canvas(original, request["expansion"]), blend
    )
    if original.mode == "RGBA":
        result = result.convert("RGBA")
    result.paste(original, offset)
    output = io.BytesIO()
    result.save(output, "PNG", icc_profile=original.info.get("icc_profile"))
    return output.getvalue(), {
        "sourceAssetId": request["referenceAssetIds"][0],
        "margins": request["expansion"],
        "sourceWidth": original.width,
        "sourceHeight": original.height,
        "addedPixels": size[0] * size[1] - original.width * original.height,
    }
