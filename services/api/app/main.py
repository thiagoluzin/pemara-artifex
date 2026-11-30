"""API local ARTIFEX — FastAPI em loopback."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.assistant.bridge import CodexBridge
from app.assistant.contracts import AssistantError
from app.config import settings
from app.generation.cinema_profile import CinemaRegistry
from app.generation.comfy import ComfyClient
from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.persistence.assets import Assets
from app.persistence.backups import Backups
from app.persistence.database import Database
from app.persistence.project_packages import ProjectPackages
from app.persistence.project_storage import ProjectStorage
from app.persistence.projects import Projects
from app.routes import (
    assets,
    assistant,
    capabilities,
    generation,
    health,
    local_access,
    project_packages,
    projects,
    sonus,
    timeline,
    film,
)
from app.timeline.assistant import TimelineAgent
from app.timeline.board import CinemaBoard
from app.timeline.exports import Exports
from app.timeline.film import Films
from app.timeline.store import Timelines
from app.workspace.errors import WorkspaceError


def create_app(
    bridge: CodexBridge | None = None,
    *,
    data_root: Path | None = None,
    archive_root: Path | None = None,
    generation_service: GenerationService | None = None,
) -> FastAPI:
    database = Database(data_root if data_root is not None else settings.data_root)
    service = generation_service or GenerationService(
        database,
        EngineRegistry(
            ComfyClient(settings.comfy_root) if settings.comfy_root else None
        ),
        CinemaRegistry(
            ComfyClient(settings.comfy_root, port=settings.comfy_video_port)
            if settings.comfy_root
            else None
        ),
    )
    codex = (
        bridge
        if bridge is not None
        else CodexBridge(
            settings.codex_enabled and bool(settings.bridge_token),
            generation=service,
            timeline_agent=TimelineAgent(database),
            port=settings.port,
        )
    )
    codex.bind_database(database)
    library = Assets(database)

    @asynccontextmanager
    async def lifespan(api: FastAPI):
        database.initialize()
        library.recover()
        api.state.upload_slots = asyncio.Semaphore(2)
        api.state.analysis_slots = asyncio.Semaphore(2)
        api.state.backup_slot = asyncio.Semaphore(1)
        with database.hold_wal():
            try:
                yield
            finally:
                await codex.close()

    api = FastAPI(
        title="ARTIFEX API",
        version="0.1.0",
        description="API local do PEMARA ARTIFEX. Loopback apenas.",
        lifespan=lifespan,
    )
    api.state.codex = codex
    api.state.projects = Projects(database)
    api.state.project_storage = ProjectStorage(database, archive_root or settings.archive_root, settings.comfy_root)
    api.state.project_packages = ProjectPackages(database)
    api.state.assets = library
    api.state.backups = Backups(database, library)
    api.state.timelines = Timelines(database)
    api.state.cinema_board = CinemaBoard(database, library)
    api.state.exports = Exports(database, library)
    api.state.films = Films(api.state.exports)
    api.state.generation = service
    api.state.write_budget = local_access.WriteBudget()
    api.state.mcp_budget = local_access.WriteBudget()
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    api.add_exception_handler(AssistantError, assistant.assistant_error)
    api.add_exception_handler(WorkspaceError, local_access.workspace_error)
    api.add_exception_handler(RequestValidationError, local_access.validation_error)
    api.include_router(health.router, prefix="/v1")
    api.include_router(capabilities.router, prefix="/v1")
    api.include_router(assistant.router, prefix="/v1")
    api.include_router(projects.router, prefix="/v1")
    api.include_router(project_packages.router, prefix="/v1")
    api.include_router(timeline.router, prefix="/v1")
    api.include_router(film.router, prefix="/v1")
    api.include_router(assets.router, prefix="/v1")
    api.include_router(generation.router, prefix="/v1")
    api.include_router(sonus.router, prefix="/v1")
    api.include_router(generation.internal, prefix="/v1")
    return api


app = create_app()
