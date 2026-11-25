from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import unicodedata
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from app.workspace.errors import WorkspaceError


def require_project(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise WorkspaceError(404, "PROJECT_NOT_FOUND", "Projeto não encontrado.")
    return row


def require_revision(project: sqlite3.Row, expected: int) -> None:
    if project["revision"] != expected:
        raise WorkspaceError(
            409,
            "PROJECT_REVISION_CONFLICT",
            "O projeto mudou. Recarregue os dados e revise a alteração.",
            currentRevision=project["revision"],
        )


def require_storage_idle(row: sqlite3.Row) -> None:
    if "storage_phase" in row.keys() and row["storage_phase"] is not None:
        raise WorkspaceError(
            409,
            "PROJECT_STORAGE_PENDING",
            "Conclua a operação de armazenamento deste projeto em Projetos.",
        )


def require_active(row: sqlite3.Row) -> None:
    require_storage_idle(row)
    if row["archived_at"] is not None:
        raise WorkspaceError(
            409,
            "ITEM_ARCHIVED",
            "Restaure o item arquivado antes de alterar seu conteúdo.",
        )


def fingerprint(operation: str, target: str, payload: dict) -> str:
    value = json.dumps(
        [operation, target, payload],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def replay(conn: sqlite3.Connection, request_id: str, digest: str) -> dict | None:
    existing = conn.execute(
        "SELECT fingerprint, result_json FROM mutation_receipts WHERE request_id = ?",
        (request_id,),
    ).fetchone()
    if existing is None:
        return None
    if existing["fingerprint"] != digest:
        raise WorkspaceError(
            409, "REQUEST_ID_CONFLICT", "O identificador já pertence a outra operação."
        )
    return json.loads(existing["result_json"])


def save_receipt(
    conn: sqlite3.Connection, request_id: str, digest: str, result: dict, now: str
) -> dict:
    conn.execute(
        "INSERT INTO mutation_receipts VALUES (?, ?, ?, ?)",
        (request_id, digest, json.dumps(result), now),
    )
    return result


def audit(
    conn: sqlite3.Connection,
    project_id: str,
    action: str,
    project_revision: int | None,
    entity_id: str,
    changes: dict,
    now: str,
) -> None:
    conn.execute(
        "INSERT INTO audit_events (id, actor, action, project_id, revision, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            str(uuid4()),
            "local",
            action,
            project_id,
            project_revision,
            json.dumps({"entityId": entity_id, "changes": changes}, ensure_ascii=False),
            now,
        ),
    )


def revise_project(
    conn: sqlite3.Connection,
    project: sqlite3.Row,
    action: str,
    entity_id: str,
    changes: dict,
    now: str,
) -> dict:
    revision = project["revision"] + 1
    project_id = project["id"]
    conn.execute(
        "UPDATE projects SET revision = ?, updated_at = ? WHERE id = ?",
        (revision, now, project_id),
    )
    audit(conn, project_id, action, revision, entity_id, changes, now)
    return {"projectId": project_id, "entityId": entity_id, "projectRevision": revision}


def search_key(value: str) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFD", value.casefold())
        if not unicodedata.combining(char)
    )


def encode_cursor(timestamp: str, identifier: str) -> str:
    raw = f"{timestamp}|{identifier}".encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        raw = base64.b64decode(
            cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True
        )
        timestamp, identifier = raw.decode("ascii").split("|")
        if not timestamp.endswith("Z") or UUID(identifier).version != 4:
            raise ValueError
        datetime.fromisoformat(timestamp)
        return timestamp, identifier
    except (ValueError, UnicodeError) as exc:
        raise WorkspaceError(
            422, "CURSOR_INVALID", "O cursor de paginação é inválido."
        ) from exc


def row_dict(row: sqlite3.Row, fields: dict[str, str]) -> dict[str, Any]:
    return {public: row[column] for public, column in fields.items()}
