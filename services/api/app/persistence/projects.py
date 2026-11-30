from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from typing import Literal
from uuid import uuid4

from app.workspace.contracts import (
    ChildPatch,
    EpisodeCreate,
    ProjectCreate,
    ProjectPatch,
    SceneCreate,
    ScenePatch,
    TakeCreate,
    VersionedMutation,
)
from app.workspace.errors import WorkspaceError

from .database import Database, utc_now
from .workspace_queries import (
    audit,
    decode_cursor,
    encode_cursor,
    fingerprint,
    replay,
    require_active,
    require_project,
    require_revision,
    revise_project,
    row_dict,
    save_receipt,
    search_key,
)

ChildTable = Literal["episodes", "scenes", "takes"]
PROJECT_FIELDS = {
    "id": "id",
    "name": "name",
    "kind": "kind",
    "aspectRatio": "aspect_ratio",
    "summary": "summary",
    "revision": "revision",
    "defaultStyleProfileId": "default_style_profile_id",
    "createdAt": "created_at",
    "updatedAt": "updated_at",
    "archivedAt": "archived_at",
}
OUTLINE_FIELDS = {
    "id": "id",
    "title": "title",
    "position": "position",
    "createdAt": "created_at",
    "archivedAt": "archived_at",
}
CHILD_FIELDS = {
    "episodes": OUTLINE_FIELDS | {"projectId": "project_id", "number": "number"},
    "scenes": OUTLINE_FIELDS
    | {
        "projectId": "project_id",
        "episodeId": "episode_id",
        "direction": "direction",
        "durationSeconds": "duration_seconds",
    },
    "takes": OUTLINE_FIELDS
    | {"sceneId": "scene_id", "direction": "direction", "revision": "revision"},
}


def project_view(row: sqlite3.Row) -> dict:
    return row_dict(row, PROJECT_FIELDS) | {
        "schemaVersion": "1.0",
        "humanApprovalRequired": True,
        "archivedOnDisk": row["archive_id"] is not None and row["archived_at"] is not None,
        "storageOperation": (row["storage_phase"] or "").partition("_")[0] or None,
    }


def child_view(table: ChildTable, row: sqlite3.Row) -> dict:
    view = row_dict(row, CHILD_FIELDS[table])
    if table == "scenes":
        plan = row["camera_plan_json"]
        view["cameraPlan"] = json.loads(plan) if plan is not None else None
    return view


QUICK_COLLECTION = "85fd6632-ee44-44d0-870f-f108521de184"


def ensure_quick_collection(database: Database):
    now = utc_now()
    with database.transaction(write=True) as conn:
        conn.execute("""INSERT INTO projects(id,name,kind,aspect_ratio,summary,created_at,updated_at)
                     VALUES (?, 'Criações avulsas', 'mixed', '16:9', '', ?, ?) ON CONFLICT(id) DO NOTHING""",
                     (QUICK_COLLECTION, now, now))


