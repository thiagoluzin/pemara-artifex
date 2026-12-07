"""Project-scoped media for native Imago and Cinema conditioning."""
import hashlib
import os
from io import BytesIO
from fractions import Fraction

from PIL import Image, ImageOps

from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles
from app.timeline.media import probe


def motion_guide(assets, project_id, identifier, orientation):
    asset = assets.get(str(identifier))
    if asset["projectId"] != str(project_id) or asset["kind"] != "video" or asset["mime"] != "video/mp4":
        raise WorkspaceError(422, "MOTION_GUIDE_INVALID", "Escolha um vídeo MP4 deste projeto.")
    path, mime = assets.preview(str(identifier))
    stream = next((s for s in probe(path, mime)["streams"] if s.get("codec_type") == "video"), {})
    size = (576, 1024) if orientation == "portrait" else (1024, 576)
    if (stream.get("width"), stream.get("height")) != size or stream.get("nb_frames") != "362" or Fraction(stream.get("avg_frame_rate", "0")) != 24:
        raise WorkspaceError(422, "MOTION_GUIDE_GEOMETRY", "Use um guia com a geometria do take, 362 quadros nativos a 24 fps.")
    return path, asset["sha256"]


def resolve(assets, project_id, identifiers):
    sources = []
    for identifier in identifiers:
        asset = assets.get(str(identifier))
        if asset["projectId"] != str(project_id) or asset["kind"] != "image":
            raise WorkspaceError(422, "VISUAL_REFERENCE_INVALID", "Escolha uma imagem da biblioteca deste destino.")
        path, _ = assets.preview(str(identifier))
        sources.append((path, asset["sha256"]))
    return sources


def stage(assets, client, job, request):
    sources = resolve(assets, job["project_id"], request.get("referenceAssetIds", []))
    if not sources:
        return
    files = DataFiles(client.root)
    if guide_id := request.get("blockingGuideAssetId"):
        source, checksum = motion_guide(assets, job["project_id"], guide_id, request.get("orientation", "landscape"))
        target = files.path(f"input/artifex/{job['id']}/blocking.mp4")
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("Guia de movimento divergente da biblioteca.")
        temporary = target.with_suffix(".tmp")
        temporary.write_bytes(data)
        os.replace(temporary, target)
    if request.get("maskAssetId") or request.get("expansion"):
        from . import image_expansion, image_masks
        from .registry import PROFILES

        editor = image_expansion if request.get("expansion") else image_masks
        picture = editor.guide(assets, job, request, PROFILES[request["profileId"]])
        target = files.path(f"input/artifex/{job['id']}/ref_0.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        picture.save(temporary, "PNG")
        os.replace(temporary, target)
        return
    for index, (source, checksum) in enumerate(sources):
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("A referência diverge do arquivo importado.")
        target = files.path(f"input/artifex/{job['id']}/ref_{index}.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = files.path(f"input/artifex/{job['id']}/ref_{index}.tmp")
        with Image.open(BytesIO(data)) as picture:
            ImageOps.exif_transpose(picture).convert("RGB").save(staging, "PNG")
        os.replace(staging, target)
