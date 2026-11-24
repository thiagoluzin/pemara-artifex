from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.generation.contracts import (
    AUTOMATIC_BACKGROUND_PROFILE_ID,
    BACKGROUND_ENGINE_ID,
    AutomaticBackgroundRequest,
    AutomaticBackgroundScope,
)
from app.generation.jobs import Jobs, job_view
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
    ApplyBackgroundRepair,
    CreateTimeline,
    CutOpeningStill,
    EditTimeline,
    MoveClip,
    Operation,
    RemoveClip,
    ReplaceTake,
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


def opening_still(state: dict, kinds: dict[str, str]) -> dict | None:
    video_track = next(
        track["id"] for track in state["tracks"] if track["kind"] == "video"
    )
    clips = sorted(
        (clip for clip in state["clips"] if clip["trackId"] == video_track),
        key=lambda clip: clip["startFrame"],
    )
    images = []
    end = 0
    for clip in clips:
        if clip["startFrame"] != end:
            break
        kind = kinds[clip["assetId"]]
        if kind == "image":
            images.append(clip["id"])
            end = end_frame(clip)
        elif kind == "video" and images:
            return {"clipIds": images, "durationFrames": end, "nextClipId": clip["id"]}
        else:
            break
    return None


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
    assets = [
        asset_view(project_asset(conn, state["projectId"], identifier))
        for identifier in dict.fromkeys(clip["assetId"] for clip in state["clips"])
    ]
    return {
        **state,
        "assets": assets,
        "openingStill": opening_still(
            state, {item["id"]: item["kind"] for item in assets}
        ),
    }


def _clip(clips: dict[str, dict], clip_id: str) -> dict:
    if clip_id not in clips:
        raise WorkspaceError(
            404, "CLIP_NOT_FOUND", "Clipe não encontrado nesta montagem."
        )
    return clips[clip_id]


def _replace_take(
    conn: sqlite3.Connection, state: dict, clip: dict, version_id: str
) -> None:
    version = conn.execute(
        """SELECT v.* FROM take_versions v JOIN takes t ON t.id=v.take_id
           JOIN scenes s ON s.id=t.scene_id WHERE v.id=? AND s.project_id=?""",
        (version_id, state["projectId"]),
    ).fetchone()
    if not version or version["human_review_status"] != "APPROVED":
        raise WorkspaceError(
            409,
            "TAKE_VERSION_NOT_APPROVED",
            "Aprove a nova versão no Cinema antes de substituir.",
        )
    receipt = json.loads(version["parameters_json"]).get("receipt", {})
    if receipt.get("replacesAssetId") != clip["assetId"]:
        raise WorkspaceError(
            409,
            "TAKE_REPLACEMENT_MISMATCH",
            "A versão deve ter sido gerada para o vídeo deste clipe.",
        )
    if clip["takeVersionId"]:
        parent = conn.execute(
            "SELECT take_id FROM take_versions WHERE id=?", (clip["takeVersionId"],)
        ).fetchone()
        if not parent or parent["take_id"] != version["take_id"]:
            raise WorkspaceError(
                409,
                "TAKE_REPLACEMENT_MISMATCH",
                "A versão deve pertencer ao take do clipe.",
            )
    asset = project_asset(conn, state["projectId"], version["asset_id"])
    duration = json.loads(asset["metadata_json"])["durationSeconds"]
    clip.update(
        assetId=asset["id"],
        takeVersionId=version_id,
        sourceInFrame=0,
        sourceOutFrame=int(duration * state["fps"] + 0.001),
    )


def insert_take_version(
    conn: sqlite3.Connection,
    take_id: str,
    parent: str | None,
    asset_id: str,
    data: dict,
    now: str,
    *,
    applied_on_timeline: bool = False,
) -> str:
    identifier = str(uuid4())
    conn.execute(
        """INSERT INTO take_versions(id,take_id,parent_version_id,asset_id,parameters_json,
           human_review_status,review_note,created_at) VALUES (?,?,?,?,?,?,?,?)""",
        (
            identifier,
            take_id,
            parent,
            asset_id,
            json.dumps(data, ensure_ascii=False),
            "APPROVED" if applied_on_timeline else "PENDING",
            "Aprovado ao aplicar a correção na montagem."
            if applied_on_timeline
            else "",
            now,
        ),
    )
    return identifier