class Projects:
    def __init__(self, database: Database):
        self.database = database

    def list(self, search: str, status: str, cursor: str | None, limit: int) -> dict:
        conditions = ["p.id<>?"]
        params = [QUICK_COLLECTION]
        if status == "active":
            conditions.append("p.archived_at IS NULL")
        elif status == "archived":
            conditions.append("p.archived_at IS NOT NULL")
        if search.strip():
            conditions.append("instr(search_key(p.name || ' ' || p.summary), ?) > 0")
            params.append(search_key(search.strip()))
        if cursor:
            conditions.append("(p.updated_at, p.id) < (?, ?)")
            params.extend(decode_cursor(cursor))
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with self.database.transaction() as conn:
            conn.create_function("search_key", 1, search_key, deterministic=True)
            rows = conn.execute(
                """SELECT p.*, (SELECT count(*) FROM scenes AS s LEFT JOIN episodes AS e ON e.id=s.episode_id
                   WHERE s.project_id=p.id AND s.archived_at IS NULL AND e.archived_at IS NULL) AS scene_count,
                   (SELECT a.id FROM assets AS a
                    WHERE a.project_id=p.id AND a.kind IN ('video', 'image')
                      AND a.archived_at IS NULL
                      AND COALESCE(json_extract(a.origin_json,'$.type'), '') != 'imago_mask'
                    ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS cover_asset_id
                   FROM projects AS p"""
                + where
                + " ORDER BY p.updated_at DESC, p.id DESC LIMIT ?",
                (*params, limit + 1),
            ).fetchall()
        last = rows[limit - 1] if len(rows) > limit else None
        return {
            "items": [
                {
                    "project": (project := project_view(row)),
                    "sceneCount": row["scene_count"],
                    "coverUrl": f"/v1/assets/{row['cover_asset_id']}/thumbnail"
                    if row["cover_asset_id"] and not project["archivedOnDisk"]
                    else None,
                }
                for row in rows[:limit]
            ],
            "nextCursor": encode_cursor(last["updated_at"], last["id"])
            if last
            else None,
        }

    def get(self, project_id: str) -> dict:
        with self.database.transaction() as conn:
            return project_detail(conn, require_project(conn, project_id))

    def history(self, project_id: str, before: int | None, limit: int) -> dict:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            rows = history_rows(conn, project_id, before, limit + 1)
        return {
            "items": rows[:limit],
            "nextBeforeRevision": rows[limit - 1]["revision"]
            if len(rows) > limit
            else None,
        }

    def create(self, payload: ProjectCreate) -> dict:
        request_id = str(payload.requestId)
        digest = fingerprint("project.create", "", _input(payload))
        with self.database.transaction(write=True) as conn:
            original = replay(conn, request_id, digest)
            if original:
                return original
            project_id = str(uuid4())
            now = utc_now()
            conn.execute(
                "INSERT INTO projects (id, name, kind, aspect_ratio, summary, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    payload.name,
                    payload.kind,
                    payload.aspectRatio,
                    payload.summary,
                    now,
                    now,
                ),
            )
            result = project_view(require_project(conn, project_id))
            audit(
                conn,
                project_id,
                "project.created",
                1,
                project_id,
                {"after": result},
                now,
            )
            return save_receipt(conn, request_id, digest, result, now)

    def patch(self, project_id: str, payload: ProjectPatch) -> dict:
        if project_id == QUICK_COLLECTION:
            raise WorkspaceError(409, "QUICK_COLLECTION_MANAGED", "A galeria avulsa é mantida pelo ARTIFEX.")
        def apply(conn: sqlite3.Connection, project: sqlite3.Row, now: str) -> dict:
            require_active(project)
            return apply_project_patch(conn, project, payload, now)

        return self._mutate(project_id, "project.patch", project_id, payload, apply)

    def add_episode(self, project_id: str, payload: EpisodeCreate) -> dict:
        def apply(conn: sqlite3.Connection, project: sqlite3.Row, now: str) -> dict:
            maximum = conn.execute(
                "SELECT COALESCE(max(number),0) FROM episodes WHERE project_id=?",
                (project_id,),
            ).fetchone()[0]
            number = maximum + 1 if payload.number is None else payload.number
            if (
                payload.number is not None
                and conn.execute(
                    "SELECT 1 FROM episodes WHERE project_id=? AND number=?",
                    (project_id, number),
                ).fetchone()
            ):
                raise WorkspaceError(
                    409,
                    "EPISODE_NUMBER_CONFLICT",
                    "Esse número de episódio já existe neste projeto.",
                )
            return _add_child(
                conn,
                project,
                "episodes",
                {"project_id": project_id, "number": number, "title": payload.title},
                now,
            )

        return self._mutate(project_id, "episode.create", "", payload, apply)

    def add_scene(self, project_id: str, payload: SceneCreate) -> dict:
        episode_id = str(payload.episodeId) if payload.episodeId else None

        def apply(conn: sqlite3.Connection, project: sqlite3.Row, now: str) -> dict:
            if episode_id:
                require_active(_require_child(conn, project_id, "episodes", episode_id))
            return _add_child(
                conn,
                project,
                "scenes",
                {
                    "project_id": project_id,
                    "episode_id": episode_id,
                    "title": payload.title,
                    "direction": payload.direction,
                    "duration_seconds": payload.durationSeconds,
                },
                now,
            )

        return self._mutate(project_id, "scene.create", "", payload, apply)

    def add_take(self, project_id: str, scene_id: str, payload: TakeCreate) -> dict:
        def apply(conn: sqlite3.Connection, project: sqlite3.Row, now: str) -> dict:
            scene = _require_child(conn, project_id, "scenes", scene_id)
            require_active(scene)
            _require_unarchived_parent(conn, project_id, "scenes", scene)
            return _add_child(
                conn,
                project,
                "takes",
                {
                    "scene_id": scene_id,
                    "title": payload.title,
                    "direction": payload.direction,
                },
                now,
            )

        return self._mutate(project_id, "take.create", scene_id, payload, apply)

    def patch_child(
        self, project_id: str, table: ChildTable, identifier: str, payload: ChildPatch
    ) -> dict:
        def apply(conn: sqlite3.Connection, project: sqlite3.Row, now: str) -> dict:
            current = _require_child(conn, project_id, table, identifier)
            _require_unarchived_parent(conn, project_id, table, current)
            if payload.archived is not False:
                require_active(current)
            fields = CHILD_FIELDS[table]
            changes = {"before": child_view(table, current)}
            updates = _changes(payload, fields, current, now)
            if isinstance(payload, ScenePatch) and payload.cameraPlan is not None:
                updates["camera_plan_json"] = payload.cameraPlan.model_dump_json()
            if payload.position is not None:
                updates.pop("position")
                changes["positions"] = _reorder(conn, table, current, payload.position)
            if table == "takes":
                updates["revision"] = current["revision"] + 1
            _update(conn, table, identifier, updates)
            changes["after"] = child_view(
                table, _require_child(conn, project_id, table, identifier)
            )
            return revise_project(
                conn, project, f"{table[:-1]}.updated", identifier, changes, now
            )

        return self._mutate(project_id, f"{table}.patch", identifier, payload, apply)

    def _mutate(
        self,
        project_id: str,
        operation: str,
        target: str,
        payload: VersionedMutation,
        apply: Callable[[sqlite3.Connection, sqlite3.Row, str], dict],
    ) -> dict:
        request_id = str(payload.requestId)
        digest = fingerprint(operation, f"{project_id}/{target}", _input(payload))
        with self.database.transaction(write=True) as conn:
            original = replay(conn, request_id, digest)
            if original:
                return original
            project = require_project(conn, project_id)
            require_revision(project, payload.expectedRevision)
            if operation != "project.patch":
                require_active(project)
            now = utc_now()
            result = apply(conn, project, now)
            return save_receipt(conn, request_id, digest, result, now)


