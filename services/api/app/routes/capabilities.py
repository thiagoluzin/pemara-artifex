"""Rota de capacidades da API ARTIFEX.

GET /v1/capabilities — resposta honesta: nenhum motor foi verificado nesta fase.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Request, Response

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
    assistant = await bridge.check() if is_from_host(request) else bridge.availability()
    return {
        "schemaVersion": "1.0",
        "checkedAt": _now_iso(),
        "environment": settings.environment,
        "assistant": assistant,
        "generation": {
            "status": "unavailable",
            "reason": "ADAPTERS_NOT_CONFIGURED",
        },
        "engineCount": len(_ENGINE_CANDIDATES),
        "engines": _ENGINE_CANDIDATES,
    }
