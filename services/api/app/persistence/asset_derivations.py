"""Cópia de uma criação avulsa e extração de uma âncora de vídeo."""
import hashlib
import shutil
from pathlib import Path

from app.persistence.assets import require_asset
from app.persistence.projects import QUICK_COLLECTION
from app.timeline.media import verified_source
from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, MP4, PNG, _input_options, _run


def _source(assets, asset_id):
    assets.preview(asset_id)
    with assets.database.transaction() as conn:
        row = require_asset(conn, asset_id)
    return row, verified_source(assets, row)


def copy_from_gallery(assets, asset_id, project_id, request_id):
    row, path = _source(assets, asset_id)
    if row["project_id"] != QUICK_COLLECTION or project_id == QUICK_COLLECTION:
        raise WorkspaceError(422, "GALLERY_SOURCE_REQUIRED", "Escolha uma criação avulsa e um projeto de destino.")
    source = assets.get(asset_id)
    stage = assets.stage(project_id, source["filename"], MEDIA_BY_MIME[row["mime"]], row["size_bytes"])
    try:
        shutil.copyfile(path, stage.source)
        with stage.source.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != row["sha256"]:
                raise WorkspaceError(409, "ASSET_INTEGRITY_MISMATCH", "A cópia diverge da origem.")
        return assets.register(project_id, request_id, stage, row["sha256"], row["size_bytes"],
                               derivation={"type": "gallery_copy", "sourceAssetId": asset_id, "sourceSha256": row["sha256"]})
    finally:
        stage.cleanup()


def extract_frame(assets, asset_id, frame, request_id):
    row, path = _source(assets, asset_id)
    if row["mime"] != MP4.mime:
        raise WorkspaceError(422, "VIDEO_REQUIRED", "Escolha um vídeo para extrair o quadro.")
    stem = Path(assets.get(asset_id)["filename"]).stem[:115]
    stage = assets.stage(row["project_id"], f"{stem}-quadro-{frame}.png", PNG, None)
    try:
        _run("ffmpeg", ["-v", "error", *_input_options(MP4), "-i", str(path), "-map", "0:V:0",
                        "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", "-fps_mode", "vfr", str(stage.source)])
        if not stage.source.is_file():
            raise WorkspaceError(422, "FRAME_OUT_OF_RANGE", "O quadro escolhido está fora deste vídeo.")
        with stage.source.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        return assets.register(row["project_id"], request_id, stage, digest, stage.source.stat().st_size,
                               derivation={"type": "video_frame", "sourceAssetId": asset_id,
                                           "sourceSha256": row["sha256"], "frame": frame})
    finally:
        stage.cleanup()