def project_detail(conn: sqlite3.Connection, project: sqlite3.Row) -> dict:
    project_id = project["id"]
    queries = {
        "episodes": "SELECT * FROM episodes WHERE project_id=? ORDER BY position, id",
        "scenes": "SELECT * FROM scenes WHERE project_id=? ORDER BY episode_id, position, id",
        "takes": "SELECT t.* FROM takes AS t JOIN scenes AS s ON s.id=t.scene_id WHERE s.project_id=? ORDER BY t.scene_id, t.position, t.id",
    }
    return {"project": project_view(project)} | {
        table: [
            child_view(table, row)
            for row in conn.execute(query, (project_id,))
        ]
        for table, query in queries.items()
    }


def apply_project_patch(
    conn: sqlite3.Connection, project: sqlite3.Row, payload: ProjectPatch, now: str,
    *, changes: dict | None = None,
) -> dict:
    identifier = project["id"]
    updates = _changes(payload, PROJECT_FIELDS, project, now)
    _update(conn, "projects", identifier, updates | (changes or {}))
    return revise_project(
        conn, project, "project.updated", identifier,
        {
            "before": project_view(project),
            "after": project_view(require_project(conn, identifier))
            | {"revision": project["revision"] + 1, "updatedAt": now},
        }, now,
    )


def history_rows(
    conn: sqlite3.Connection,
    project_id: str,
    before: int | None = None,
    limit: int = -1,
) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM audit_events WHERE project_id = ? AND revision IS NOT NULL AND (? IS NULL OR revision < ?) ORDER BY revision DESC LIMIT ?",
        (project_id, before, before, limit),
    )
    return [
        {
            "action": row["action"],
            "revision": row["revision"],
            "createdAt": row["created_at"],
            **json.loads(row["metadata_json"]),
        }
        for row in rows
    ]


