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
from app.timeline.film_worker import FilmWorker  # noqa: E402


def main() -> None:
    database = Database(settings.data_root)
    database.initialize()
    service = Exports(database, Assets(database))
    films = FilmWorker(service)
    with service.lease():
        service.recover()
        films.recover()
        while True:
            try:
                service.tick()
                films.tick()
            except sqlite3.Error:
                # Reconcile a claim whose commit was interrupted before polling again.
                sleep(1)
                service.recover()
                films.recover()
            sleep(0.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
