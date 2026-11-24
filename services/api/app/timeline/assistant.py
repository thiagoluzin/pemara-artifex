from __future__ import annotations

import json
import sqlite3
from threading import Lock
from uuid import UUID

from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import require_active, require_project
from app.workspace.errors import WorkspaceError

from .contracts import (
    MoveClip,
    TimelineApplyInput,
    TimelineApproval,
    TimelineContextInput,
    TimelineProposalInput,
)
from .store import (
    _apply,
    _clip,
    _view,
    apply_revision,
    end_frame,
    require_timeline,
    require_timeline_revision,
    snapshot,
)

TIMELINE_TOOLS = {
    "artifex_get_timeline_context": (
        TimelineContextInput,
        "Consulta o clipe, os tipos de mídia na faixa e a abertura de imagens fixas imediatamente antes do vídeo selecionado. Os intervalos usam quadros na taxa fps informada.",
    ),
    "artifex_propose_timeline_edit": (
        TimelineProposalInput,
        "Valida uma alteração no clipe autorizado. Aceita trim (intervalo de origem com fim exclusivo), move, volume e cut_opening_still (retira as imagens iniciais antes do vídeo selecionado e antecipa a faixa de vídeo). Devolve proposalId.",
    ),
    "artifex_apply_timeline_edit": (
        TimelineApplyInput,
        "Aplica a proposta já validada, com autorização ativa e expectedRevision exata. Retorna a revisão persistida.",
    ),
}


