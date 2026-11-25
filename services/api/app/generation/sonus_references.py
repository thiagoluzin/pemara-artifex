from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.persistence.assets import Assets, require_asset
from app.workspace.errors import WorkspaceError

VOICE_MAX_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True)
class VoiceReference:
    asset_id: str
    sha256: str
    transcript: str
    path: Path
    mime: str


def validate_voice_asset(asset: sqlite3.Row, project_id: str, *, limit: int = 60) -> None:
    duration = json.loads(asset["metadata_json"]).get("durationSeconds") or 0
    if (
        asset["project_id"] != project_id
        or asset["kind"] != "audio"
        or asset["mime"] not in {"audio/wav", "audio/mpeg"}
        or not 1 <= duration <= limit
        or asset["size_bytes"] > VOICE_MAX_BYTES
    ):
        raise WorkspaceError(
            422, "VOICE_REFERENCE_INVALID", f"Escolha um WAV ou MP3 de 1 a {limit} s e até 32 MiB deste projeto."
        )


def require_voice_reference(
    conn: sqlite3.Connection, library: Assets, project_id: str, profile_id: str, *, conversion: bool = False
) -> VoiceReference:
    scope = conn.execute(
        """SELECT source_asset_id, source_sha256, transcript, scope, allow_conversion
           FROM sonus_voice_profiles WHERE id=? AND project_id=? AND revoked_at IS NULL""",
        (profile_id, project_id),
    ).fetchone()
    allowed = scope and (
        (scope["scope"] == "convert" or scope["allow_conversion"])
        if conversion else (scope["scope"] == "clone" and scope["transcript"])
    )
    if not allowed:
        raise WorkspaceError(403, "VOICE_CONSENT_REQUIRED", "Escolha uma voz com autorização ativa para esta operação.")
    asset = require_asset(conn, scope["source_asset_id"])
    validate_voice_asset(asset, project_id, limit=30 if conversion else 60)
    if scope["source_sha256"] != asset["sha256"]:
        raise WorkspaceError(409, "VOICE_REFERENCE_CHANGED", "A gravação difere da referência autorizada.")
    return VoiceReference(asset["id"], asset["sha256"], scope["transcript"] or "", library.source(asset), asset["mime"])
