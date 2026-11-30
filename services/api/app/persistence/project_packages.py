from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4
from zipfile import BadZipFile, ZipFile

from app.workspace.contracts import CameraPlan
from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles
from app.workspace.media import MEDIA_BY_MIME, verify_media_signature

from .database import Database, utc_now
from .project_archive import (
    CATALOG,
    MANIFEST,
    ProjectArchive,
    read_bounded_zip_entry,
)
from .project_records import (
    PROJECT_ROWS,
    check_project_idle,
    owned_paths,
    project_records,
)
from .projects import QUICK_COLLECTION
from .workspace_queries import audit, require_active, require_project

MAX_PACKAGE = 32 * 1024**3
MAX_METADATA = 32 * 1024**2
MAX_FILES = 25000


def invalid_package() -> WorkspaceError:
    return WorkspaceError(
        422,
        "PROJECT_PACKAGE_INVALID",
        "O ZIP está incompleto ou contém dados de projeto inválidos.",
    )


def _identifier(value) -> str:
    parsed = UUID(value)
    if parsed.version != 4 or str(parsed) != value:
        raise ValueError("identificador")
    return value


class ProjectPackages:
    def __init__(self, database: Database):
        self.database = database
        self.files = database.files
        self.archive = ProjectArchive(self.files, self.files.root, None)

    def build(self, project_id: str, target: Path) -> None:
        if project_id == QUICK_COLLECTION:
            raise invalid_package()
        with self.database.transaction() as conn:
            row = require_project(conn, project_id)
            require_active(row)
            check_project_idle(conn, project_id)
            records = project_records(conn, project_id)
        self.archive.create(
            target,
            project_id,
            str(uuid4()),
            row["revision"],
            records,
            owned_paths(project_id, records, engine=False),
            _assets(records, project_id),
        )
        _catalog(target)
        with self.database.transaction() as conn:
            same = records == project_records(conn, project_id)
        if not same:
            raise WorkspaceError(
                409,
                "PROJECT_PACKAGE_SOURCE_CHANGED",
                "O projeto mudou durante a cópia. Gere outro ZIP.",
            )

    def restore(self, path: Path, staging: Path) -> dict:
        try:
            project_id, archive_id, revision, records = _catalog(path)
            if project_id == QUICK_COLLECTION:
                raise invalid_package()
            assets = _assets(records, project_id)
            roots = owned_paths(project_id, records, engine=False)
            members = self.archive.verify(
                path, project_id, archive_id, revision, roots, assets
            )
            _check_space(staging, sum(item["bytes"] for item in members.values()))
            assembled = ProjectArchive(DataFiles(staging / "verified"), staging, None)
            self._check_destinations(roots, members)
            with TemporaryDirectory(dir=staging) as validation_root:
                validation = Database(Path(validation_root))
                validation.initialize()
                with validation.transaction(write=True) as conn:
                    _insert(conn, records)
                    row = require_project(conn, project_id)
                    require_active(row)
                    check_project_idle(conn, project_id)
                    restored = project_records(conn, project_id)
                    if (
                        row["revision"] != revision
                        or any(
                            _canonical(rows) != _canonical(restored[table])
                            for table, rows in records.items()
                        )
                        or conn.execute("PRAGMA foreign_key_check").fetchone()
                    ):
                        raise invalid_package()
            assembled.restore(path, archive_id, roots, members)
            for row in records["assets"]:
                media = MEDIA_BY_MIME[row["mime"]]
                verify_media_signature(
                    media, assembled.volumes["workspace"].path(row["relative_path"])
                )
            self._publish(assembled, project_id, archive_id, records, roots, members)
        except sqlite3.IntegrityError as exc:
            raise invalid_package() from exc
        except (
            BadZipFile,
            TypeError,
            ValueError,
            AttributeError,
            KeyError,
            IndexError,
        ) as exc:
            raise invalid_package() from exc
        return {"projectId": project_id, "assetCount": len(records["assets"])}

    def _check_destinations(self, roots: dict, members: dict) -> None:
        paths = {
            os.path.normcase(str(self.archive.destination(name, roots)))
            for name in members
        }
        if len(paths) != len(members):
            raise invalid_package()

    def _publish(
        self,
        assembled: ProjectArchive,
        project_id: str,
        archive_id: str,
        records: dict,
        roots: dict,
        members: dict,
    ) -> None:
        published = []
        try:
            with self.database.transaction(write=True) as conn:
                if conn.execute(
                    "SELECT 1 FROM projects WHERE id=?", (project_id,)
                ).fetchone():
                    raise WorkspaceError(
                        409,
                        "PROJECT_PACKAGE_EXISTS",
                        "Este projeto já está na pasta de dados.",
                    )
                _insert(conn, records)
                if conn.execute("PRAGMA foreign_key_check").fetchone():
                    raise invalid_package()
                for name, expected in members.items():
                    target = self.archive.destination(name, roots)
                    if target.exists():
                        if (
                            not target.is_file()
                            or target.stat().st_size != expected["bytes"]
                            or _digest(target) != expected["sha256"]
                        ):
                            raise WorkspaceError(
                                409,
                                "PROJECT_RESTORE_CONFLICT",
                                "Um arquivo ativo ocupa o destino da restauração.",
                            )
                        continue
                    source = assembled.destination(name, roots)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if os.name == "nt":
                        os.rename(source, target)
                    else:
                        os.link(source, target)
                    published.append(name)
                audit(
                    conn,
                    project_id,
                    "project.package_restored",
                    None,
                    archive_id,
                    {"assetCount": len(records["assets"])},
                    utc_now(),
                )
        except BaseException:
            for name in reversed(published):
                self.archive.destination(name, roots).unlink(missing_ok=True)
            raise


