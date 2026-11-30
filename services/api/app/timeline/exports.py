from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.persistence.assets import Assets
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import audit, require_active, require_project, require_storage_idle
from app.workspace.errors import WorkspaceError

from .contracts import FPS, ExportTimeline
from .media import probe, verified_source
from .render import ExportCanceled, MediaInput, render
from .store import keep_revision, project_asset, read_revision, require_timeline

TERMINAL = {"COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"}
PUBLIC_ERRORS = {
    "EXPORT_INTERRUPTED": "A execução foi interrompida. A revisão está disponível para uma nova exportação.",
    "EXPORT_TIMEOUT": "A exportação excedeu o tempo disponível.",
    "EXPORT_OUTPUT_INVALID": "O vídeo exportado divergiu da montagem.",
    "EXPORT_FFMPEG_FAILED": "O FFmpeg não conseguiu montar esta revisão.",
    "ASSET_INTEGRITY_MISMATCH": "Um dos originais está ausente ou seu SHA-256 mudou.",
    "MEDIA_INVALID": "Uma das mídias não pôde ser lida pelo FFmpeg.",
    "MEDIA_TOOLS_UNAVAILABLE": "FFmpeg e ffprobe precisam estar disponíveis para exportar.",
    "EXPORT_STORAGE_FAILED": "Não foi possível salvar a exportação local.",
    "ITEM_ARCHIVED": "O projeto foi arquivado durante a exportação.",
}


