from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import UUID4, Field, StrictBool

from app.generation.contracts import StrictModel
from app.generation.sonus_foley import PROFILE as FOLEY_PROFILE
from app.generation.sonus_profile import PROFILE
from app.generation.sonus_references import validate_voice_asset
from app.generation.sonus_seedvc import PROFILE as SEEDVC_PROFILE, conversion_source
from app.persistence.assets import Assets, require_asset
from app.persistence.database import utc_now
from app.persistence.workspace_queries import audit, require_active, require_project, require_storage_idle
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
    label: str | None = Field(default=None, min_length=1, max_length=100)
    transcript: str | None = Field(default=None, min_length=1, max_length=5000)
    allowConversion: StrictBool = False


def voice_view(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "sourceAssetId": row["source_asset_id"],
        "ownerReference": row["owner_reference"],
        "scope": row["scope"],
        "label": row["label"],
        "readyForClone": row["scope"] == "clone" and bool(row["transcript"]) and row["revoked_at"] is None,
        "readyForConversion": (row["scope"] == "convert" or bool(row["allow_conversion"])) and row["revoked_at"] is None,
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
    seed = service.seedvc.check()
    foley = service.foley.check()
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
            "presets": engine["capabilities"]["modesInfo"]["narration"]["presets"],
        },
        "sfx": {
            "status": "available" if foley["status"] == "available" and worker_ready else "unavailable",
            "reason": "LOCAL_FOLEY_READY"
            if foley["status"] == "available" and worker_ready
            else (foley["reasons"][0] if foley["reasons"] else "GENERATION_WORKER_UNAVAILABLE"),
            "profile": FOLEY_PROFILE,
        },
        "clone": {"status": "available" if ready else "unavailable", "engineId": PROFILE["engineId"]},
        "convert": {
            "status": "available" if seed["status"] == "available" and worker_ready else "unavailable",
            "reason": seed["reasons"][0] if seed["reasons"] else ("LOCAL_CONVERSION_READY" if worker_ready else "GENERATION_WORKER_UNAVAILABLE"),
            "profile": SEEDVC_PROFILE,
            "backgroundReady": service.seedvc.background_ready(),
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


@router.get("/projects/{project_id}/sonus/conversion-source/{asset_id}")
def source_details(project_id: UUID4, asset_id: UUID4, request: Request) -> dict:
    database = request.app.state.generation.database
    with database.transaction() as conn:
        require_project(conn, str(project_id))
        return conversion_source(conn, Assets(database), str(project_id), str(asset_id)).media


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
    if payload.scope == "clone" and (payload.label is None or payload.transcript is None):
        raise WorkspaceError(422, "VOICE_TRANSCRIPT_REQUIRED", "Informe o nome e a transcrição exata da gravação.")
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
                    and (previous["source_asset_id"], previous["label"], previous["transcript"], bool(previous["allow_conversion"]))
                    != (source, payload.label, payload.transcript, payload.allowConversion)
                )
            ):
                raise WorkspaceError(
                    409,
                    "REQUEST_ID_CONFLICT",
                    "O identificador já pertence a outra autorização.",
                )
            return voice_view(previous)
        asset = require_asset(conn, source)
        validate_voice_asset(asset, project, limit=30 if payload.scope == "convert" or payload.allowConversion else 60)
        existing = conn.execute(
            """SELECT id, transcript FROM sonus_voice_profiles WHERE project_id=? AND source_asset_id=?
               AND scope=? AND revoked_at IS NULL""",
            (project, source, payload.scope),
        ).fetchone()
        if existing and (payload.scope != "clone" or existing["transcript"]):
            raise WorkspaceError(
                409,
                "VOICE_CONSENT_RECORDED",
                "Já existe consentimento para este áudio e esta finalidade.",
            )
        now = utc_now()
        if existing:
            revoke_reference(conn, existing["id"], now)
            audit(conn, project, "sonus.voice_revoked", None, existing["id"], {"scope": "clone"}, now)
        conn.execute(
            """INSERT INTO sonus_voice_profiles
               (id, project_id, source_asset_id, source_sha256, owner_reference, scope, created_at, label, transcript, allow_conversion)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                identifier,
                project,
                source,
                asset["sha256"],
                payload.ownerReference,
                payload.scope,
                now,
                payload.label,
                payload.transcript,
                int(payload.allowConversion),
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
        require_storage_idle(require_project(conn, project))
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
        revoke_reference(conn, identifier, now)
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


def revoke_reference(conn: sqlite3.Connection, identifier: str, now: str) -> None:
    conn.execute(
        """UPDATE sonus_voice_profiles SET revoked_at=?, source_asset_id=NULL,
           source_sha256=NULL, label=NULL, transcript=NULL, allow_conversion=0 WHERE id=?""",
        (now, identifier),
    )


router.include_router(json_routes)
