"""Rota de capacidades da API ARTIFEX.

GET /v1/capabilities — resposta honesta: nenhum motor foi verificado nesta fase.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import settings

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
def capabilities() -> dict:
    return {
        "schemaVersion": "1.0",
        "checkedAt": _now_iso(),
        "environment": settings.environment,
        "assistant": {
            "status": "unavailable",
            "reason": "CODEX_BRIDGE_NOT_CONFIGURED",
        },
        "generation": {
            "status": "unavailable",
            "reason": "ADAPTERS_NOT_CONFIGURED",
        },
        "engineCount": len(_ENGINE_CANDIDATES),
        "engines": _ENGINE_CANDIDATES,
    }
