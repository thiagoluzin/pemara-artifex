"""Executa a fila local de geração com um lease exclusivo na raiz de dados."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from app.config import settings  # noqa: E402
from app.generation.comfy import ComfyClient  # noqa: E402
from app.generation.worker import Worker  # noqa: E402
from app.persistence.database import Database  # noqa: E402


def main() -> None:
    if not settings.comfy_root:
        raise SystemExit("Configure a raiz do ComfyUI dedicado do ARTIFEX.")
    db = Database(settings.data_root)
    db.initialize()
    worker = Worker(db, ComfyClient(settings.comfy_root))
    try:
        worker.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
