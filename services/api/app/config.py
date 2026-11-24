"""Configuração local da API ARTIFEX.

Loopback apenas. Nenhum segredo é lido de arquivos versionados.
"""

from __future__ import annotations

import os


class Settings:
    """Configuração de desenvolvimento.

    Em produção, estes valores viriam de variáveis de ambiente.
    """

    host: str = os.environ.get("ARTIFEX_API_HOST", "127.0.0.1")
    port: int = int(os.environ.get("ARTIFEX_API_PORT", "8000"))
    environment: str = os.environ.get("ARTIFEX_ENV", "DEV")
    # Origem permitida para o frontend em desenvolvimento (loopback).
    allowed_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


settings = Settings()
