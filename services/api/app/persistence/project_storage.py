from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.workspace.contracts import ProjectDeletion, ProjectPatch
from app.workspace.errors import WorkspaceError

from .database import Database, utc_now
from .project_archive import ProjectArchive
from .project_records import (
    check_project_idle,
    erase_records,
    owned_paths,
    project_records,
)
from .projects import QUICK_COLLECTION, apply_project_patch
from .workspace_queries import (
    fingerprint,
    replay,
    require_project,
    require_revision,
    save_receipt,
)


class ProjectStorage:
    def __init__(
        self, database: Database, archive_root: Path, engine_root: Path | None
    ):
        self.database = database
        self.archive = ProjectArchive(database.files, archive_root, engine_root)

    def patch(self, project_id: str, payload: ProjectPatch) -> dict:
        return self._run(
            project_id, payload, "archive" if payload.archived else "restore"
        )

    def delete(self, project_id: str, payload: ProjectDeletion) -> dict:
        return self._run(project_id, payload, "delete")

    def _run(
        self, project_id: str, payload: ProjectPatch | ProjectDeletion, operation: str
    ) -> dict:
        if project_id == QUICK_COLLECTION:
            raise WorkspaceError(
                409,
                "QUICK_COLLECTION_MANAGED",
                "A galeria avulsa é mantida pelo ARTIFEX.",
            )
        request_id = str(payload.requestId)
        digest = fingerprint(
            "project.delete" if operation == "delete" else "project.patch",
            f"{project_id}/{project_id}",
            payload.model_dump(mode="json", exclude={"requestId"}, exclude_none=True),
        )
        with self._lease():
            with self.database.transaction(write=True) as conn:
                if saved := replay(conn, request_id, digest):
                    return saved
                project = require_project(conn, project_id)
                require_revision(project, payload.expectedRevision)
                phase = project["storage_phase"]
                archive_id = project["archive_id"]
                if phase and phase.partition("_")[0] != operation:
                    raise WorkspaceError(
                        409,
                        "PROJECT_STORAGE_PENDING",
                        "Conclua a operação de armazenamento iniciada para este projeto.",
                    )
                if (
                    isinstance(payload, ProjectDeletion)
                    and project["name"] != payload.confirmName
                ):
                    raise WorkspaceError(
                        422,
                        "PROJECT_DELETE_NAME_MISMATCH",
                        "Digite o nome exato do projeto para apagá-lo.",
                    )
                if operation == "archive" and archive_id and not phase:
                    raise WorkspaceError(
                        409,
                        "ITEM_ARCHIVED",
                        "Este projeto já está arquivado no disco G:",
                    )
                if (
                    isinstance(payload, ProjectPatch)
                    and operation == "restore"
                    and not archive_id
                    and not phase
                ):
                    now = utc_now()
                    return save_receipt(
                        conn,
                        request_id,
                        digest,
                        apply_project_patch(conn, project, payload, now),
                        now,
                    )
                check_project_idle(conn, project_id)
                if operation in ("archive", "delete"):
                    self._check_dependencies(conn, project_id)
                archive_path = (
                    self.archive.location(project_id, create=operation == "archive")
                    if archive_id or operation == "archive"
                    else None
                )
                records = project_records(conn, project_id)
                roots = owned_paths(project_id, records, engine=True)
                if not phase and operation in ("archive", "delete"):
                    self.archive.files(roots)
                if not phase:
                    if operation == "archive":
                        if archive_path.exists():
                            raise WorkspaceError(
                                409,
                                "PROJECT_ARCHIVE_EXISTS",
                                "Já existe um pacote nessa posição do G:. O projeto ativo foi preservado.",
                            )
                        archive_id = request_id
                    conn.execute(
                        "UPDATE projects SET storage_phase=?,archive_id=? WHERE id=?",
                        (operation, archive_id, project_id),
                    )

            originals = {
                f"workspace/{row['relative_path']}": {
                    "bytes": row["size_bytes"],
                    "sha256": row["sha256"],
                }
                for row in records["assets"]
            }
            if operation == "archive":
                self._archive(
                    project_id,
                    archive_id,
                    archive_path,
                    project["revision"],
                    phase,
                    records,
                    roots,
                    originals,
                )
            elif operation == "restore" and archive_id:
                self._restore(
                    project_id, archive_id, archive_path, phase, roots, originals
                )
            elif operation == "delete":
                self.archive.remove_live(roots)
                if archive_path:
                    self.archive.location(project_id).unlink(missing_ok=True)

            with self.database.transaction(write=True) as conn:
                now = utc_now()
                if isinstance(payload, ProjectDeletion):
                    conn.execute("PRAGMA secure_delete=ON")
                    erase_records(conn, project_id)
                    result = {"projectId": project_id, "deleted": True}
                else:
                    result = apply_project_patch(
                        conn,
                        project,
                        payload,
                        now,
                        changes={
                            "storage_phase": None,
                            "archive_id": archive_id
                            if operation == "archive"
                            else None,
                        },
                    )
                return save_receipt(conn, request_id, digest, result, now)

    def _archive(
        self, project_id, archive_id, path, revision, phase, records, roots, originals
    ):
        if path.exists() or phase == "archive_cleanup":
            self.archive.verify(
                path, project_id, archive_id, revision, roots, originals
            )
        else:
            try:
                self.archive.create(
                    path, project_id, archive_id, revision, records, roots, originals
                )
            except (OSError, WorkspaceError):
                if not path.exists():
                    self._set_phase(project_id, None, clear_archive=True)
                raise
        self._set_phase(project_id, "archive_cleanup")
        self.archive.remove_live(roots)

    def _restore(self, project_id, archive_id, path, phase, roots, originals):
        if phase != "restore_cleanup":
            try:
                members = self.archive.verify(
                    path, project_id, archive_id, None, roots, originals
                )
            except (OSError, WorkspaceError):
                if not phase:
                    self._set_phase(project_id, None)
                raise
            self.archive.restore(path, archive_id, roots, members)
            self.archive.clear_restore_staging(archive_id)
            self._set_phase(project_id, "restore_cleanup")
        self.archive.location(project_id).unlink(missing_ok=True)

    def _set_phase(
        self, project_id: str, phase: str | None, *, clear_archive: bool = False
    ) -> None:
        with self.database.transaction(write=True) as conn:
            conn.execute(
                "UPDATE projects SET storage_phase=?,archive_id=CASE WHEN ? THEN NULL ELSE archive_id END WHERE id=?",
                (phase, clear_archive, project_id),
            )

    @staticmethod
    def _check_dependencies(conn: sqlite3.Connection, project_id: str) -> None:
        conn.execute("SAVEPOINT storage_check")
        try:
            erase_records(conn, project_id)
        except sqlite3.IntegrityError as exc:
            raise WorkspaceError(
                409,
                "PROJECT_STILL_REFERENCED",
                "Outro projeto ainda referencia estes dados. Remova o vínculo antes de continuar.",
            ) from exc
        finally:
            conn.execute("ROLLBACK TO storage_check")
            conn.execute("RELEASE storage_check")

    @contextmanager
    def _lease(self):
        with self.database.files.path("project-storage.lock").open("a+b") as lock:
            if os.fstat(lock.fileno()).st_size == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise WorkspaceError(
                    429,
                    "PROJECT_STORAGE_BUSY",
                    "Aguarde a operação de armazenamento em andamento.",
                ) from exc
            yield
