"""Rota de capacidades da API ARTIFEX.

GET /v1/capabilities — resposta honesta: nenhum motor foi verificado nesta fase.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.config import settings
from app.routes.local_access import is_from_host

router = APIRouter(tags=["capabilities"])

# Candidatos conhecidos (sem verificação de runtime nesta fase).
# Status "unknown" é a resposta correta quando o runtime não foi consultado.
_ENGINE_CANDIDATES = [
    {
        "id": "minimax_h3",
        "displayName": "MiniMax H3",
        "status": "unknown",
        "reason": "RUNTIME_NOT_DISCOVERED",
    },
    {
        "id": "qwen_image",
        "displayName": "Qwen Image",
        "status": "unknown",
        "reason": "RUNTIME_NOT_DISCOVERED",
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@router.get("/capabilities")
async def capabilities(request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    bridge = request.app.state.codex
    service = request.app.state.generation
    engine_status = {"status": "unavailable", "reason": "ADAPTERS_NOT_CONFIGURED"}
    cinema_status = {
        "status": "unavailable",
        "reason": "VIDEO_RUNTIME_NOT_CONFIGURED",
        "configured": False,
    }
    engines = _ENGINE_CANDIDATES
    if is_from_host(request):
        if service.enabled:
            assistant, engine_status, cinema_status = await asyncio.gather(
                bridge.check(),
                run_in_threadpool(service.availability),
                run_in_threadpool(service.cinema_availability),
            )
            engines = [
                await run_in_threadpool(service.registry.check),
                await run_in_threadpool(service.qwen.check),
                await run_in_threadpool(service.cinema.check),
            ]
        else:
            assistant = await bridge.check()
    else:
        assistant = bridge.availability()
    return {
        "schemaVersion": "1.0",
        "checkedAt": _now_iso(),
        "environment": settings.environment,
        "assistant": assistant,
        "generation": engine_status,
        "cinemaGeneration": cinema_status,
        "engineCount": len(engines),
        "engines": engines,
    }
