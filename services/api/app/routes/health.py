"""Rota de saúde da API ARTIFEX.

GET /v1/health — resposta simples e honesta. NÃO declara motor pronto.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter(tags=["health"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "artifex-api",
        "version": "0.1.0",
        "checkedAt": _now_iso(),
    }