def _apply_background_repair(
    conn: sqlite3.Connection, state: dict, clip: dict, operation: ApplyBackgroundRepair
) -> None:
    job = conn.execute(
        """SELECT receipt_json FROM jobs WHERE id=? AND project_id=? AND engine_id=?
           AND status='COMPLETED'""",
        (str(operation.jobId), state["projectId"], BACKGROUND_ENGINE_ID),
    ).fetchone()
    receipt = json.loads(job["receipt_json"]) if job and job["receipt_json"] else {}
    _replace_background_asset(
        conn, state, clip, receipt, operation.sha256, human_reviewed=True
    )


def _replace_background_asset(
    conn: sqlite3.Connection,
    state: dict,
    clip: dict,
    receipt: dict,
    sha256: str,
    *,
    human_reviewed: bool,
) -> None:
    repair = receipt.get("backgroundRepair", {})
    source = project_asset(conn, state["projectId"], clip["assetId"])
    if (
        repair.get("timelineId") != state["id"]
        or repair.get("clipId") != clip["id"]
        or repair.get("sourceSha256") != source["sha256"]
        or receipt.get("replacesAssetId") != source["id"]
        or receipt.get("sha256") != sha256
    ):
        raise WorkspaceError(
            409,
            "BACKGROUND_REPAIR_MISMATCH",
            "A prévia concluída precisa corresponder ao clipe selecionado e ao arquivo revisado.",
        )
    result = project_asset(conn, state["projectId"], receipt["artifactId"])
    if result["sha256"] != sha256:
        raise WorkspaceError(
            409, "ASSET_INTEGRITY_MISMATCH", "A prévia diverge do recibo."
        )
    parent = clip["takeVersionId"]
    if parent:
        version = conn.execute(
            "SELECT take_id,parameters_json FROM take_versions WHERE id=?", (parent,)
        ).fetchone()
        data = json.loads(version["parameters_json"])
        provenance = {
            key: value for key, value in receipt.items() if key != "localRelativePath"
        }
        data.update(
            sha256=result["sha256"],
            model=receipt["engineId"],
            seed=None,
            referenceAssetIds=receipt["sourceAssetIds"],
            loras=[],
            receipt=provenance,
        )
        clip["takeVersionId"] = insert_take_version(
            conn,
            version["take_id"],
            parent,
            result["id"],
            data,
            utc_now(),
            applied_on_timeline=human_reviewed,
        )
    clip["assetId"] = result["id"]


def _enqueue_background_checks(
    conn: sqlite3.Connection, state: dict, clips: list[dict]
) -> None:
    for clip in clips:
        asset = project_asset(conn, state["projectId"], clip["assetId"])
        if asset["kind"] != "video":
            continue
        origin = json.loads(asset["origin_json"])
        if (
            origin.get("jobId")
            and conn.execute(
                "SELECT 1 FROM jobs WHERE id=? AND engine_id=?",
                (origin["jobId"], BACKGROUND_ENGINE_ID),
            ).fetchone()
        ):
            continue
        identity = (
            f"artifex:background:automatic:v1:{state['id']}:{clip['id']}:{asset['id']}"
        )
        request = AutomaticBackgroundRequest(
            requestId=uuid5(NAMESPACE_URL, identity),
            projectId=state["projectId"],
            candidateAssetId=clip["assetId"],
            backgroundRepair=AutomaticBackgroundScope(
                timelineId=state["id"], clipId=clip["id"]
            ),
        )
        Jobs.submit_locked(
            conn,
            request,
            {
                "engineId": BACKGROUND_ENGINE_ID,
                "profileId": AUTOMATIC_BACKGROUND_PROFILE_ID,
                "selectionReason": "Análise automática de manchas de fundo do vídeo original.",
            },
        )


