from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from uuid import uuid4

from app.workspace.contracts import VersionedMutation
from app.workspace.errors import WorkspaceError
from app.timeline.board import CinemaBoard
from app.timeline.store import timeline_row, read_revision

from .assets import Assets, asset_view
from .database import Database, utc_now
from .projects import history_rows, project_detail
from .workspace_queries import (
    audit,
    fingerprint,
    replay,
    require_active,
    require_project,
    require_revision,
    save_receipt,
)


class Backups:
    def __init__(self, database: Database, assets: Assets):
        self.database = database
        self.assets = assets
        self.files = database.files

    def create(self, project_id: str, payload: VersionedMutation) -> dict:
        backup_id = str(payload.requestId)
        digest = fingerprint(
            "project.backup", project_id, {"expectedRevision": payload.expectedRevision}
        )
        destination = self.files.path(f"backups/{backup_id}")
        with self.database.transaction() as conn:
            original = replay(conn, backup_id, digest)
            if original:
                return original
            project = require_project(conn, project_id)
            require_active(project)
            require_revision(project, payload.expectedRevision)
            detail = project_detail(conn, project)
            detail["cinema"] = CinemaBoard.snapshot(conn, project_id)
            timeline = timeline_row(conn, project_id)
            detail["timelineRevisions"] = (
                [
                    read_revision(conn, timeline, row["revision"])
                    for row in conn.execute(
                        "SELECT revision FROM timeline_revisions WHERE timeline_id=? ORDER BY revision",
                        (timeline["id"],),
                    )
                ]
                if timeline
                else []
            )
            history = history_rows(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM assets WHERE project_id=? ORDER BY created_at, id",
                (project_id,),
            ).fetchall()

        stage_relative = f"staging/backups/{uuid4()}"
        stage = self.files.path(stage_relative)
        try:
            if not destination.exists():
                self._copy_snapshot(stage, backup_id, detail, history, rows)
            with self.database.transaction(write=True) as conn:
                original = replay(conn, backup_id, digest)
                if original:
                    return original
                current = require_project(conn, project_id)
                require_active(current)
                require_revision(current, payload.expectedRevision)
                if destination.exists():
                    # Recupera a cópia que foi publicada antes de um encerramento da API.
                    self.manifest(
                        project_id, backup_id, revision=payload.expectedRevision
                    )
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    os.rename(stage, destination)
                result = {
                    "backupId": backup_id,
                    "projectId": project_id,
                    "projectRevision": payload.expectedRevision,
                    "assetCount": len(rows),
                    "manifestUrl": f"/v1/projects/{project_id}/backups/{backup_id}/manifest",
                }
                now = utc_now()
                audit(
                    conn,
                    project_id,
                    "backup.created",
                    None,
                    backup_id,
                    {
                        "assetCount": len(rows),
                        "projectRevision": payload.expectedRevision,
                    },
                    now,
                )
                return save_receipt(conn, backup_id, digest, result, now)
        finally:
            if stage.exists():
                # O diretório temporário e seu conteúdo pertencem a esta operação.
                shutil.rmtree(self.files.path(stage_relative))

    def _copy_snapshot(
        self, stage: Path, backup_id: str, detail: dict, history: list, rows: list
    ) -> None:
        required = sum(row["size_bytes"] for row in rows)
        if shutil.disk_usage(self.files.root).free < required:
            raise WorkspaceError(
                507,
                "STORAGE_SPACE_LOW",
                "Não há espaço para criar a cópia local deste projeto.",
            )
        stage.mkdir(parents=True, exist_ok=False)
        files = []
        for row in rows:
            source = self.assets.source(row)
            relative = f"assets/{row['id']}/{source.name}"
            checksum, size = _copy_with_digest(source, stage / relative, row["id"])
            if checksum != row["sha256"] or size != row["size_bytes"]:
                raise WorkspaceError(
                    409,
                    "BACKUP_ASSET_MISMATCH",
                    "O conteúdo de uma mídia diverge do SHA-256 registrado.",
                    assetId=row["id"],
                )
            asset = asset_view(row)
            files.append(
                {
                    "assetId": asset["id"],
                    "filename": asset["filename"],
                    "kind": asset["kind"],
                    "mime": asset["mime"],
                    "sizeBytes": size,
                    "sha256": checksum,
                    "path": relative,
                }
            )
        with (stage / "manifest.json").open("x", encoding="utf-8") as output:
            json.dump(
                {
                    "schemaVersion": "1.0",
                    "backupId": backup_id,
                    "createdAt": utc_now(),
                    "workspace": detail,
                    "history": history,
                    "files": files,
                },
                output,
                ensure_ascii=False,
                indent=2,
            )
            output.flush()
            os.fsync(output.fileno())

    def manifest(
        self, project_id: str, backup_id: str, *, revision: int | None = None
    ) -> Path:
        path = self.files.path(f"backups/{backup_id}/manifest.json")
        try:
            current = json.loads(path.read_text(encoding="utf-8"))
            project = current["workspace"]["project"]
            if (
                current["backupId"] == backup_id
                and project["id"] == project_id
                and (revision is None or project["revision"] == revision)
            ):
                return path
        except (FileNotFoundError, KeyError, TypeError, ValueError):
            pass
        raise WorkspaceError(
            404,
            "BACKUP_NOT_FOUND",
            "Cópia local não encontrada para este projeto e revisão.",
        )


def _copy_with_digest(
    source: Path, destination: Path, asset_id: str
) -> tuple[str, int]:
    if not source.is_file():
        raise WorkspaceError(
            409,
            "ASSET_FILE_MISSING",
            "Uma mídia do projeto está ausente na raiz de dados.",
            assetId=asset_id,
        )
    digest = hashlib.sha256()
    size = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, destination.open("xb") as copy:
        while chunk := original.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
            copy.write(chunk)
        copy.flush()
        os.fsync(copy.fileno())
    return digest.hexdigest(), size