def _assets(records: dict, project_id: str) -> dict:
    result = {}
    for row in records["assets"]:
        asset = _identifier(row["id"])
        relative = row["relative_path"]
        media = MEDIA_BY_MIME.get(row["mime"])
        if (
            media is None
            or row["kind"] != media.kind
            or relative
            != f"projects/{project_id}/assets/{asset}/source.{media.extension}"
        ):
            raise invalid_package()
        result["workspace/" + relative] = {
            "sha256": row["sha256"],
            "bytes": row["size_bytes"],
        }
    for row in records["film_exports"]:
        identifier = _identifier(row["id"])
        if row["status"] == "COMPLETED":
            receipt = json.loads(row["receipt_json"])
            result[f"workspace/projects/{project_id}/films/{identifier}.mp4"] = {
                "sha256": receipt["sha256"], "bytes": receipt["bytes"],
            }
    return result


def _check_space(path: Path, size: int) -> None:
    if shutil.disk_usage(path).free < size:
        raise WorkspaceError(
            507,
            "STORAGE_SPACE_LOW",
            "Libere espaço na unidade de dados e tente novamente.",
        )


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _catalog(path: Path) -> tuple[str, str, int, dict]:
    with ZipFile(path) as bundle:
        entries = bundle.infolist()
        if (
            len(entries) > MAX_FILES
            or sum(entry.file_size for entry in entries) > MAX_PACKAGE
        ):
            raise invalid_package()
        raw = read_bounded_zip_entry(bundle, CATALOG, MAX_METADATA)
        manifest = json.loads(read_bounded_zip_entry(bundle, MANIFEST, MAX_METADATA))
        if (
            manifest["catalogSha256"] != hashlib.sha256(raw).hexdigest()
            or manifest["schemaVersion"] != 1
        ):
            raise invalid_package()
        project_id = _identifier(manifest["projectId"])
        archive_id = _identifier(manifest["archiveId"])
        revision = manifest["revision"]
        records = json.loads(raw)
    if isinstance(records, dict):
        for table in ("film_plans", "film_parts", "film_exports"):
            records.setdefault(table, [])
    if (
        type(revision) is not int
        or revision < 1
        or not isinstance(records, dict)
        or set(records) != {table for table, _ in PROJECT_ROWS}
        or any(not isinstance(rows, list) for rows in records.values())
        or len(records["projects"]) != 1
        or records["projects"][0]["id"] != project_id
    ):
        raise invalid_package()
    for scene in records["scenes"]:
        if not isinstance(scene, dict):
            raise invalid_package()
        plan = scene.setdefault("camera_plan_json", None)
        if plan is not None:
            if not isinstance(plan, str):
                raise invalid_package()
            CameraPlan.model_validate_json(plan)
    for asset in records["assets"]:
        if not isinstance(asset, dict):
            raise invalid_package()
        archived_at = asset.setdefault("archived_at", None)
        if archived_at is not None and not isinstance(archived_at, str):
            raise invalid_package()
    return project_id, archive_id, revision, records


def _canonical(rows: list[dict]) -> list[str]:
    return sorted(json.dumps(row, sort_keys=True, ensure_ascii=True) for row in rows)


def _insert(conn: sqlite3.Connection, records: dict) -> None:
    conn.execute("PRAGMA defer_foreign_keys=ON")
    for table, _ in PROJECT_ROWS:
        columns = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]
        query = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})"
        values = []
        for row in records[table]:
            if not isinstance(row, dict) or set(row) != set(columns):
                raise invalid_package()
            if any(
                type(value) not in (str, int, float, type(None))
                for value in row.values()
            ):
                raise invalid_package()
            values.append(tuple(row[column] for column in columns))
        conn.executemany(query, values)
