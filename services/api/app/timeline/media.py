from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.persistence.assets import Assets
from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, MP4, _input_options, _run


def verified_source(assets: Assets, row) -> Path:
    path = assets.source(row)
    try:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest == row["sha256"] and path.stat().st_size == row["size_bytes"]:
            return path
    except OSError:
        pass
    raise WorkspaceError(
        409, "ASSET_INTEGRITY_MISMATCH", "O original está ausente ou seu SHA-256 mudou."
    )


def probe(path: Path, mime: str = MP4.mime) -> dict:
    media = MEDIA_BY_MIME[mime]
    raw = _run(
        "ffprobe",
        [
            "-v",
            "error",
            *_input_options(media),
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture=True,
    )
    return json.loads(raw)
