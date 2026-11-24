from __future__ import annotations

import json
import secrets
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    audit,
    fingerprint,
    require_active,
    require_project,
)
from app.workspace.errors import WorkspaceError

from .contracts import GenerationRequest

TERMINAL = {"COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"}
QUEUED = {"QUEUED", "WAITING_FOR_RESOURCES"}
ACTIVE = {"RUNNING", "VERIFYING"}
ERROR_MESSAGES = {
    "COMFY_PROMPT_REJECTED": "O ComfyUI recusou o workflow do ARTIFEX.",
    "COMFY_EXECUTION_FAILED": "O ComfyUI registrou falha durante a geração.",
    "COMFY_SUBMISSION_UNCONFIRMED": "O estado da execução ficou incerto. O ARTIFEX preservou o pedido para consulta.",
    "COMFY_JOB_OWNERSHIP_UNVERIFIED": "O ARTIFEX não conseguiu confirmar a propriedade desse prompt.",
    "COMFY_OUTPUT_INVALID": "O arquivo entregue pelo ComfyUI não passou na validação do perfil.",
    "ASSET_REGISTER_FAILED": "O arquivo verificado não pôde ser registrado na biblioteca.",
}


class Jobs:
    def __init__(self, database: Database):
        self.database = database

    def submit(self, request: GenerationRequest, selection: dict) -> dict:
        payload = request.model_dump(mode="json")
        request_id, project_id = str(request.requestId), str(request.projectId)
        digest = fingerprint("generation", project_id, payload)
        with self.database.transaction(write=True) as conn:
            existing = conn.execute(
                "SELECT * FROM jobs WHERE request_id=?", (request_id,)
            ).fetchone()
            if existing:
                if json.loads(existing["request_json"]).get("fingerprint") != digest:
                    raise WorkspaceError(
                        409,
                        "REQUEST_ID_CONFLICT",
                        "O identificador já pertence a outro pedido.",
                    )
                return job_view(existing)
            require_active(require_project(conn, project_id))
            count = conn.execute(
                "SELECT count(*) FROM jobs WHERE status IN ('QUEUED','WAITING_FOR_RESOURCES','RUNNING','VERIFYING')"
            ).fetchone()[0]
            if count >= 12:
                raise WorkspaceError(
                    429,
                    "GENERATION_QUEUE_FULL",
                    "Aguarde outra geração da fila terminar.",
                )
            now = utc_now()
            identifier = str(uuid4())
            saved = {
                "request": payload,
                "fingerprint": digest,
                "selection": selection,
                "seed": secrets.randbits(48),
            }
            conn.execute(
                """INSERT INTO jobs (id, request_id, project_id, media_type, engine_id, status,
                   request_json, stage, created_at, updated_at) VALUES (?, ?, ?, 'image', ?, 'QUEUED', ?, 'QUEUED', ?, ?)""",
                (
                    identifier,
                    request_id,
                    project_id,
                    selection["engineId"],
                    json.dumps(saved),
                    now,
                    now,
                ),
            )
            _event(conn, identifier, "QUEUED", {"engineId": selection["engineId"]}, now)
            audit(
                conn,
                project_id,
                "generation.authorized",
                None,
                identifier,
                {"engineId": selection["engineId"], "scope": "one_local_image"},
                now,
            )
            return job_view(_require_job(conn, identifier))

    def get(self, identifier: str) -> dict:
        with self.database.transaction() as conn:
            return job_view(_require_job(conn, identifier))

    def for_request(self, identifier: str) -> dict | None:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE request_id=?", (identifier,)
            ).fetchone()
            return job_view(row) if row else None

    def list(self, project_id: str, limit: int) -> list[dict]:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY created_at DESC, id DESC LIMIT ?",
                (project_id, limit),
            )
            return [job_view(row) for row in rows]

    def cancel(self, identifier: str) -> dict:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if (
                job["status"] in TERMINAL
                or job["status"] == "VERIFYING"
                or job["cancel_requested"]
            ):
                return job_view(job)
            now = utc_now()
            if job["status"] in QUEUED:
                conn.execute(
                    "UPDATE jobs SET status='CANCELED', stage='CANCELED', cancel_requested=1, updated_at=?, finished_at=? WHERE id=?",
                    (now, now, identifier),
                )
                _event(conn, identifier, "CANCELED", {}, now)
            else:
                conn.execute(
                    "UPDATE jobs SET cancel_requested=1, updated_at=? WHERE id=?",
                    (now, identifier),
                )
                _event(conn, identifier, "CANCEL_REQUESTED", {}, now)
            return job_view(_require_job(conn, identifier))

    def next(self) -> sqlite3.Row | None:
        with self.database.transaction() as conn:
            return conn.execute("""SELECT * FROM jobs WHERE status IN ('RUNNING','VERIFYING','QUEUED','WAITING_FOR_RESOURCES')
                AND media_type='image' ORDER BY CASE WHEN status IN ('RUNNING','VERIFYING') THEN 0 ELSE 1 END,
                created_at, id LIMIT 1""").fetchone()

    def raw(self, identifier: str) -> sqlite3.Row:
        with self.database.transaction() as conn:
            return _require_job(conn, identifier)

    def wait(self, identifier: str, reason: str) -> None:
        self.transition(identifier, QUEUED, "WAITING_FOR_RESOURCES", reason)

    def dispatch(self, identifier: str, worker_id: str) -> bool:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if job["status"] not in QUEUED or job["cancel_requested"]:
                return False
            project = require_project(conn, job["project_id"])
            if project["archived_at"] is not None:
                _transition(conn, job, "CANCELED", "PROJECT_ARCHIVED", utc_now())
                return False
            now = utc_now()
            # O prompt recebe a mesma identidade antes do I/O. Uma resposta perdida nunca dispara outro POST.
            conn.execute(
                "UPDATE jobs SET prompt_id=?, owner_json=?, started_at=? WHERE id=?",
                (
                    identifier,
                    json.dumps({"workerId": worker_id, "promptId": identifier}),
                    now,
                    identifier,
                ),
            )
            _transition(conn, job, "RUNNING", "SUBMITTING", now)
            return True

    def transition(
        self,
        identifier: str,
        prior: set[str],
        status: str,
        stage: str,
        *,
        error: str | None = None,
    ) -> None:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] in prior and (row["status"], row["stage"]) != (
                status,
                stage,
            ):
                _transition(conn, row, status, stage, utc_now(), error=error)

    def verify(self, identifier: str) -> bool:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if job["status"] == "VERIFYING":
                return True
            if job["status"] != "RUNNING":
                return False
            now = utc_now()
            if job["cancel_requested"]:
                _transition(conn, job, "CANCELED", "CANCELED", now)
                return False
            _transition(conn, job, "VERIFYING", "VERIFYING", now)
            return True

    def complete(self, identifier: str, receipt: dict) -> None:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] not in ACTIVE:
                return
            now = utc_now()
            conn.execute(
                "UPDATE jobs SET receipt_json=?, progress=1 WHERE id=?",
                (json.dumps(receipt), identifier),
            )
            _transition(conn, row, "COMPLETED", "COMPLETED", now)
            audit(
                conn,
                row["project_id"],
                "generation.completed",
                None,
                identifier,
                {"artifactId": receipt["artifactId"], "sha256": receipt["sha256"]},
                now,
            )

    def heartbeat(self, worker_id: str, pid: int, job_id: str | None) -> None:
        with self.database.transaction(write=True) as conn:
            conn.execute(
                """INSERT INTO generation_worker VALUES (1,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET
                worker_id=excluded.worker_id, pid=excluded.pid, heartbeat=excluded.heartbeat, job_id=excluded.job_id""",
                (worker_id, pid, utc_now(), job_id),
            )

    def worker_ready(self) -> bool:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT heartbeat FROM generation_worker WHERE singleton=1"
            ).fetchone()
        return bool(
            row
            and (
                datetime.now(timezone.utc) - datetime.fromisoformat(row["heartbeat"])
            ).total_seconds()
            < 45
        )