def apply_automatic_background(conn: sqlite3.Connection, receipt: dict) -> dict:
    scope = receipt["backgroundRepair"]
    timeline = conn.execute(
        "SELECT * FROM timelines WHERE id=?", (scope["timelineId"],)
    ).fetchone()
    if timeline is None:
        return {"status": "STALE"}
    project = require_project(conn, timeline["project_id"])
    if project["archived_at"]:
        return {"status": "STALE"}
    restored = conn.execute(
        """SELECT 1 FROM timeline_revisions r JOIN jobs j ON j.id=?
           WHERE r.timeline_id=? AND r.source='restore' AND r.created_at>=j.created_at LIMIT 1""",
        (receipt["jobId"], timeline["id"]),
    ).fetchone()
    if restored:
        return {"status": "STALE"}
    state = snapshot(conn, timeline)
    clip = next(
        (item for item in state["clips"] if item["id"] == scope["clipId"]), None
    )
    if clip is None or clip["assetId"] != receipt["replacesAssetId"]:
        return {"status": "STALE"}
    replacement = clip.copy()
    _replace_background_asset(
        conn, state, replacement, receipt, receipt["sha256"], human_reviewed=False
    )
    clips = [
        replacement if item["id"] == clip["id"] else item for item in state["clips"]
    ]
    result = apply_revision(
        conn,
        project,
        timeline,
        state,
        clips,
        "automatic",
        utc_now(),
        automatic_background_job_id=receipt["jobId"],
    )
    return {
        "status": "APPLIED",
        "revision": result["revision"],
        "previousRevision": state["revision"],
    }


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
        elif isinstance(op, CutOpeningStill):
            kinds = {
                asset_id: project_asset(conn, project_id, asset_id)["kind"]
                for asset_id in dict.fromkeys(
                    item["assetId"] for item in clips.values()
                )
            }
            opening = opening_still({**state, "clips": clips.values()}, kinds)
            if opening is None or opening["nextClipId"] != identifier:
                raise WorkspaceError(
                    409,
                    "OPENING_STILL_NOT_FOUND",
                    "Selecione o vídeo imediatamente após as imagens de abertura.",
                )
            for image_id in opening["clipIds"]:
                del clips[image_id]
            for item in clips.values():
                if item["trackId"] == clip["trackId"]:
                    item["startFrame"] -= opening["durationFrames"]
        elif isinstance(op, ReplaceTake):
            _replace_take(conn, state, clip, str(op.takeVersionId))
        elif isinstance(op, ApplyBackgroundRepair):
            _apply_background_repair(conn, state, clip, op)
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
    automatic_background_job_id: str | None = None,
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
        **(
            {"automaticBackgroundJobId": automatic_background_job_id}
            if automatic_background_job_id
            else {}
        ),
    }
    keep_revision(
        conn, result, "manual" if automatic_background_job_id else source, now
    )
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
                {"jobId": automatic_background_job_id}
                if automatic_background_job_id
                else {}
            ),
            **(
                {"restoredRevision": source_revision}
                if source_revision is not None
                else {}
            ),
        },
        now,
    )
    if source in ("manual", "codex"):
        previous_assets = {clip["id"]: clip["assetId"] for clip in prior["clips"]}
        added = [
            clip for clip in clips if previous_assets.get(clip["id"]) != clip["assetId"]
        ]
        if added:
            _enqueue_background_checks(conn, result, added)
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
                """SELECT revision,created_at,
                   CASE WHEN json_extract(snapshot_json,'$.automaticBackgroundJobId') IS NOT NULL
                     THEN 'automatic' ELSE source END AS source FROM timeline_revisions
                   WHERE timeline_id=? ORDER BY revision DESC LIMIT 100""",
                (timeline["id"],),
            )
            background_jobs = conn.execute(
                """SELECT * FROM jobs WHERE project_id=? AND engine_id=?
                   AND json_extract(request_json,'$.request.backgroundRepair.timelineId')=?
                   AND json_extract(request_json,'$.request.backgroundRepair.automatic')=1
                   ORDER BY CASE WHEN status IN ('QUEUED','RUNNING','VERIFYING','WAITING_FOR_RESOURCES')
                     THEN 0 ELSE 1 END, created_at DESC, id DESC LIMIT 50""",
                (project_id, BACKGROUND_ENGINE_ID, timeline["id"]),
            )
            return {
                "timeline": _view(
                    conn,
                    read_revision(
                        conn, timeline, current if revision is None else revision
                    ),
                ),
                "currentRevision": current,
                "backgroundJobs": [job_view(job) for job in background_jobs],
                "history": [
                    {
                        "revision": row["revision"],
                        "source": row["source"],
                        "createdAt": row["created_at"],
                    }
                    for row in revisions
                ],
            }

    def queue_automatic_background(
        self, project_id: str, expected_revision: int
    ) -> dict:
        with self.database.transaction(write=True) as conn:
            require_active(require_project(conn, project_id))
            timeline = require_timeline(conn, project_id)
            require_timeline_revision(timeline, expected_revision)
            revision = conn.execute(
                "SELECT source FROM timeline_revisions WHERE timeline_id=? AND revision=?",
                (timeline["id"], expected_revision),
            ).fetchone()
            if revision and revision["source"] == "restore":
                return {"revision": expected_revision}
            state = snapshot(conn, timeline)
            _enqueue_background_checks(conn, state, state["clips"])
        return {"revision": expected_revision}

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
