from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import UUID4, StrictBool

from app.generation.contracts import StrictModel
from app.generation.sonus_profile import PROFILE
from app.persistence.assets import require_asset
from app.persistence.database import utc_now
from app.persistence.workspace_queries import audit, require_active, require_project
from app.routes.local_access import WorkspaceJSONRoute, WorkspaceRoute
from app.workspace.errors import WorkspaceError

router = APIRouter(route_class=WorkspaceRoute, tags=["sonus"])
json_routes = APIRouter(route_class=WorkspaceJSONRoute)


class VoiceConsent(StrictModel):
    requestId: UUID4
    sourceAssetId: UUID4
    ownerReference: Literal["self"]
    scope: Literal["clone", "convert"]
    consent: StrictBool


def voice_view(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "sourceAssetId": row["source_asset_id"],
        "ownerReference": row["owner_reference"],
        "scope": row["scope"],
        "consentStatus": "REVOKED" if row["revoked_at"] else "ACTIVE",
        "createdAt": row["created_at"],
        "revokedAt": row["revoked_at"],
    }


@router.get("/sonus")
def capabilities(request: Request) -> dict:
    service = request.app.state.generation
    engine = service.sonus.check()
    worker_ready = service.jobs.worker_ready()
    ready = engine["status"] == "available" and worker_ready
    return {
        "schemaVersion": "1.0",
        "narration": {
            "status": "available" if ready else "unavailable",
            "reason": "LOCAL_NARRATION_READY"
            if ready
            else (
                engine["reasons"][0]
                if engine["reasons"]
                else "GENERATION_WORKER_UNAVAILABLE"
            ),
            "profile": PROFILE,
            "voices": engine["capabilities"]["modesInfo"]["narration"]["voices"],
        },
        "music": {"status": "unavailable", "reason": "SONUS_MUSIC_ENGINE_UNAVAILABLE"},
        "sfx": {"status": "unavailable", "reason": "SONUS_SFX_ENGINE_UNAVAILABLE"},
        "clone": {"status": "unavailable", "reason": "SONUS_CLONE_ENGINE_UNAVAILABLE"},
        "convert": {
            "status": "unavailable",
            "reason": "SONUS_CONVERT_ENGINE_UNAVAILABLE",
        },
    }


@router.get("/projects/{project_id}/sonus/voice-profiles")
def list_profiles(project_id: UUID4, request: Request) -> dict:
    with request.app.state.generation.database.transaction() as conn:
        require_project(conn, str(project_id))
        rows = conn.execute(
            """SELECT * FROM sonus_voice_profiles WHERE project_id=?
               ORDER BY revoked_at IS NOT NULL, created_at DESC, id DESC LIMIT 100""",
            (str(project_id),),
        )
        return {"items": [voice_view(row) for row in rows]}


@json_routes.post("/projects/{project_id}/sonus/voice-profiles", status_code=201)
def register_profile(
    project_id: UUID4, payload: VoiceConsent, request: Request
) -> dict:
    if not payload.consent:
        raise WorkspaceError(
            403,
            "VOICE_CONSENT_REQUIRED",
            "Confirme o consentimento para usar sua voz neste projeto.",
        )
    project, identifier, source = map(
        str, (project_id, payload.requestId, payload.sourceAssetId)
    )
    database = request.app.state.generation.database
    with database.transaction(write=True) as conn:
        require_active(require_project(conn, project))
        previous = conn.execute(
            "SELECT * FROM sonus_voice_profiles WHERE id=?", (identifier,)
        ).fetchone()
        if previous:
            if (
                previous["project_id"] != project
                or previous["scope"] != payload.scope
                or (
                    previous["revoked_at"] is None
                    and previous["source_asset_id"] != source
                )
            ):
                raise WorkspaceError(
                    409,
                    "REQUEST_ID_CONFLICT",
                    "O identificador já pertence a outra autorização.",
                )
            return voice_view(previous)
        asset = require_asset(conn, source)
        if asset["project_id"] != project or asset["kind"] != "audio":
            raise WorkspaceError(
                422,
                "VOICE_REFERENCE_INVALID",
                "Selecione um áudio da biblioteca deste projeto.",
            )
        if conn.execute(
            """SELECT 1 FROM sonus_voice_profiles WHERE project_id=? AND source_asset_id=?
               AND scope=? AND revoked_at IS NULL""",
            (project, source, payload.scope),
        ).fetchone():
            raise WorkspaceError(
                409,
                "VOICE_CONSENT_RECORDED",
                "Já existe consentimento para este áudio e esta finalidade.",
            )
        now = utc_now()
        conn.execute(
            """INSERT INTO sonus_voice_profiles
               (id, project_id, source_asset_id, source_sha256, owner_reference, scope, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (
                identifier,
                project,
                source,
                asset["sha256"],
                payload.ownerReference,
                payload.scope,
                now,
            ),
        )
        audit(
            conn,
            project,
            "sonus.voice_authorized",
            None,
            identifier,
            {"scope": payload.scope},
            now,
        )
        return voice_view(
            conn.execute(
                "SELECT * FROM sonus_voice_profiles WHERE id=?", (identifier,)
            ).fetchone()
        )


@router.post("/projects/{project_id}/sonus/voice-profiles/{profile_id}/revoke")
def revoke_profile(project_id: UUID4, profile_id: UUID4, request: Request) -> dict:
    project, identifier = str(project_id), str(profile_id)
    with request.app.state.generation.database.transaction(write=True) as conn:
        row = conn.execute(
            "SELECT * FROM sonus_voice_profiles WHERE id=? AND project_id=?",
            (identifier, project),
        ).fetchone()
        if not row:
            raise WorkspaceError(
                404,
                "VOICE_PROFILE_NOT_FOUND",
                "Autorização de voz indisponível neste projeto.",
            )
        if row["revoked_at"] is not None:
            return voice_view(row)
        now = utc_now()
        conn.execute(
            """UPDATE sonus_voice_profiles SET revoked_at=?, source_asset_id=NULL,
               source_sha256=NULL WHERE id=?""",
            (now, identifier),
        )
        audit(
            conn,
            project,
            "sonus.voice_revoked",
            None,
            identifier,
            {"scope": row["scope"]},
            now,
        )
        return voice_view(
            conn.execute(
                "SELECT * FROM sonus_voice_profiles WHERE id=?", (identifier,)
            ).fetchone()
        )


router.include_router(json_routes)