def _require_job(conn: sqlite3.Connection, identifier: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM jobs WHERE id=? AND media_type='image'", (identifier,)
    ).fetchone()
    if row is None:
        raise WorkspaceError(404, "JOB_NOT_FOUND", "Geração não encontrada.")
    return row


def _event(
    conn: sqlite3.Connection, identifier: str, name: str, details: dict, now: str
) -> None:
    conn.execute(
        "INSERT INTO job_events SELECT ?, COALESCE(max(seq),0)+1, ?, ?, ? FROM job_events WHERE job_id=?",
        (identifier, name, json.dumps(details), now, identifier),
    )


def _transition(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    status: str,
    stage: str,
    now: str,
    *,
    error: str | None = None,
) -> None:
    message = (
        {
            "code": error,
            "message": ERROR_MESSAGES.get(error, "Falha durante a geração."),
            "retryable": False,
        }
        if error
        else None
    )
    conn.execute(
        "UPDATE jobs SET status=?, stage=?, error_json=?, updated_at=?, finished_at=? WHERE id=?",
        (
            status,
            stage,
            json.dumps(message) if message else None,
            now,
            now if status in TERMINAL else None,
            row["id"],
        ),
    )
    _event(
        conn,
        row["id"],
        status,
        {"stage": stage, **({"error": error} if error else {})},
        now,
    )


def job_view(row: sqlite3.Row) -> dict:
    receipt = json.loads(row["receipt_json"]) if row["receipt_json"] else None
    request = json.loads(row["request_json"])
    selection = request.get("selection", {})
    return {
        "schemaVersion": "1.0",
        "jobId": row["id"],
        "requestId": row["request_id"],
        "projectId": row["project_id"],
        "status": row["status"],
        "stage": row["stage"],
        "progress": row["progress"],
        "engineId": row["engine_id"],
        "selectionReason": selection.get("selectionReason"),
        "profileId": selection.get("profileId"),
        "createdAt": row["created_at"],
        "startedAt": row["started_at"],
        "finishedAt": row["finished_at"],
        "cancellationRequested": bool(row["cancel_requested"]),
        "artifactIds": [receipt["artifactId"]] if receipt else [],
        "receipt": receipt,
        "error": json.loads(row["error_json"]) if row["error_json"] else None,
    }
