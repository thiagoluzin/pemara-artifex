"""Project-scoped media for native Imago and Cinema conditioning."""
import hashlib
import os
from io import BytesIO

from PIL import Image, ImageOps

from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles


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