class Exports:
    def __init__(self, database: Database, assets: Assets):
        self.database = database
        self.assets = assets

    def queue(self, project_id: str, payload: ExportTimeline) -> dict:
        export_id = str(payload.requestId)
        with self.database.transaction(write=True) as conn:
            project = require_project(conn, project_id)
            require_active(project)
            timeline = require_timeline(conn, project_id)
            existing = conn.execute(
                "SELECT * FROM timeline_exports WHERE id=?", (export_id,)
            ).fetchone()
            if existing:
                if (
                    existing["timeline_id"],
                    existing["revision"],
                    existing["content_kind"],
                ) != (
                    timeline["id"],
                    payload.revision,
                    payload.contentKind,
                ):
                    raise WorkspaceError(
                        409,
                        "REQUEST_ID_CONFLICT",
                        "O identificador já pertence a outra exportação.",
                    )
                return self.view(existing, project_id)
            state = read_revision(conn, timeline, payload.revision)
            video_tracks = {
                track["id"] for track in state["tracks"] if track["kind"] == "video"
            }
            if state["fps"] != FPS or not any(
                clip["trackId"] in video_tracks for clip in state["clips"]
            ):
                raise WorkspaceError(
                    422,
                    "EXPORT_VIDEO_REQUIRED",
                    "A exportação precisa de ao menos um clipe visual a 24 fps.",
                )
            pending = conn.execute(
                "SELECT COUNT(*) FROM timeline_exports WHERE status IN ('QUEUED','RUNNING')"
            ).fetchone()[0]
            if pending >= 8:
                raise WorkspaceError(
                    429,
                    "EXPORT_QUEUE_FULL",
                    "Aguarde a conclusão de uma exportação da fila.",
                )
            now = utc_now()
            keep_revision(conn, state, "manual", now)
            conn.execute(
                """INSERT INTO timeline_exports (id,timeline_id,revision,content_kind,status,created_at,updated_at)
                   VALUES (?,?,?,?,'QUEUED',?,?)""",
                (
                    export_id,
                    timeline["id"],
                    payload.revision,
                    payload.contentKind,
                    now,
                    now,
                ),
            )
            audit(
                conn,
                project_id,
                "timeline.export_queued",
                None,
                export_id,
                {"revision": payload.revision},
                now,
            )
            return self.view(self._get(conn, project_id, export_id), project_id)

    @staticmethod
    def _get(conn: sqlite3.Connection, project_id: str, export_id: str) -> sqlite3.Row:
        row = conn.execute(
            """SELECT x.* FROM timeline_exports x JOIN timelines t ON t.id=x.timeline_id
               WHERE x.id=? AND t.project_id=?""",
            (export_id, project_id),
        ).fetchone()
        if not row:
            raise WorkspaceError(
                404, "EXPORT_NOT_FOUND", "Exportação não encontrada neste projeto."
            )
        return row

    @staticmethod
    def view(row: sqlite3.Row, project_id: str) -> dict:
        receipt = json.loads(row["receipt_json"]) if row["receipt_json"] else None
        return {
            "id": row["id"],
            "revision": row["revision"],
            "contentKind": row["content_kind"],
            "status": row["status"],
            "cancelRequested": bool(row["cancel_requested"]),
            "error": PUBLIC_ERRORS.get(row["error_code"], "A exportação falhou.")
            if row["error_code"]
            else None,
            "receipt": receipt,
            "previewUrl": f"/v1/projects/{project_id}/timeline/exports/{row['id']}/media"
            if receipt
            else None,
            "createdAt": row["created_at"],
        }

    def list(self, project_id: str) -> dict:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            rows = conn.execute(
                """SELECT x.* FROM timeline_exports x JOIN timelines t ON t.id=x.timeline_id
                   WHERE t.project_id=? ORDER BY x.created_at DESC,x.id LIMIT 40""",
                (project_id,),
            )
            return {"items": [self.view(row, project_id) for row in rows]}

    def cancel(self, project_id: str, export_id: str) -> dict:
        with self.database.transaction(write=True) as conn:
            row = self._get(conn, project_id, export_id)
            if row["status"] not in TERMINAL:
                status = "CANCELED" if row["status"] == "QUEUED" else row["status"]
                conn.execute(
                    "UPDATE timeline_exports SET cancel_requested=1,status=?,updated_at=? WHERE id=?",
                    (status, utc_now(), export_id),
                )
            return self.view(self._get(conn, project_id, export_id), project_id)

    def path(self, project_id: str, export_id: str) -> Path:
        with self.database.transaction() as conn:
            project = require_project(conn, project_id)
            require_storage_idle(project)
            if project["archive_id"]:
                raise WorkspaceError(409, "PROJECT_MEDIA_ARCHIVED", "Restaure o projeto no menu Projetos para abrir esta exportação.")
            if self._get(conn, project_id, export_id)["status"] != "COMPLETED":
                raise WorkspaceError(
                    409, "EXPORT_NOT_READY", "A exportação ainda não terminou."
                )
        path = self._destination(project_id, export_id)
        if not path.is_file():
            raise WorkspaceError(
                404, "EXPORT_FILE_MISSING", "O arquivo exportado está ausente."
            )
        return path

    def _destination(self, project_id: str, export_id: str) -> Path:
        return self.database.files.path(
            f"projects/{project_id}/exports/{export_id}.mp4"
        )

    @contextmanager
    def lease(self):
        with self.database.files.path("timeline-export-worker.lock").open("a+b") as lock:
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def recover(self) -> None:
        with self.database.transaction(write=True) as conn:
            now = utc_now()
            conn.execute(
                """UPDATE timeline_exports SET status=CASE WHEN cancel_requested=1 THEN 'CANCELED' ELSE 'INTERRUPTED' END,
                   error_code=CASE WHEN cancel_requested=1 THEN NULL ELSE 'EXPORT_INTERRUPTED' END,updated_at=?
                   WHERE status='RUNNING'""",
                (now,),
            )

    def tick(self) -> bool:
        with self.database.transaction(write=True) as conn:
            job = conn.execute(
                """SELECT x.*,t.project_id FROM timeline_exports x JOIN timelines t ON t.id=x.timeline_id
                   WHERE x.status='QUEUED' ORDER BY x.created_at,x.id LIMIT 1"""
            ).fetchone()
            if not job:
                return False
            conn.execute(
                "UPDATE timeline_exports SET status='RUNNING',updated_at=? WHERE id=?",
                (utc_now(), job["id"]),
            )
        self._run(job)
        return True

    def _cancel_requested(self, export_id: str) -> bool:
        with self.database.transaction() as conn:
            return bool(
                conn.execute(
                    "SELECT cancel_requested FROM timeline_exports WHERE id=?",
                    (export_id,),
                ).fetchone()[0]
            )

    def revision_inputs(self, project_id: str, revision: int) -> tuple[dict, dict[str, MediaInput]]:
        with self.database.transaction() as conn:
            require_active(require_project(conn, project_id))
            timeline = require_timeline(conn, project_id)
            state = read_revision(conn, timeline, revision)
            rows = {
                key: project_asset(conn, project_id, key)
                for key in dict.fromkeys(clip["assetId"] for clip in state["clips"])
            }
        assets = {}
        for key, row in rows.items():
            path = verified_source(self.assets, row)
            has_audio = row["kind"] == "audio" or (
                row["kind"] == "video"
                and any(
                    stream["codec_type"] == "audio" for stream in probe(path)["streams"]
                )
            )
            assets[key] = MediaInput(path, row["mime"], has_audio, row["sha256"])
        return state, assets

    def _run(self, job: sqlite3.Row) -> None:
        export_id, project_id = job["id"], job["project_id"]
        temporary = self.database.files.path(f"staging/exports/{export_id}.mp4")
        try:
            temporary.parent.mkdir(parents=True, exist_ok=True)
            state, assets = self.revision_inputs(project_id, job["revision"])
            if self._cancel_requested(export_id):
                raise ExportCanceled
            receipt = render(
                temporary,
                state,
                assets,
                lambda: self._cancel_requested(export_id),
                content_kind=job["content_kind"],
            )
            receipt.update(
                contentKind=job["content_kind"],
                timelineId=state["id"],
                revision=job["revision"],
                sourceHashes={key: item.sha256 for key, item in assets.items()},
            )
            with temporary.open("rb+") as output:
                os.fsync(output.fileno())
            with self.database.transaction(write=True) as conn:
                if self._get(conn, project_id, export_id)["cancel_requested"]:
                    raise ExportCanceled
                require_active(require_project(conn, project_id))
                destination = self._destination(project_id, export_id)
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    raise WorkspaceError(
                        409, "EXPORT_STORAGE_FAILED", "O arquivo de destino já existe."
                    )
                os.rename(temporary, destination)
                now = utc_now()
                conn.execute(
                    "UPDATE timeline_exports SET status='COMPLETED',receipt_json=?,updated_at=? WHERE id=?",
                    (json.dumps(receipt), now, export_id),
                )
                audit(
                    conn,
                    project_id,
                    "timeline.export_completed",
                    None,
                    export_id,
                    receipt,
                    now,
                )
        except (ExportCanceled, WorkspaceError, OSError) as exc:
            status = "CANCELED" if isinstance(exc, ExportCanceled) else "FAILED"
            error = (
                exc.code
                if isinstance(exc, WorkspaceError)
                else "EXPORT_STORAGE_FAILED"
                if isinstance(exc, OSError)
                else None
            )
            with self.database.transaction(write=True) as conn:
                conn.execute(
                    "UPDATE timeline_exports SET status=?,error_code=?,updated_at=? WHERE id=?",
                    (status, error, utc_now(), export_id),
                )
        finally:
            temporary.unlink(missing_ok=True)
