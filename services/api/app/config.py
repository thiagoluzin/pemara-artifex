"""Configuração local da API ARTIFEX.

Loopback apenas. Nenhum segredo é lido de arquivos versionados.
"""

from __future__ import annotations

import os
from pathlib import Path


class Settings:
    """Configuração de desenvolvimento.

    Em produção, estes valores viriam de variáveis de ambiente.
    """

    port: int = int(os.environ.get("ARTIFEX_API_PORT", "8000"))
    web_port: int = int(os.environ.get("ARTIFEX_WEB_PORT", "5173"))
    environment: str = os.environ.get("ARTIFEX_ENV", "DEV")
    codex_enabled: bool = os.environ.get("ARTIFEX_CODEX_ENABLED") == "1"
    bridge_token: str = os.environ.get("ARTIFEX_BRIDGE_TOKEN", "")
    comfy_root: Path | None = (
        Path(os.environ["ARTIFEX_COMFYUI_ROOT"]).resolve()
        if os.environ.get("ARTIFEX_COMFYUI_ROOT")
        else None
    )
    comfy_video_port: int = int(os.environ.get("ARTIFEX_COMFYUI_VIDEO_PORT", "8197"))
    data_root: Path = Path(
        os.environ.get("ARTIFEX_DATA_ROOT")
        or Path(__file__).resolve().parents[3] / "storage" / "data"
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [f"http://{host}:{self.web_port}" for host in ("127.0.0.1", "localhost")]


settings = Settings()
