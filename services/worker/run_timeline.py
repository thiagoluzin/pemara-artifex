"""Processa a exportação local de revisões do ARTIFEX."""

import sqlite3
import sys
from pathlib import Path
from time import sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from app.config import settings  # noqa: E402
from app.persistence.assets import Assets  # noqa: E402
from app.persistence.database import Database  # noqa: E402
from app.timeline.exports import Exports  # noqa: E402


def main() -> None:
    database = Database(settings.data_root)
    database.initialize()
    service = Exports(database, Assets(database))
    with database.files.path("timeline-export-worker.lock").open("a+b") as lease:
        if lease.tell() == 0:
            lease.write(b"\0")
            lease.flush()
        lease.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        service.recover()
        while True:
            try:
                service.tick()
            except sqlite3.Error:
                # Reconcile a claim whose commit was interrupted before polling again.
                sleep(1)
                service.recover()
            sleep(0.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
