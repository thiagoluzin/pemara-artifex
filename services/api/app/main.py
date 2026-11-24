"""API local ARTIFEX — FastAPI em loopback.

Fase 00: /v1/health e /v1/capabilities. Sem geração, sem persistência,
sem contagem de motores inventada.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import capabilities, health

app = FastAPI(
    title="ARTIFEX API",
    version="0.1.0",
    description="API local do PEMARA ARTIFEX. Loopback apenas.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/v1")
app.include_router(capabilities.router, prefix="/v1")
