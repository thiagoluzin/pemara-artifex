from __future__ import annotations

import json
import sqlite3
from uuid import UUID

from app.generation.contracts import LocalGeneration, generation_payload
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    fingerprint,
    require_active,
    require_project,
)

from .contracts import AssistantError, TurnRequest, TurnSnapshot
from .project_tools import _draft_view


class TurnReceipts:
    def __init__(self, database: Database):
        self.database = database

    def recover(
        self, conversation_id: UUID, request_id: UUID, digest: str | None = None
    ) -> TurnSnapshot | None:
        with self.database.transaction() as conn:
            return self._recover(conn, conversation_id, request_id, digest)

    def admit(
        self, payload: TurnRequest, digest: str, generation: LocalGeneration | None
    ) -> TurnSnapshot | None:
        with self.database.transaction(write=True) as conn:
            existing = self._recover(
                conn, payload.conversationId, payload.requestId, digest
            )
            if existing:
                return existing
            project_id = str(payload.project_id) if payload.project_id else None
            scope = conn.execute(
                "SELECT project_id,module,action FROM codex_turn_receipts WHERE conversation_id=? LIMIT 1",
                (str(payload.conversationId),),
            ).fetchone()
            if scope and (
                scope["project_id"] != project_id
                or scope["module"] != payload.module
                or (scope["project_id"] is None and scope["action"] != "chat")
            ):
                raise AssistantError(409, "CODEX_REQUEST_CONFLICT")
            if project_id:
                require_active(require_project(conn, project_id))
            effect_digest = None
            if generation:
                action = "generation"
                effect_digest = fingerprint(
                    action, project_id, generation_payload(generation)
                )
            elif payload.timelineEdit:
                action = "timeline"
                effect_digest = fingerprint(
                    action, project_id, payload.timelineEdit.model_dump(mode="json")
                )
            elif payload.draftProposal:
                action = "draft"
                target = payload.draftProposal.model_dump(
                    include={"sceneId", "takeId"}, exclude_none=True, mode="json"
                )
                effect_digest = fingerprint(action, project_id, target)
            else:
                action = "chat"
            conn.execute(
                """INSERT INTO codex_turn_receipts(request_id,conversation_id,module,project_id,fingerprint,action,effect_fingerprint,created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    str(payload.requestId),
                    str(payload.conversationId),
                    payload.module,
                    project_id,
                    digest,
                    action,
                    effect_digest,
                    utc_now(),
                ),
            )
        return None

    def finish(self, view: TurnSnapshot) -> None:
        with self.database.transaction(write=True) as conn:
            conn.execute(
                "UPDATE codex_turn_receipts SET status=?,error=? WHERE request_id=? AND status IS NULL",
                (view.status, view.error, str(view.requestId)),
            )

    def effect(self, request_id: UUID) -> dict:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM codex_turn_receipts WHERE request_id=?",
                (str(request_id),),
            ).fetchone()
            return self._effect(conn, row) if row else {}

    def _recover(
        self,
        conn: sqlite3.Connection,
        conversation_id: UUID,
        request_id: UUID,
        digest: str | None,
    ) -> TurnSnapshot | None:
        row = conn.execute(
            "SELECT * FROM codex_turn_receipts WHERE request_id=?", (str(request_id),)
        ).fetchone()
        if row is None:
            return None
        if row["conversation_id"] != str(conversation_id) or (
            digest is not None and row["fingerprint"] != digest
        ):
            if digest is not None:
                raise AssistantError(409, "CODEX_REQUEST_CONFLICT")
            return None
        effect = self._effect(conn, row)
        status = row["status"]
        return TurnSnapshot(
            requestId=request_id,
            status=status or "failed",
            text="",
            contextReset=True,
            error=row["error"] if status else "CODEX_TURN_INTERRUPTED",
            **effect,
        )

    @staticmethod
    def _effect(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
        if row["project_id"] is None:
            return {}
        key = (row["request_id"], row["project_id"])
        if row["action"] == "generation":
            job = conn.execute(
                "SELECT id,request_json FROM jobs WHERE request_id=? AND project_id=?",
                key,
            ).fetchone()
            if (
                job
                and json.loads(job["request_json"]).get("fingerprint")
                == row["effect_fingerprint"]
            ):
                return {"jobId": UUID(job["id"])}
        if row["action"] in ("timeline", "draft"):
            item = conn.execute(
                "SELECT * FROM agent_proposals WHERE id=? AND project_id=? AND source='codex'",
                key,
            ).fetchone()
            if item is None:
                return {}
            if row["action"] == "draft" and item["action"] in (
                "shot.draft",
                "take.draft",
            ):
                draft = _draft_view(item)
                field = "sceneId" if item["action"] == "shot.draft" else "takeId"
                if (
                    fingerprint("draft", row["project_id"], {field: draft[field]})
                    == row["effect_fingerprint"]
                ):
                    return {"draftResult": draft}
            if item["action"] == "timeline.edit" and item["status"] == "EXECUTED":
                data = json.loads(item["changes_json"])
                if (
                    fingerprint("timeline", row["project_id"], data["scope"])
                    == row["effect_fingerprint"]
                ):
                    return {"timelineResult": data["result"]}
        return {}
