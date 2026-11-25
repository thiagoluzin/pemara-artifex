from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Callable
from pathlib import Path
from time import monotonic

from app.config import settings
from app.persistence.database import utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, _input_options

from .contracts import SONUS_ENGINE_ID, SONUS_PROFILE_ID, SONUS_TEXT_LIMIT, NarrationRequest
from .sonus_references import VoiceReference

RUNTIME_VERSION = "0.2.1"
SCRIPT = Path(__file__).resolve().parents[3] / "worker" / "sonus_drama3_runtime.py"
GPU_RESERVE_MIB = 16 * 1024
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PROFILE = {
    "id": SONUS_PROFILE_ID,
    "name": "Drama 3 · Português brasileiro",
    "engineId": SONUS_ENGINE_ID,
    "mediaType": "audio",
    "locale": "pt-BR",
    "format": "wav",
    "maxTextCharacters": SONUS_TEXT_LIMIT,
    "sampleRate": 44100,
}
PRESETS = {
    "narrador": (
        "Narrador",
        "Leitura envolvente, com pausas naturais.",
        "[warm storytelling, calm and clear, Brazilian Portuguese]",
        0.72,
        0.82,
    ),
    "locutor": (
        "Locutor",
        "Dicção marcada e voz projetada para anúncios.",
        "[professional announcer, projected voice and crisp diction, Brazilian Portuguese]",
        0.72,
        0.82,
    ),
    "grave": (
        "Voz grave",
        "Interpretação mais grave, pausada e com presença.",
        "[deep resonant voice, serious and measured, Brazilian Portuguese]",
        0.76,
        0.85,
    ),
    "entusiasmado": (
        "Entusiasmado",
        "Interpretação animada, com energia e ênfase.",
        "[enthusiastic, lively, energetic announcer, Brazilian Portuguese]",
        0.81,
        0.89,
    ),
}
SELECTION = {
    "engineId": SONUS_ENGINE_ID,
    "profileId": SONUS_PROFILE_ID,
    "selectionReason": "Síntese e clonagem com Fish Audio Drama 3 local.",
}


def presets() -> list[dict]:
    return [
        {"id": identifier, "label": spec[0], "description": spec[1]}
        for identifier, spec in PRESETS.items()
    ]


def recipe(request: NarrationRequest, seed: int, reference: VoiceReference | None) -> dict:
    _, _, direction, temperature, top_p = PRESETS[request.presetId]
    return {
        "prompt": f"{direction} {request.text}",
        "seed": seed,
        "temperature": temperature,
        "topP": top_p,
        "maxFrames": max(384, min(2500, 4 * len(request.text) + 128)),
        **({"referenceText": reference.transcript} if reference else {}),
    }


class SonusCanceled(Exception):
    pass


class SonusRegistry:
    def __init__(self, source: Path | None = None, models: Path | None = None):
        self.source = source or settings.drama3_source
        self.models = models or settings.drama3_models

    @property
    def configured(self) -> bool:
        return bool(self.source and self.models)

    @property
    def python(self) -> Path:
        return self.source / ".venv/Scripts/python.exe"

    def check(self) -> dict:
        reasons = []
        if not self.configured:
            reasons.append("SONUS_RUNTIME_NOT_CONFIGURED")
        elif not (
            SCRIPT.is_file()
            and self.python.is_file()
            and (self.source / "fish_drama3/web_service.py").is_file()
            and (self.models / "model/manifest.json").is_file()
            and (self.models / "model/model.gguf").is_file()
            and (self.models / "codec/manifest.json").is_file()
            and (self.models / "codec/codec.gguf").is_file()
        ):
            reasons.append("SONUS_RUNTIME_MISSING")
        elif not shutil.which("nvidia-smi") or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            reasons.append("SONUS_TOOLS_UNAVAILABLE")
        return {
            "schemaVersion": "1.0",
            "id": SONUS_ENGINE_ID,
            "displayName": "Fish Audio Drama 3 local",
            "mediaTypes": ["audio"],
            "modes": ["narration", "voice_clone"],
            "status": "available" if not reasons else "disabled",
            "checkedAt": utc_now(),
            "reasons": reasons,
            "workflowId": SONUS_PROFILE_ID,
            "license": "Fish Audio Community License e Fish Audio Research License para o codec instalado",
            "capabilities": {
                "nativeMaxDurationSeconds": None,
                "nativeResolutions": [],
                "aspectRatios": [],
                "maxReferences": 1,
                "supportsLora": False,
                "supportsNativeAudio": True,
                "modesInfo": {"narration": {"presets": presets()}},
            },
        }

    def select(self, request: NarrationRequest) -> dict:
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(409, manifest["reasons"][0], "O Drama 3 local está indisponível.")
        return SELECTION

    def synthesize(
        self, request: NarrationRequest, output: Path, keep_running: Callable[[], bool],
        *, seed: int, reference: VoiceReference | None,
    ) -> dict:
        with tempfile.TemporaryDirectory(prefix="drama3-", dir=output.parent.parent, ignore_cleanup_errors=True) as scratch:
            job = Path(scratch)
            if reference:
                prepare_reference(reference, job / "reference.wav")
            (job / "request.json").write_text(
                json.dumps(recipe(request, seed, reference), ensure_ascii=False), encoding="utf-8"
            )
            run_local_voice_worker(
                [str(self.python), "-B", str(SCRIPT), str(self.source), str(self.models), str(job)],
                job, keep_running, timeout=550,
            )
            result = json.loads((job / "result.json").read_text(encoding="utf-8"))
            if result.get("version") != RUNTIME_VERSION or result.get("finishReason") != "eos":
                raise ValueError("Drama 3 output is incomplete")
            shutil.copyfile(job / "speech.wav", output)
            return result


def run_local_voice_worker(command: list[str], job: Path, keep_running: Callable[[], bool], *, timeout: int) -> None:
    env = os.environ | {
        "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1", "PYTHONUTF8": "1",
    }
    deadline = monotonic() + timeout
    if not keep_running():
        raise SonusCanceled
    with subprocess.Popen(
        command, cwd=job, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW,
    ) as process:
        try:
            while process.poll() is None:
                if not keep_running():
                    raise SonusCanceled
                if monotonic() >= deadline:
                    raise TimeoutError("Local voice worker timed out")
                try:
                    process.wait(timeout=0.75)
                except subprocess.TimeoutExpired:
                    continue
            if process.returncode != 0:
                raise OSError("Local voice worker failed")
        finally:
            if process.poll() is None:
                stop_worker(process, job)


def stop_worker(process: subprocess.Popen, job: Path) -> None:
    (job / "cancel.flag").touch()
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        # The native worker is a child of this exact, still-owned process.
        subprocess.run(
            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=10, creationflags=CREATE_NO_WINDOW, check=False,
        )
        process.wait(timeout=10)


def prepare_reference(reference: VoiceReference, output: Path) -> None:
    with reference.path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != reference.sha256:
            raise ValueError("Reference bytes changed")
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror",
            *_input_options(MEDIA_BY_MIME[reference.mime]), "-i", str(reference.path),
            "-map", "0:a:0", "-t", "61", "-threads", "1", "-ac", "1", "-ar", "44100",
            "-c:a", "pcm_s16le", "-n", str(output),
        ],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=25, creationflags=CREATE_NO_WINDOW, check=True,
    )
    with wave.open(str(output), "rb") as recording:
        if not 44100 <= recording.getnframes() <= 60 * 44100:
            raise ValueError("Voice reference duration is invalid")
