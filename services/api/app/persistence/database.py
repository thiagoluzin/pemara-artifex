from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import sleep

from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles

APPLICATION_ID = 0x41525446
MIGRATIONS = (
    Path(__file__).resolve().parents[4] / "contracts" / "sqlite_schema_v1.sql",
    Path(__file__).with_name("migrations") / "0002_projects_library.sql",
    Path(__file__).with_name("migrations") / "0003_generation.sql",
    Path(__file__).with_name("migrations") / "0004_cinema_timeline.sql",
    Path(__file__).with_name("migrations") / "0005_sonus_voice_consent.sql",
    Path(__file__).with_name("migrations") / "0006_sonus_drama3_references.sql",
    Path(__file__).with_name("migrations") / "0007_project_storage.sql",
    Path(__file__).with_name("migrations") / "0008_codex_turn_receipts.sql",
    Path(__file__).with_name("migrations") / "0009_scene_camera_plan.sql",
    Path(__file__).with_name("migrations") / "0010_asset_archive.sql",
    Path(__file__).with_name("migrations") / "0011_film_sequences.sql",
)


def utc_now() -> str:
    return (
        datetime.now(UTC)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


class Database:
    def __init__(self, root: Path):
        self.files = DataFiles(root)

    def _check_sidecar(self, name: str) -> None:
        if os.name == "nt":
            # NTFS can report a delete-pending WAL file outside the data root
            # during the last connection's close. Revalidate the entire path.
            for delay in (0.002, 0.008):
                try:
                    self.files.path(name)
                    return
                except WorkspaceError:
                    sleep(delay)
        self.files.path(name)

    def _connect(self) -> sqlite3.Connection:
        for suffix in ("-wal", "-shm", "-journal"):
            self._check_sidecar(f"artifex.sqlite{suffix}")
        connection = sqlite3.connect(
            self.files.path("artifex.sqlite"), isolation_level=None, timeout=5
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    @contextmanager
    def hold_wal(self) -> Iterator[None]:
        """Keep a sentinel connection open during server lifespan to prevent WAL file churn on NTFS."""
        with closing(self._connect()):
            yield

    def initialize(self) -> None:
        self.files.root.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            app_id = conn.execute("PRAGMA application_id").fetchone()[0]
            existing_data = conn.execute(
                "SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
            ).fetchone()
            if app_id != APPLICATION_ID and (app_id != 0 or existing_data is not None):
                raise RuntimeError(
                    "A raiz de dados contém um SQLite que não pertence ao ARTIFEX."
                )
            if conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise RuntimeError("A raiz de dados não suporta o modo WAL do SQLite.")

        with self.transaction(write=True) as conn:
            conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            versions = [
                row[0]
                for row in conn.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )
            ]
            if len(versions) > len(MIGRATIONS) or versions != list(
                range(1, len(versions) + 1)
            ):
                raise RuntimeError(
                    "A versão do banco ARTIFEX é incompatível com esta instalação."
                )
            for version, path in enumerate(MIGRATIONS, start=1):
                if version not in versions:
                    _apply_sql(conn, path.read_text(encoding="utf-8"))
                    conn.execute(
                        "INSERT INTO schema_migrations VALUES (?, ?)",
                        (version, utc_now()),
                    )

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise


def _apply_sql(conn: sqlite3.Connection, sql: str) -> None:
    # executescript faria COMMIT implícito antes da migração.
    statement = ""
    for line in sql.splitlines():
        if not line.strip() or line.lstrip().startswith("--"):
            continue
        statement += line + "\n"
        if sqlite3.complete_statement(statement):
            conn.execute(statement)
            statement = ""
    if statement.strip():
        raise RuntimeError("Migração SQLite incompleta.")
