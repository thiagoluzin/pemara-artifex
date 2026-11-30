from __future__ import annotations

import json
import sqlite3
from uuid import NAMESPACE_URL, UUID, uuid5

from app.workspace.errors import WorkspaceError

from .database import utc_now

PROJECT = "project_id=:project_id"
SCENES = f"SELECT id FROM scenes WHERE {PROJECT}"
TAKES = f"SELECT id FROM takes WHERE scene_id IN ({SCENES})"
VERSIONS = f"SELECT id FROM take_versions WHERE take_id IN ({TAKES})"
TIMELINES = f"SELECT id FROM timelines WHERE {PROJECT}"
TRACKS = f"SELECT id FROM tracks WHERE timeline_id IN ({TIMELINES})"
JOBS = f"SELECT id FROM jobs WHERE {PROJECT}"

# A ordem é de pais para filhos. As mesmas seleções formam o catálogo do ZIP.
PROJECT_ROWS = (
    ("projects", "id=:project_id"),
    ("episodes", PROJECT),
    ("scenes", PROJECT),
    ("takes", f"scene_id IN ({SCENES})"),
    ("assets", PROJECT),
    ("take_versions", f"take_id IN ({TAKES})"),
    ("take_markers", f"version_id IN ({VERSIONS})"),
    ("characters", PROJECT),
    ("jobs", PROJECT),
    ("job_events", f"job_id IN ({JOBS})"),
    ("timelines", PROJECT),
    ("timeline_revisions", f"timeline_id IN ({TIMELINES})"),
    ("timeline_exports", f"timeline_id IN ({TIMELINES})"),
    ("film_plans", PROJECT),
    ("film_parts", PROJECT),
    ("film_exports", PROJECT),
    ("tracks", f"timeline_id IN ({TIMELINES})"),
    ("clips", f"track_id IN ({TRACKS})"),
    ("sonus_voice_profiles", PROJECT),
    ("voice_consents", PROJECT),
    ("agent_proposals", PROJECT),
    ("audit_events", PROJECT),
    (
        "mutation_receipts",
        "json_extract(result_json,'$.projectId')=:project_id OR "
        "json_extract(result_json,'$.id')=:project_id",
    ),
)


def project_records(conn: sqlite3.Connection, project_id: str) -> dict[str, list[dict]]:
    return {
        table: [
            dict(row)
            for row in conn.execute(
                f"SELECT * FROM {table} WHERE {scope}", {"project_id": project_id}
            )
        ]
        for table, scope in PROJECT_ROWS
    }


def erase_records(conn: sqlite3.Connection, project_id: str) -> None:
    params = {"project_id": project_id}
    conn.execute(
        f"UPDATE generation_worker SET job_id=NULL WHERE job_id IN ({JOBS})", params
    )
    conn.execute(
        f"UPDATE take_versions SET parent_version_id=NULL WHERE take_id IN ({TAKES})",
        params,
    )
    for table, scope in reversed(PROJECT_ROWS):
        conn.execute(f"DELETE FROM {table} WHERE {scope}", params)


def check_project_idle(conn: sqlite3.Connection, project_id: str) -> None:
    if conn.execute(
        f"""SELECT 1 FROM jobs WHERE {PROJECT}
               AND status NOT IN ('COMPLETED','FAILED','CANCELED','INTERRUPTED')
            UNION ALL
            SELECT 1 FROM timeline_exports WHERE timeline_id IN ({TIMELINES})
               AND status IN ('QUEUED','RUNNING')
            UNION ALL
            SELECT 1 FROM film_exports WHERE {PROJECT}
               AND status IN ('QUEUED','RUNNING','PAUSING')
            UNION ALL
            SELECT 1 FROM generation_worker WHERE job_id IN ({JOBS})
               AND (julianday(:now) - julianday(heartbeat))*86400 < 10
            LIMIT 1""",
        {"project_id": project_id, "now": utc_now()},
    ).fetchone():
        raise WorkspaceError(
            409,
            "PROJECT_WORK_ACTIVE",
            "Aguarde ou cancele as gerações e exportações deste projeto antes de continuar.",
        )


def owned_paths(
    project_id: str, records: dict[str, list[dict]], *, engine: bool
) -> dict[str, set[str]]:
    workspace = {f"projects/{project_id}"}
    engine_paths = set()
    for row in records["mutation_receipts"]:
        receipt = json.loads(row["result_json"])
        if backup := receipt.get("backupId"):
            workspace.add(f"backups/{_uuid(backup)}")
    for row in records["timeline_exports"]:
        workspace.add(f"staging/exports/{_uuid(row['id'])}.mp4")
    for row in records["jobs"]:
        job_id = _uuid(row["id"])
        workspace.add(f"music/{job_id}")
        if engine:
            engine_paths.add(f"input/artifex/{job_id}")
            engine_paths.add(f"output/artifex/{job_id}")
            attempts = json.loads(row["request_json"]).get("attempt", 0)
            for index in range(1, attempts + 1):
                prompt = uuid5(NAMESPACE_URL, f"artifex:attempt:{job_id}:{index}")
                engine_paths.add(f"output/artifex/{prompt}")
    return {"workspace": workspace, **({"engine": engine_paths} if engine else {})}


def _uuid(identifier: str) -> str:
    try:
        if str(UUID(identifier)) == identifier:
            return identifier
    except (TypeError, ValueError, AttributeError):
        pass
    raise WorkspaceError(
        409,
        "PROJECT_STORAGE_INVALID",
        "Um identificador de armazenamento do projeto é inválido.",
    )
