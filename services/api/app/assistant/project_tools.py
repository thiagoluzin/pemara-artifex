from __future__ import annotations

import json
from dataclasses import dataclass
from threading import Lock
from typing import Annotated
from uuid import UUID

from pydantic import UUID4, Field, StringConstraints, model_validator

from app.generation.contracts import (
    AuthorizationInput,
    LocalGeneration,
    StrictModel,
    UserApproval,
)
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import audit, require_active, require_project
from app.timeline.assistant import TimelineAgent
from app.timeline.contracts import TimelineApproval
from app.workspace.errors import WorkspaceError


class DraftApproval(StrictModel):
    projectId: UUID4
    userApproval: UserApproval
    sceneId: UUID4 | None = None
    takeId: UUID4 | None = None

    @model_validator(mode="after")
    def specific_target(self) -> DraftApproval:
        if (self.sceneId is None) == (self.takeId is None):
            raise ValueError(
                "Selecione uma cena para um plano ou um take para revisão."
            )
        return self


class SceneListInput(AuthorizationInput):
    offset: Annotated[int, Field(strict=True, ge=0, le=1000000)] = 0
    sceneId: UUID4 | None = None


class DraftInput(AuthorizationInput):
    title: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    direction: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class ShotInput(DraftInput):
    sceneId: UUID4


class RevisionInput(DraftInput):
    takeId: UUID4


PROJECT_TOOLS = {
    "artifex_list_projects": (
        AuthorizationInput,
        "Lista o único projeto autorizado neste turno, sem caminhos locais.",
    ),
    "artifex_get_project": (
        AuthorizationInput,
        "Resume o projeto autorizado neste turno.",
    ),
    "artifex_list_scenes": (
        SceneListInput,
        "Lista cenas do projeto. Com sceneId, consulta o plano de câmera e lista os takes e suas versões mais recentes. Use nextOffset para continuar.",
    ),
    "artifex_get_assets": (
        AuthorizationInput,
        "Lista metadados das referências ou do clipe selecionados pelo usuário. Os dados incluem somente IDs, tipos e hashes.",
    ),
    "artifex_propose_shot": (
        ShotInput,
        "Registra um rascunho de plano para uma cena, em um turno de proposta autorizado.",
    ),
    "artifex_propose_revision": (
        RevisionInput,
        "Registra um rascunho de revisão de um take, em um turno de proposta autorizado.",
    ),
}


@dataclass(frozen=True)
class ProjectScope:
    key: UUID
    project_id: UUID
    generation: LocalGeneration | None
    edit: TimelineApproval | None
    draft: DraftApproval | None


class ProjectTools:
    def __init__(self, database: Database):
        self.database = database
        self._active: ProjectScope | None = None
        self._lock = Lock()

    def prepare(self, approval: DraftApproval) -> None:
        with self.database.transaction() as conn:
            project_id = str(approval.projectId)
            require_active(require_project(conn, project_id))
            if approval.sceneId:
                _scene(conn, project_id, str(approval.sceneId))
            else:
                _take(conn, project_id, str(approval.takeId))

    def list_drafts(self, project_id: UUID) -> dict:
        with self.database.transaction() as conn:
            require_project(conn, str(project_id))
            rows = conn.execute(
                """SELECT * FROM agent_proposals WHERE project_id=? AND source='codex'
                   AND action IN ('shot.draft','take.draft') ORDER BY created_at DESC,id DESC LIMIT 20""",
                (str(project_id),),
            )
            return {"items": [_draft_view(row) for row in rows]}

    def activate(self, scope: ProjectScope) -> None:
        with self._lock:
            self._active = scope

    def close(self, key: UUID) -> None:
        with self._lock:
            if self._active and self._active.key == key:
                self._active = None

    def tool(self, name: str, payload: AuthorizationInput) -> dict:
        with self._lock:
            scope = self._active
            if scope is None or scope.key != payload.authorizationId:
                raise WorkspaceError(
                    403,
                    "PROJECT_SCOPE_REQUIRED",
                    "Selecione um projeto no ARTIFEX para este pedido.",
                )
            if isinstance(payload, DraftInput):
                if scope.draft is None:
                    raise WorkspaceError(
                        403,
                        "DRAFT_APPROVAL_REQUIRED",
                        "Autorize um rascunho na aba Continuação e edição.",
                    )
                return self._draft(name, scope, scope.draft, payload)
            project_id = str(scope.project_id)
            with self.database.transaction() as conn:
                project = require_project(conn, project_id)
                require_active(project)
                if isinstance(payload, SceneListInput):
                    return _scenes(conn, project_id, payload)
                if name == "artifex_get_assets":
                    ids = _selected_assets(conn, scope)
                    if not ids:
                        return {"items": []}
                    slots = ",".join("?" for _ in ids)
                    items = conn.execute(
                        f"SELECT id,kind,sha256 FROM assets WHERE project_id=? AND id IN ({slots})",
                        [project_id, *ids],
                    )
                    return {"items": [dict(item) for item in items]}
                summary = {
                    "projectId": project_id,
                    "name": project["name"],
                    "kind": project["kind"],
                    "archived": False,
                }
                return (
                    {"items": [summary], "nextOffset": None}
                    if name == "artifex_list_projects"
                    else summary
                )

    def _draft(
        self,
        name: str,
        scope: ProjectScope,
        approval: DraftApproval,
        payload: ShotInput | RevisionInput,
    ) -> dict:
        project_id = str(scope.project_id)
        key = str(scope.key)
        target_id, authorized = (
            (payload.sceneId, approval.sceneId)
            if isinstance(payload, ShotInput)
            else (payload.takeId, approval.takeId)
        )
        if target_id != authorized:
            raise WorkspaceError(
                403, "DRAFT_OUT_OF_SCOPE", "O rascunho precisa usar o alvo autorizado."
            )
        action = "shot.draft" if isinstance(payload, ShotInput) else "take.draft"
        data = payload.model_dump(mode="json", exclude={"authorizationId"})
        with self.database.transaction(write=True) as conn:
            require_active(require_project(conn, project_id))
            if isinstance(payload, ShotInput):
                target = _scene(conn, project_id, str(payload.sceneId))
            else:
                target = _take(conn, project_id, str(payload.takeId))
            previous = conn.execute(
                "SELECT * FROM agent_proposals WHERE id=?", (key,)
            ).fetchone()
            if previous:
                if (
                    previous["project_id"] != project_id
                    or previous["action"] != action
                    or json.loads(previous["changes_json"]) != data
                ):
                    raise WorkspaceError(
                        409,
                        "DRAFT_ALREADY_EXISTS",
                        "Este pedido já tem outra proposta.",
                    )
                return _draft_view(previous)
            now = utc_now()
            conn.execute(
                """INSERT INTO agent_proposals(id,project_id,source,action,status,changes_json,description,created_at)
                   VALUES (?,?,'codex',?,'PENDING',?,?,?)""",
                (key, project_id, action, json.dumps(data), payload.title, now),
            )
            audit(
                conn,
                project_id,
                "codex.draft_created",
                None,
                key,
                {"tool": name, "targetId": target["id"], "authorizationId": key},
                now,
            )
            return _draft_view(
                conn.execute(
                    "SELECT * FROM agent_proposals WHERE id=?", (key,)
                ).fetchone()
            )


