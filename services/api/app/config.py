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
    drama3_source: Path | None = (
        Path(os.environ["ARTIFEX_DRAMA3_SOURCE"]).resolve()
        if os.environ.get("ARTIFEX_DRAMA3_SOURCE")
        else None
    )
    drama3_models: Path | None = (
        Path(os.environ["ARTIFEX_DRAMA3_MODELS"]).resolve()
        if os.environ.get("ARTIFEX_DRAMA3_MODELS")
        else None
    )
    seedvc_adapter: Path | None = (
        Path(os.environ["ARTIFEX_SEEDVC_ADAPTER"]).resolve()
        if os.environ.get("ARTIFEX_SEEDVC_ADAPTER")
        else None
    )
    seedvc_cli: Path | None = (
        Path(os.environ["ARTIFEX_SEEDVC_CLI"]).resolve()
        if os.environ.get("ARTIFEX_SEEDVC_CLI") else None
    )
    seedvc_models: Path | None = (
        Path(os.environ["ARTIFEX_SEEDVC_MODELS"]).resolve()
        if os.environ.get("ARTIFEX_SEEDVC_MODELS") else None
    )
    foley_root: Path | None = (
        Path(os.environ["ARTIFEX_FOLEY_ROOT"]).resolve()
        if os.environ.get("ARTIFEX_FOLEY_ROOT") else None
    )
    foley_clip: Path | None = (
        Path(os.environ["ARTIFEX_FOLEY_CLIP"]).resolve()
        if os.environ.get("ARTIFEX_FOLEY_CLIP") else None
    )
    data_root: Path = Path(
        os.environ.get("ARTIFEX_DATA_ROOT")
        or Path(__file__).resolve().parents[3] / "storage" / "data"
    )
    archive_root: Path = Path(
        os.environ.get("ARTIFEX_ARCHIVE_ROOT") or "G:/Projetos_Arquivados/ARTIFEX"
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [f"http://{host}:{self.web_port}" for host in ("127.0.0.1", "localhost")]


settings = Settings()
