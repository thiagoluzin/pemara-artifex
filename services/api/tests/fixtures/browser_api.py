"""Loopback API backed by the deterministic App Server fixture."""

import sys
from pathlib import Path

import uvicorn

from app.assistant.bridge import CodexBridge
from app.config import settings
from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.main import create_app
from app.persistence.database import Database
from app.timeline.assistant import TimelineAgent


if __name__ == "__main__":
    fixture = Path(__file__).resolve().with_name("app_server.py")
    api = fixture.parents[2]
    launcher = (
        f"import runpy,sys; sys.path.insert(0,{str(api)!r}); "
        f"runpy.run_path({str(fixture)!r},run_name='__main__')"
    )
    database = Database(settings.data_root)
    generation = GenerationService(database, EngineRegistry(None))
    bridge = CodexBridge(
        True,
        lambda: (sys.executable, "-c", launcher, "chatgpt"),
        generation=generation,
        timeline_agent=TimelineAgent(database),
        port=settings.port,
    )
    uvicorn.run(
        create_app(bridge, generation_service=generation),
        host="127.0.0.1",
        port=settings.port,
        access_log=False,
        ws="none",
    )