_ACTIVE_SCENE = """s.project_id=? AND s.archived_at IS NULL AND (s.episode_id IS NULL OR
    EXISTS (SELECT 1 FROM episodes e WHERE e.id=s.episode_id AND e.archived_at IS NULL))"""
_PAGE = 25


def _scene(conn, project_id: str, scene_id: str):
    row = conn.execute(
        f"SELECT s.id,s.title,s.camera_plan_json FROM scenes s WHERE s.id=? AND {_ACTIVE_SCENE}",
        (scene_id, project_id),
    ).fetchone()
    if row is None:
        raise WorkspaceError(
            404, "SCENE_NOT_FOUND", "Cena ativa não encontrada neste projeto."
        )
    return row


def _take(conn, project_id: str, take_id: str):
    row = conn.execute(
        f"SELECT t.id FROM takes t JOIN scenes s ON s.id=t.scene_id WHERE t.id=? AND t.archived_at IS NULL AND {_ACTIVE_SCENE}",
        (take_id, project_id),
    ).fetchone()
    if row is None:
        raise WorkspaceError(
            404, "TAKE_NOT_FOUND", "Take ativo não encontrado neste projeto."
        )
    return row


def _scenes(conn, project_id: str, payload: SceneListInput) -> dict:
    if payload.sceneId:
        scene = _scene(conn, project_id, str(payload.sceneId))
        rows = conn.execute(
            """SELECT id,title,revision FROM takes WHERE scene_id=? AND archived_at IS NULL
               ORDER BY position,id LIMIT ? OFFSET ?""",
            (scene["id"], _PAGE + 1, payload.offset),
        ).fetchall()
        items = []
        for row in rows[:_PAGE]:
            versions = conn.execute(
                """SELECT id,asset_id AS assetId,human_review_status AS review
                   FROM take_versions WHERE take_id=? ORDER BY created_at DESC,id DESC LIMIT 5""",
                (row["id"],),
            )
            items.append(
                dict(row) | {"versions": [dict(version) for version in versions]}
            )
        plan = scene["camera_plan_json"]
        return {
            "scene": {
                "id": scene["id"], "title": scene["title"],
                "cameraPlan": json.loads(plan) if plan is not None else None,
            },
            "items": items,
            "nextOffset": _next_offset(payload, rows),
        }
    rows = conn.execute(
        f"""SELECT s.id,s.title,s.episode_id AS episodeId FROM scenes s WHERE {_ACTIVE_SCENE}
            ORDER BY s.episode_id,s.position,s.id LIMIT ? OFFSET ?""",
        (project_id, _PAGE + 1, payload.offset),
    ).fetchall()
    return {
        "items": [dict(row) for row in rows[:_PAGE]],
        "nextOffset": _next_offset(payload, rows),
    }


def _next_offset(payload: SceneListInput, rows: list) -> int | None:
    return payload.offset + _PAGE if len(rows) > _PAGE else None


def _selected_assets(conn, scope: ProjectScope) -> set[str]:
    if scope.edit:
        _, _, _, clip = TimelineAgent._selection(conn, scope.edit)
        return {clip["assetId"]}
    if scope.generation is None:
        return set()
    fields = scope.generation.model_dump(mode="json")
    ids = set(fields.get("referenceAssetIds", []))
    for key in (
        "sourceAssetId",
        "maskAssetId",
        "firstFrameAssetId",
        "lastFrameAssetId",
        "candidateAssetId",
    ):
        if fields.get(key):
            ids.add(fields[key])
    if guide := fields.get("guide"):
        ids.add(guide["assetId"])
    return ids


def _draft_view(row) -> dict:
    return {
        "proposalId": row["id"],
        "projectId": row["project_id"],
        "action": row["action"],
        "status": row["status"],
        "createdAt": row["created_at"],
        **json.loads(row["changes_json"]),
    }