class TimelineAgent:
    def __init__(self, database: Database):
        self.database = database
        self._active: tuple[UUID, TimelineApproval] | None = None
        self._lock = Lock()

    def prepare(self, approval: TimelineApproval) -> None:
        with self.database.transaction() as conn:
            self._selection(conn, approval)

    def activate(self, key: UUID, approval: TimelineApproval) -> None:
        with self._lock:
            self._active = (key, approval)

    def close(self, key: UUID) -> None:
        with self._lock:
            if self._active and self._active[0] == key:
                self._active = None

    @staticmethod
    def _selection(conn: sqlite3.Connection, approval: TimelineApproval):
        project = require_project(conn, str(approval.projectId))
        require_active(project)
        timeline = require_timeline(conn, project["id"])
        if timeline["id"] != str(approval.timelineId):
            raise WorkspaceError(
                404, "TIMELINE_NOT_FOUND", "Montagem não encontrada neste projeto."
            )
        require_timeline_revision(timeline, approval.expectedRevision)
        current = snapshot(conn, timeline)
        selected = _clip(
            {clip["id"]: clip for clip in current["clips"]}, str(approval.clipId)
        )
        return project, timeline, current, selected

    def result(self, key: UUID, approval: TimelineApproval) -> dict | None:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT changes_json FROM agent_proposals WHERE id=? AND project_id=? AND action='timeline.edit' AND status='EXECUTED'",
                (str(key), str(approval.projectId)),
            ).fetchone()
            data = json.loads(row["changes_json"]) if row else {}
            return (
                data.get("result")
                if data.get("scope") == approval.model_dump(mode="json")
                else None
            )

    def tool(self, name: str, payload: TimelineContextInput) -> dict:
        with self._lock:
            if not self._active or self._active[0] != payload.authorizationId:
                raise WorkspaceError(
                    403,
                    "TIMELINE_APPROVAL_REQUIRED",
                    "Autorize uma edição na aba Continuação e edição.",
                )
            key, approval = self._active
            if name == "artifex_get_timeline_context":
                return self._context(approval)
            if isinstance(payload, TimelineProposalInput):
                return self._propose(key, approval, payload)
            if isinstance(payload, TimelineApplyInput):
                return self._execute(key, approval, payload)
            raise WorkspaceError(
                422, "TOOL_INPUT_INVALID", "Confira os parâmetros da ferramenta."
            )

    def _context(self, approval: TimelineApproval) -> dict:
        with self.database.transaction() as conn:
            project, timeline, state, clip = self._selection(conn, approval)
            view = _view(conn, state)
            assets = {asset["id"]: asset for asset in view["assets"]}
            media = assets[clip["assetId"]]
            take = None
            if clip["takeVersionId"]:
                row = conn.execute(
                    """SELECT t.id,t.title,s.title AS scene_title FROM take_versions v
                       JOIN takes t ON t.id=v.take_id JOIN scenes s ON s.id=t.scene_id
                       WHERE v.id=? AND s.project_id=?""",
                    (clip["takeVersionId"], project["id"]),
                ).fetchone()
                if row:
                    take = {
                        "id": row["id"],
                        "title": row["title"],
                        "scene": row["scene_title"],
                    }
            opening = view["openingStill"]
            return {
                "projectId": project["id"],
                "timelineId": timeline["id"],
                "revision": timeline["revision"],
                "fps": state["fps"],
                "clip": clip,
                "take": take,
                "media": {
                    key: media[key]
                    for key in ("id", "kind", "filename", "durationSeconds", "sha256")
                },
                "openingStill": opening
                if opening and opening["nextClipId"] == clip["id"]
                else None,
                "occupiedRanges": [
                    {
                        "startFrame": item["startFrame"],
                        "endFrame": end_frame(item),
                        "mediaKind": assets[item["assetId"]]["kind"],
                    }
                    for item in state["clips"]
                    if item["trackId"] == clip["trackId"] and item["id"] != clip["id"]
                ],
            }

    def _propose(
        self, key: UUID, approval: TimelineApproval, payload: TimelineProposalInput
    ) -> dict:
        if any(
            item.clipId != approval.clipId
            or (isinstance(item, MoveClip) and item.trackId)
            for item in payload.operations
        ):
            raise WorkspaceError(
                403,
                "TIMELINE_EDIT_OUT_OF_SCOPE",
                "A autorização vale para o clipe selecionado na mesma faixa.",
            )
        data = {
            "scope": approval.model_dump(mode="json"),
            "operations": payload.model_dump(mode="json")["operations"],
        }
        with self.database.transaction(write=True) as conn:
            row = conn.execute(
                "SELECT * FROM agent_proposals WHERE id=?", (str(key),)
            ).fetchone()
            if row:
                previous = json.loads(row["changes_json"])
                if any(previous.get(field) != value for field, value in data.items()):
                    raise WorkspaceError(
                        409,
                        "TIMELINE_PROPOSAL_EXISTS",
                        "Este turno já tem outra proposta. Envie um novo pedido.",
                    )
                return {
                    "proposalId": str(key),
                    "expectedRevision": approval.expectedRevision,
                    "status": row["status"],
                }
            project, _, state, _ = self._selection(conn, approval)
            _apply(conn, state, payload.operations)
            conn.execute(
                """INSERT INTO agent_proposals(id,project_id,source,action,status,changes_json,description,created_at)
                   VALUES (?,?,'codex','timeline.edit','APPROVED',?,'Edição do clipe autorizado',?)""",
                (str(key), project["id"], json.dumps(data), utc_now()),
            )
            return {
                "proposalId": str(key),
                "expectedRevision": approval.expectedRevision,
                "status": "APPROVED",
            }

    def _execute(
        self, key: UUID, approval: TimelineApproval, payload: TimelineApplyInput
    ) -> dict:
        if (
            payload.proposalId != key
            or payload.expectedRevision != approval.expectedRevision
        ):
            raise WorkspaceError(
                403,
                "TIMELINE_EDIT_OUT_OF_SCOPE",
                "A proposta precisa corresponder à revisão autorizada.",
            )
        with self.database.transaction(write=True) as conn:
            row = conn.execute(
                "SELECT * FROM agent_proposals WHERE id=? AND project_id=? AND action='timeline.edit'",
                (str(key), str(approval.projectId)),
            ).fetchone()
            data = json.loads(row["changes_json"]) if row else {}
            if data.get("scope") != approval.model_dump(mode="json"):
                raise WorkspaceError(
                    404,
                    "TIMELINE_PROPOSAL_NOT_FOUND",
                    "Proponha a mudança antes de aplicar.",
                )
            if row["status"] == "EXECUTED":
                return data["result"]
            project, timeline, state, clip = self._selection(conn, approval)
            edit = TimelineProposalInput(
                authorizationId=key, operations=data["operations"]
            )
            clips = _apply(conn, state, edit.operations)
            now = utc_now()
            saved = apply_revision(conn, project, timeline, state, clips, "codex", now)
            data["result"] = {
                "timelineId": timeline["id"],
                "projectId": project["id"],
                "clipId": clip["id"],
                "revision": saved["revision"],
                "previousRevision": state["revision"],
            }
            conn.execute(
                """UPDATE agent_proposals SET status='EXECUTED',changes_json=?,reviewed_at=?,reviewed_by='local'
                   WHERE id=?""",
                (json.dumps(data), now, str(key)),
            )
            return data["result"]