def _input(payload: ProjectCreate | VersionedMutation) -> dict:
    return payload.model_dump(mode="json", exclude={"requestId"}, exclude_none=True)


def _changes(
    payload: ProjectPatch | ChildPatch,
    columns: dict[str, str],
    current: sqlite3.Row,
    now: str,
) -> dict:
    changes = payload.model_dump(
        exclude={"requestId", "expectedRevision", "archived", "cameraPlan"}, exclude_none=True
    )
    updates = {columns[name]: value for name, value in changes.items()}
    if payload.archived is not None:
        updates["archived_at"] = (
            (current["archived_at"] or now) if payload.archived else None
        )
    return updates


def _update(
    conn: sqlite3.Connection, table: str, identifier: str, updates: dict
) -> None:
    if updates:
        assignments = ", ".join(f"{column}=?" for column in updates)
        conn.execute(
            f"UPDATE {table} SET {assignments} WHERE id=?",
            (*updates.values(), identifier),
        )


def _require_child(
    conn: sqlite3.Connection, project_id: str, table: ChildTable, identifier: str
) -> sqlite3.Row:
    if table == "takes":
        row = conn.execute(
            "SELECT t.* FROM takes AS t JOIN scenes AS s ON s.id=t.scene_id WHERE s.project_id=? AND t.id=?",
            (project_id, identifier),
        ).fetchone()
    else:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE project_id=? AND id=?",
            (project_id, identifier),
        ).fetchone()
    if row is None:
        raise WorkspaceError(
            404, "ITEM_NOT_FOUND", "Item não encontrado neste projeto."
        )
    return row


def _require_unarchived_parent(
    conn: sqlite3.Connection, project_id: str, table: ChildTable, row: sqlite3.Row
) -> None:
    if table == "takes":
        row = _require_child(conn, project_id, "scenes", row["scene_id"])
        require_active(row)
        table = "scenes"
    if table == "scenes" and row["episode_id"] is not None:
        require_active(_require_child(conn, project_id, "episodes", row["episode_id"]))


def _sibling_scope(table: ChildTable, parent: sqlite3.Row | dict) -> tuple[str, tuple]:
    if table == "takes":
        return "scene_id=?", (parent["scene_id"],)
    if table == "scenes":
        return "project_id=? AND episode_id IS ?", (
            parent["project_id"],
            parent["episode_id"],
        )
    return "project_id=?", (parent["project_id"],)


def _add_child(
    conn: sqlite3.Connection,
    project: sqlite3.Row,
    table: ChildTable,
    values: dict,
    now: str,
) -> dict:
    where, params = _sibling_scope(table, values)
    position = conn.execute(
        f"SELECT COALESCE(max(position), -1)+1 FROM {table} WHERE {where}", params
    ).fetchone()[0]
    identifier = str(uuid4())
    values = {**values, "id": identifier, "position": position, "created_at": now}
    conn.execute(
        f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' for _ in values)})",
        tuple(values.values()),
    )
    row = _require_child(conn, project["id"], table, identifier)
    return revise_project(
        conn,
        project,
        f"{table[:-1]}.created",
        identifier,
        {"after": child_view(table, row)},
        now,
    )


def _reorder(
    conn: sqlite3.Connection, table: ChildTable, current: sqlite3.Row, position: int
) -> list[dict]:
    where, params = _sibling_scope(table, current)
    siblings = conn.execute(
        f"SELECT id, position FROM {table} WHERE {where} ORDER BY position, id", params
    ).fetchall()
    if position >= len(siblings):
        raise WorkspaceError(
            422, "POSITION_OUT_OF_RANGE", "A posição está fora da ordem deste conjunto."
        )
    ordered = [row for row in siblings if row["id"] != current["id"]]
    ordered.insert(position, current)
    changes = [
        {"id": row["id"], "before": row["position"], "after": new}
        for new, row in enumerate(ordered)
        if new != row["position"]
    ]
    conn.executemany(
        f"UPDATE {table} SET position=? WHERE id=?",
        [(item["after"], item["id"]) for item in changes],
    )
    return changes
