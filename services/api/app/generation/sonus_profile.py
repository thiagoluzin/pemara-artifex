from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from sys import platform
from time import monotonic

from app.persistence.database import utc_now
from app.workspace.errors import WorkspaceError

from .contracts import (
    SONUS_ENGINE_ID,
    SONUS_PROFILE_ID,
    SONUS_TEXT_LIMIT,
    NarrationRequest,
)

PROFILE = {
    "id": SONUS_PROFILE_ID,
    "name": "Narração em português brasileiro",
    "engineId": SONUS_ENGINE_ID,
    "mediaType": "audio",
    "mode": "narration",
    "locale": "pt-BR",
    "format": "wav",
    "maxTextCharacters": SONUS_TEXT_LIMIT,
    "speakingRate": {"min": 0.75, "max": 1.25, "default": 1.0},
}
SELECTION = {
    "engineId": SONUS_ENGINE_ID,
    "profileId": SONUS_PROFILE_ID,
    "selectionReason": "Narração pt-BR com voz instalada no Windows.",
}

VOICE_TOKENS = {
    "daniel": "MSTTS_V110_ptBR_DanielM",
    "maria": "MSTTS_V110_ptBR_MariaM",
}
SCRIPT = Path(__file__).resolve().parents[3] / "worker" / "sonus_windows.ps1"


class SonusCanceled(Exception):
    pass


class SonusRegistry:
    @property
    def configured(self) -> bool:
        try:
            self._command("voices")
        except OSError:
            return False
        return True

    @staticmethod
    def _command(action: str) -> list[str]:
        root = os.environ.get("SystemRoot")
        if platform != "win32" or not root:
            raise OSError("Windows Speech Synthesis unavailable")
        executable = Path(root) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        if not executable.is_file() or not SCRIPT.is_file():
            raise OSError("Windows Speech Synthesis unavailable")
        return [
            str(executable),
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(SCRIPT),
            "-Action",
            action,
        ]

    def voices(self) -> list[dict]:
        try:
            result = subprocess.run(
                self._command("voices"),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=6,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            installed = {
                item["token"]: item["name"] for item in json.loads(result.stdout)
            }
        except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError):
            return []
        return [
            {"id": key, "label": installed[token], "locale": "pt-BR"}
            for key, token in VOICE_TOKENS.items()
            if token in installed
        ]

    def check(self) -> dict:
        voices = self.voices()
        reasons = []
        if not voices:
            reasons.append("SONUS_VOICE_UNAVAILABLE")
        if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
            reasons.append("SONUS_MEDIA_TOOLS_UNAVAILABLE")
        return {
            "schemaVersion": "1.0",
            "id": SONUS_ENGINE_ID,
            "displayName": "Vozes do Windows",
            "mediaTypes": ["audio"],
            "modes": ["narration"],
            "status": "available" if not reasons else "disabled",
            "checkedAt": utc_now(),
            "reasons": reasons,
            "workflowId": SONUS_PROFILE_ID,
            "license": "Componente de síntese de fala instalado com o Windows",
            "capabilities": {
                "nativeMaxDurationSeconds": None,
                "nativeResolutions": [],
                "aspectRatios": [],
                "maxReferences": 0,
                "supportsLora": False,
                "supportsNativeAudio": True,
                "estimatedVramBytes": 0,
                "modesInfo": {"narration": {"voices": voices}},
            },
        }

    def select(self, request: NarrationRequest) -> dict:
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(
                409, manifest["reasons"][0], "A narração local está indisponível."
            )
        voices = manifest["capabilities"]["modesInfo"]["narration"]["voices"]
        if not any(voice["id"] == request.voiceId for voice in voices):
            raise WorkspaceError(
                409, "SONUS_VOICE_UNAVAILABLE", "A voz selecionada está indisponível."
            )
        return SELECTION

    def synthesize(
        self, request: NarrationRequest, output: Path, keep_running: Callable[[], bool]
    ) -> None:
        payload = json.dumps(
            {
                "voice": VOICE_TOKENS[request.voiceId],
                "text": request.text,
                "rate": request.rate,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        deadline = monotonic() + 45
        with subprocess.Popen(
            [*self._command("synthesize"), "-OutputPath", str(output)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as process:
            try:
                while keep_running() and monotonic() < deadline:
                    try:
                        process.communicate(payload, timeout=0.5)
                    except subprocess.TimeoutExpired:
                        payload = None
                        continue
                    if process.returncode:
                        raise OSError("Windows Speech Synthesis failed")
                    return
                if monotonic() >= deadline:
                    raise TimeoutError("Windows Speech Synthesis timed out")
                raise SonusCanceled
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate()
