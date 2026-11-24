from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from uuid import uuid4

from app.persistence.assets import asset_view, require_asset
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    fingerprint,
    replay,
    require_active,
    require_project,
    revise_project,
    save_receipt,
)
from app.workspace.errors import WorkspaceError

from .contracts import (
    FPS,
    MAX_CLIPS,
    MAX_FRAMES,
    AddClip,
    CreateTimeline,
    EditTimeline,
    MoveClip,
    Operation,
    RemoveClip,
    RestoreTimeline,
    SetVolume,
    TrimClip,
)

TRACKS = (("video", "Vídeo"), ("voice", "Voz"), ("music", "Música"), ("sfx", "Efeitos"))


def project_asset(
    conn: sqlite3.Connection, project_id: str, asset_id: str
) -> sqlite3.Row:
    row = require_asset(conn, asset_id)
    if row["project_id"] != project_id:
        raise WorkspaceError(
            404, "ASSET_NOT_FOUND", "Mídia não encontrada neste projeto."
        )
    return row


def timeline_row(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM timelines WHERE project_id=? ORDER BY created_at,id LIMIT 1",
        (project_id,),
    ).fetchone()


def require_timeline(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = timeline_row(conn, project_id)
    if row is None:
        raise WorkspaceError(
            404, "TIMELINE_NOT_FOUND", "Crie a montagem do projeto primeiro."
        )
    return row


def require_timeline_revision(row: sqlite3.Row, expected: int) -> None:
    if row["revision"] != expected:
        raise WorkspaceError(
            409,
            "TIMELINE_REVISION_CONFLICT",
            "A montagem mudou. Abra a revisão atual e confira o trecho novamente.",
            currentRevision=row["revision"],
        )


def snapshot(conn: sqlite3.Connection, timeline: sqlite3.Row) -> dict:
    tracks = [
        {"id": row["id"], "kind": row["kind"], "name": row["name"]}
        for row in conn.execute(
            "SELECT * FROM tracks WHERE timeline_id=? ORDER BY position,id",
            (timeline["id"],),
        )
    ]
    clips = []
    for row in conn.execute(
        """SELECT c.* FROM clips c JOIN tracks t ON t.id=c.track_id
           WHERE t.timeline_id=? ORDER BY c.timeline_start_frames,c.id""",
        (timeline["id"],),
    ):
        clips.append(
            {
                "id": row["id"],
                "trackId": row["track_id"],
                "assetId": row["asset_id"],
                "takeVersionId": row["take_version_id"],
                "startFrame": row["timeline_start_frames"],
                "sourceInFrame": row["source_start_frames"],
                "sourceOutFrame": row["source_end_frames"],
                "volume": row["volume"],
            }
        )
    return {
        "id": timeline["id"],
        "projectId": timeline["project_id"],
        "width": timeline["width"],
        "height": timeline["height"],
        "fps": timeline["fps_numerator"] / timeline["fps_denominator"],
        "revision": timeline["revision"],
        "tracks": tracks,
        "clips": clips,
        "durationFrames": max((end_frame(clip) for clip in clips), default=0),
    }


def end_frame(clip: dict) -> int:
    return clip["startFrame"] + clip["sourceOutFrame"] - clip["sourceInFrame"]


def read_revision(
    conn: sqlite3.Connection, timeline: sqlite3.Row, revision: int
) -> dict:
    row = conn.execute(
        "SELECT snapshot_json FROM timeline_revisions WHERE timeline_id=? AND revision=?",
        (timeline["id"], revision),
    ).fetchone()
    if row:
        return json.loads(row["snapshot_json"])
    if revision == timeline["revision"]:
        return snapshot(conn, timeline)
    raise WorkspaceError(404, "TIMELINE_REVISION_NOT_FOUND", "Revisão não encontrada.")


def keep_revision(conn: sqlite3.Connection, state: dict, source: str, now: str) -> None:
    conn.execute(
        "INSERT INTO timeline_revisions VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",
        (
            state["id"],
            state["revision"],
            source,
            json.dumps(state, ensure_ascii=False),
            now,
        ),
    )


def _view(conn: sqlite3.Connection, state: dict) -> dict:
    return {
        **state,
        "assets": [
            asset_view(project_asset(conn, state["projectId"], identifier))
            for identifier in dict.fromkeys(clip["assetId"] for clip in state["clips"])
        ],
    }


def _clip(clips: dict[str, dict], clip_id: str) -> dict:
    if clip_id not in clips:
        raise WorkspaceError(
            404, "CLIP_NOT_FOUND", "Clipe não encontrado nesta montagem."
        )
    return clips[clip_id]


def _apply(
    conn: sqlite3.Connection, state: dict, operations: list[Operation]
) -> list[dict]:
    project_id = state["projectId"]
    clips = {clip["id"]: clip.copy() for clip in state["clips"]}
    for op in operations:
        if isinstance(op, AddClip):
            asset_id = str(op.assetId)
            if op.takeVersionId:
                version = conn.execute(
                    "SELECT asset_id,human_review_status FROM take_versions WHERE id=?",
                    (str(op.takeVersionId),),
                ).fetchone()
                if (
                    not version
                    or version["asset_id"] != asset_id
                    or version["human_review_status"] != "APPROVED"
                ):
                    raise WorkspaceError(
                        409,
                        "TAKE_VERSION_NOT_APPROVED",
                        "Selecione uma versão aprovada deste take.",
                    )
            identifier = str(uuid4())
            clips[identifier] = {
                "id": identifier,
                "assetId": asset_id,
                "takeVersionId": str(op.takeVersionId) if op.takeVersionId else None,
                "trackId": str(op.trackId),
                "startFrame": op.startFrame,
                "sourceInFrame": op.sourceInFrame,
                "sourceOutFrame": op.sourceOutFrame,
                "volume": 1.0,
            }
            continue
        identifier = str(op.clipId)
        clip = _clip(clips, identifier)
        if isinstance(op, RemoveClip):
            del clips[identifier]
        elif isinstance(op, MoveClip):
            clip["startFrame"] = op.startFrame
            if op.trackId:
                clip["trackId"] = str(op.trackId)
        elif isinstance(op, TrimClip):
            clip.update(
                sourceInFrame=op.sourceInFrame, sourceOutFrame=op.sourceOutFrame
            )
        elif isinstance(op, SetVolume):
            clip["volume"] = op.volume

    if len(clips) > MAX_CLIPS:
        raise WorkspaceError(
            422,
            "TIMELINE_CLIP_LIMIT",
            f"Esta montagem comporta até {MAX_CLIPS} clipes.",
        )
    track_kinds = {track["id"]: track["kind"] for track in state["tracks"]}
    ends: dict[str, int] = defaultdict(int)
    ordered = sorted(clips.values(), key=lambda clip: (clip["startFrame"], clip["id"]))
    for clip in ordered:
        kind = track_kinds.get(clip["trackId"])
        asset = project_asset(conn, project_id, clip["assetId"])
        allowed = ("image", "video") if kind == "video" else ("audio",)
        if kind not in dict(TRACKS) or asset["kind"] not in allowed:
            raise WorkspaceError(
                422,
                "CLIP_TRACK_MISMATCH",
                "A mídia precisa ser compatível com a faixa.",
            )
        out = clip["sourceOutFrame"]
        duration = json.loads(asset["metadata_json"]).get("durationSeconds")
        if (
            out <= clip["sourceInFrame"]
            or end_frame(clip) > MAX_FRAMES
            or (duration is not None and out > int(duration * state["fps"] + 0.001))
        ):
            raise WorkspaceError(
                422,
                "CLIP_RANGE_INVALID",
                "Confira o intervalo do clipe e a duração da mídia.",
            )
        if clip["startFrame"] < ends[clip["trackId"]]:
            raise WorkspaceError(
                409,
                "CLIP_OVERLAP",
                "Os clipes da mesma faixa precisam ficar em intervalos distintos.",
            )
        ends[clip["trackId"]] = end_frame(clip)
    return ordered


def apply_revision(
    conn: sqlite3.Connection,
    project: sqlite3.Row,
    timeline: sqlite3.Row,
    prior: dict,
    clips: list[dict],
    source: str,
    now: str,
    *,
    source_revision: int | None = None,
) -> dict:
    keep_revision(conn, prior, "manual", now)
    revision = timeline["revision"] + 1
    conn.execute(
        "DELETE FROM clips WHERE track_id IN (SELECT id FROM tracks WHERE timeline_id=?)",
        (timeline["id"],),
    )
    conn.executemany(
        """INSERT INTO clips(id,track_id,asset_id,source_start_frames,source_end_frames,
           timeline_start_frames,volume,revision,take_version_id)
           VALUES (:id,:trackId,:assetId,:sourceInFrame,:sourceOutFrame,:startFrame,:volume,:revision,:takeVersionId)""",
        [{**clip, "revision": revision} for clip in clips],
    )
    conn.execute(
        "UPDATE timelines SET revision=? WHERE id=?", (revision, timeline["id"])
    )
    result = {
        **prior,
        "revision": revision,
        "clips": clips,
        "durationFrames": max((end_frame(clip) for clip in clips), default=0),
    }
    keep_revision(conn, result, source, now)
    revise_project(
        conn,
        project,
        "timeline.revised",
        timeline["id"],
        {
            "revision": revision,
            "previousRevision": prior["revision"],
            "source": source,
            **(
                {"restoredRevision": source_revision}
                if source_revision is not None
                else {}
            ),
        },
        now,
    )
    return result


class Timelines:
    def __init__(self, database: Database):
        self.database = database

    def get(self, project_id: str, revision: int | None) -> dict:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            timeline = timeline_row(conn, project_id)
            if not timeline and revision is None:
                return {"timeline": None, "currentRevision": None, "history": []}
            if not timeline:
                raise WorkspaceError(
                    404, "TIMELINE_NOT_FOUND", "Montagem não encontrada."
                )
            current = timeline["revision"]
            revisions = conn.execute(
                """SELECT revision,source,created_at FROM timeline_revisions
                   WHERE timeline_id=? ORDER BY revision DESC LIMIT 100""",
                (timeline["id"],),
            )
            return {
                "timeline": _view(
                    conn,
                    read_revision(
                        conn, timeline, current if revision is None else revision
                    ),
                ),
                "currentRevision": current,
                "history": [
                    {
                        "revision": row["revision"],
                        "source": row["source"],
                        "createdAt": row["created_at"],
                    }
                    for row in revisions
                ],
            }

    def create(self, project_id: str, payload: CreateTimeline) -> dict:
        request_id = str(payload.requestId)
        digest = fingerprint(
            "timeline.create", project_id, payload.model_dump(mode="json")
        )
        with self.database.transaction(write=True) as conn:
            if saved := replay(conn, request_id, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            if timeline_row(conn, project_id):
                raise WorkspaceError(
                    409, "TIMELINE_EXISTS", "Este projeto já tem uma montagem."
                )
            identifier, now = str(uuid4()), utc_now()
            conn.execute(
                """INSERT INTO timelines (id,project_id,name,width,height,fps_numerator,created_at)
                   VALUES (?,?,'Montagem',?,?,?,?)""",
                (identifier, project_id, payload.width, payload.height, FPS, now),
            )
            conn.executemany(
                "INSERT INTO tracks (id,timeline_id,kind,position,name) VALUES (?,?,?,?,?)",
                [
                    (str(uuid4()), identifier, kind, position, name)
                    for position, (kind, name) in enumerate(TRACKS)
                ],
            )
            state = snapshot(conn, require_timeline(conn, project_id))
            keep_revision(conn, state, "manual", now)
            revise_project(
                conn, project, "timeline.created", identifier, {"revision": 1}, now
            )
            return save_receipt(conn, request_id, digest, _view(conn, state), now)

    def change(self, project_id: str, payload: EditTimeline | RestoreTimeline) -> dict:
        request_id = str(payload.requestId)
        digest = fingerprint(
            "timeline.change", project_id, payload.model_dump(mode="json")
        )
        with self.database.transaction(write=True) as conn:
            if saved := replay(conn, request_id, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            timeline = require_timeline(conn, project_id)
            require_timeline_revision(timeline, payload.expectedRevision)
            prior = snapshot(conn, timeline)
            now = utc_now()
            if isinstance(payload, RestoreTimeline):
                clips = read_revision(conn, timeline, payload.sourceRevision)["clips"]
                result = apply_revision(
                    conn,
                    project,
                    timeline,
                    prior,
                    clips,
                    "restore",
                    now,
                    source_revision=payload.sourceRevision,
                )
            else:
                clips = _apply(conn, prior, payload.operations)
                result = apply_revision(
                    conn, project, timeline, prior, clips, "manual", now
                )
            return save_receipt(conn, request_id, digest, _view(conn, result), now)
