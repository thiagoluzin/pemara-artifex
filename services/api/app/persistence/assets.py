from __future__ import annotations

import json
import os
import shutil
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from time import time
from uuid import UUID, uuid4

from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, MediaType, inspect_media

from .database import Database, utc_now
from .workspace_queries import (
    decode_cursor,
    encode_cursor,
    fingerprint,
    replay,
    require_active,
    require_project,
    require_storage_idle,
    revise_project,
    save_receipt,
)

MAX_UPLOAD_BYTES = 256 * 1024 * 1024
PROJECT_QUOTA_BYTES = 20 * 1024 * 1024 * 1024


@dataclass(frozen=True)
class StagedAsset:
    identifier: str
    directory: Path
    media: MediaType
    filename: str

    @property
    def source(self) -> Path:
        return self.directory / f"source.{self.media.extension}"

    @property
    def thumbnail(self) -> Path:
        return self.directory / "thumbnail.webp"

    def cleanup(self) -> None:
        self.source.unlink(missing_ok=True)
        self.thumbnail.unlink(missing_ok=True)
        try:
            self.directory.rmdir()
        except FileNotFoundError:
            pass


class Assets:
    def __init__(self, database: Database):
        self.database = database
        self.files = database.files

    def stage(
        self, project_id: str, filename: str, media: MediaType, length: int | None
    ) -> StagedAsset:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
        if length is not None and shutil.disk_usage(self.files.root).free < length:
            raise WorkspaceError(
                507,
                "STORAGE_SPACE_LOW",
                "Libere espaço na unidade de dados e tente novamente.",
            )
        identifier = str(uuid4())
        directory = self.files.path(f"staging/uploads/{identifier}")
        directory.mkdir(parents=True, exist_ok=False)
        return StagedAsset(identifier, directory, media, filename)

    def register(
        self,
        project_id: str,
        request_id: str,
        stage: StagedAsset,
        sha256: str,
        size: int,
        *,
        job_id: str | None = None,
        derivation: dict | None = None,
        finalize: Callable[[sqlite3.Connection, dict], None] | None = None,
    ) -> dict:
        digest = fingerprint(
            "asset.upload",
            project_id,
            {
                "filename": stage.filename,
                "mime": stage.media.mime,
                "sha256": sha256,
                **({"derivation": derivation} if derivation else {}),
                **({"jobId": job_id} if job_id else {}),
            },
        )
        with self.database.transaction() as conn:
            previous = replay(conn, request_id, digest)
            if previous:
                return previous
            require_active(require_project(conn, project_id))
        metadata = inspect_media(stage.media, stage.source, stage.thumbnail)
        if stage.thumbnail.is_file():
            with stage.thumbnail.open("rb+") as thumbnail:
                os.fsync(thumbnail.fileno())

        with self.database.transaction(write=True) as conn:
            previous = replay(conn, request_id, digest)
            if previous:
                return previous
            if derivation:
                existing = conn.execute("SELECT * FROM assets WHERE project_id=? AND sha256=?", (project_id, sha256)).fetchone()
                if existing:
                    project = require_project(conn, project_id)
                    require_active(project)
                    origin = json.loads(existing["origin_json"])
                    aliases = origin.get("derivations", [])
                    if not all(origin.get(k) == v for k, v in derivation.items()) and derivation not in aliases:
                        origin["derivations"] = [*aliases, derivation]
                        conn.execute("UPDATE assets SET origin_json=? WHERE id=?", (json.dumps(origin), existing["id"]))
                        revise_project(conn, project, "asset.source_linked", existing["id"], derivation, utc_now())
                    return save_receipt(conn, request_id, digest, asset_view(existing), utc_now())
            project = self._check_new(conn, project_id, sha256, size)
            bundle = f"projects/{project_id}/assets/{stage.identifier}"
            destination = self.files.path(bundle)
            if destination.exists():
                raise WorkspaceError(
                    409,
                    "ASSET_STORAGE_CONFLICT",
                    "Uma pasta já usa esse identificador de mídia.",
                )
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                now = utc_now()
                conn.execute(
                    """INSERT INTO assets (id, project_id, kind, sha256, size_bytes, mime, relative_path,
                       metadata_json, origin_json, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (
                        stage.identifier,
                        project_id,
                        stage.media.kind,
                        sha256,
                        size,
                        stage.media.mime,
                        f"{bundle}/{stage.source.name}",
                        json.dumps(metadata),
                        json.dumps(
                            {
                                "type": "generation" if job_id else "upload",
                                "filename": stage.filename,
                                **(derivation or {}),
                                **({"jobId": job_id} if job_id else {}),
                            }
                        ),
                        now,
                    ),
                )
                result = asset_view(require_asset(conn, stage.identifier))
                revise_project(
                    conn,
                    project,
                    "asset.registered",
                    stage.identifier,
                    {"after": result},
                    now,
                )
                save_receipt(conn, request_id, digest, result, now)
                if finalize:
                    finalize(conn, result)
                # Publica fonte e miniatura juntas antes do commit da linha de catálogo.
                os.rename(stage.directory, destination)
            except FileExistsError as exc:
                raise WorkspaceError(
                    409,
                    "ASSET_STORAGE_CONFLICT",
                    "Uma pasta já usa esse identificador de mídia.",
                ) from exc
            return result

    @staticmethod
    def _check_new(
        conn: sqlite3.Connection, project_id: str, sha256: str, size: int
    ) -> sqlite3.Row:
        project = require_project(conn, project_id)
        require_active(project)
        existing = conn.execute(
            "SELECT id FROM assets WHERE project_id=? AND sha256=?",
            (project_id, sha256),
        ).fetchone()
        if existing:
            raise WorkspaceError(
                409,
                "ASSET_DUPLICATE",
                "Este arquivo já está na biblioteca do projeto.",
                assetId=existing["id"],
            )
        used = conn.execute(
            "SELECT COALESCE(sum(size_bytes),0) FROM assets WHERE project_id=?",
            (project_id,),
        ).fetchone()[0]
        if used + size > PROJECT_QUOTA_BYTES:
            raise WorkspaceError(
                413,
                "PROJECT_ASSET_QUOTA",
                "A biblioteca atingiu a cota de 20 GiB deste projeto.",
            )
        return project

    def list(
        self, project_id: str | None, kind: str | None, cursor: str | None, limit: int
    ) -> dict:
        conditions = ["COALESCE(json_extract(origin_json,'$.type'), '') != 'imago_mask'"]
        params = []
        if project_id:
            conditions.append("project_id=?")
            params.append(project_id)
        else:
            conditions.append("NOT EXISTS (SELECT 1 FROM projects p WHERE p.id=assets.project_id AND (p.archive_id IS NOT NULL OR p.storage_phase IS NOT NULL))")
        if kind:
            conditions.append("kind=?")
            params.append(kind)
        if cursor:
            conditions.append("(created_at, id) < (?, ?)")
            params.extend(decode_cursor(cursor))
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with self.database.transaction() as conn:
            if project_id:
                require_project(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM assets"
                + where
                + " ORDER BY created_at DESC, id DESC LIMIT ?",
                (*params, limit + 1),
            ).fetchall()
        last = rows[limit - 1] if len(rows) > limit else None
        return {
            "items": [asset_view(row) for row in rows[:limit]],
            "nextCursor": encode_cursor(last["created_at"], last["id"])
            if last
            else None,
        }

    def get(self, asset_id: str) -> dict:
        with self.database.transaction() as conn:
            return asset_view(require_asset(conn, asset_id))

    def preview(self, asset_id: str, *, thumbnail: bool = False) -> tuple[Path, str]:
        with self.database.transaction() as conn:
            row = require_asset(conn, asset_id)
            if row["project_id"]:
                project = require_project(conn, row["project_id"])
                require_storage_idle(project)
                if project["archive_id"]:
                    raise WorkspaceError(409, "PROJECT_MEDIA_ARCHIVED", "Restaure o projeto no menu Projetos para abrir esta mídia.")
        media = MEDIA_BY_MIME.get(row["mime"])
        if media is None or (thumbnail and media.kind == "audio"):
            raise WorkspaceError(
                404,
                "PREVIEW_UNAVAILABLE",
                "Este arquivo não tem uma prévia disponível.",
            )
        path = self.source(row)
        if thumbnail:
            path = self.files.path(f"{_asset_bundle(row)}/thumbnail.webp")
        if not path.is_file():
            raise WorkspaceError(
                404,
                "ASSET_FILE_MISSING",
                "O arquivo de mídia não está disponível no armazenamento local.",
            )
        return path, "image/webp" if thumbnail else media.mime

    def source(self, row: sqlite3.Row) -> Path:
        expected_prefix = _asset_bundle(row) + "/"
        relative = row["relative_path"]
        if (
            not relative.startswith(expected_prefix)
            or "/" in relative[len(expected_prefix) :]
        ):
            raise DataPathError()
        media = MEDIA_BY_MIME.get(row["mime"])
        if media and relative != f"{expected_prefix}source.{media.extension}":
            raise DataPathError()
        return self.files.path(relative)

    def recover(self) -> None:
        # Um encerramento entre a publicação e o COMMIT pode deixar uma pasta sem registro.
        with self.database.transaction(write=True) as conn:
            for project in conn.execute("SELECT id FROM projects"):
                project_id = project["id"]
                relative = f"projects/{project_id}/assets"
                for bundle in self._managed_folders(relative):
                    registered = conn.execute(
                        "SELECT 1 FROM assets WHERE project_id=? AND id=?",
                        (project_id, bundle.name),
                    ).fetchone()
                    if not registered:
                        self._recover_directory(bundle)
            for directory in self._managed_folders("staging/uploads"):
                # Uma transferência ativa tem até 120 s mais a análise de mídia.
                if time() - directory.stat().st_mtime > 300:
                    self._recover_directory(directory)

    def _managed_folders(self, relative: str):
        parent = self.files.path(relative)
        if parent.is_dir():
            for item in parent.iterdir():
                try:
                    identifier = UUID(item.name)
                except ValueError:
                    continue
                if identifier.version == 4 and str(identifier) == item.name:
                    child = self.files.path(f"{relative}/{item.name}")
                    if child.is_dir():
                        yield child

    def _recover_directory(self, directory: Path) -> None:
        destination = self.files.path(f"recovery/uploads/{directory.name}-{uuid4()}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(directory, destination)


class DataPathError(WorkspaceError):
    def __init__(self):
        super().__init__(
            409,
            "STORAGE_PATH_INVALID",
            "O caminho registrado para esta mídia é incompatível com o ARTIFEX.",
        )


def _asset_bundle(row: sqlite3.Row) -> str:
    return f"projects/{row['project_id']}/assets/{row['id']}"


def require_asset(conn: sqlite3.Connection, asset_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
    if row is None:
        raise WorkspaceError(
            404, "ASSET_NOT_FOUND", "Arquivo não encontrado na biblioteca."
        )
    return row


def asset_view(row: sqlite3.Row) -> dict:
    meta = json.loads(row["metadata_json"])
    origin = json.loads(row["origin_json"])
    base = f"/v1/assets/{row['id']}"
    media = MEDIA_BY_MIME.get(row["mime"])
    return {
        "id": row["id"],
        "projectId": row["project_id"],
        "kind": row["kind"],
        "filename": origin.get("filename", "Mídia importada"),
        "sha256": row["sha256"],
        "sizeBytes": row["size_bytes"],
        "mime": row["mime"],
        "createdAt": row["created_at"],
        "width": meta.get("width"),
        "height": meta.get("height"),
        "durationSeconds": meta.get("durationSeconds"),
        "previewUrl": f"{base}/preview" if media else None,
        "thumbnailUrl": f"{base}/thumbnail"
        if media and media.kind != "audio"
        else None,
    }
