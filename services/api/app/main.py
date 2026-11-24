"""API local ARTIFEX — FastAPI em loopback."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.assistant.bridge import CodexBridge
from app.assistant.contracts import AssistantError
from app.config import settings
from app.routes import assistant, capabilities, health


def create_app(bridge: CodexBridge | None = None) -> FastAPI:
    codex = (
        bridge
        if bridge is not None
        else CodexBridge(settings.codex_enabled and bool(settings.bridge_token))
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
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
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    api.add_exception_handler(AssistantError, assistant.assistant_error)
    api.include_router(health.router, prefix="/v1")
    api.include_router(capabilities.router, prefix="/v1")
    api.include_router(assistant.router, prefix="/v1")
    return api


app = create_app()
