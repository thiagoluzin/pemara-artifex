from __future__ import annotations

import hashlib
import json
import math
import shutil
import sqlite3
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import settings
from app.persistence.assets import Assets, require_asset
from app.persistence.database import utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import MEDIA_BY_MIME, _input_options

from .contracts import SEEDVC_ENGINE_ID, SEEDVC_PROFILE_ID, ConversionRequest
from .sonus_profile import CREATE_NO_WINDOW, prepare_reference, run_local_voice_worker
from .sonus_references import VoiceReference

SCRIPT = Path(__file__).resolve().parents[3] / "worker" / "sonus_seedvc_runtime.py"
ADAPTER_HASHES = {
    "voice_conversion_runtime.py": "578032a11218211131a42239357fca7afdaf06b9db9e9418e86bff6e3a2bfe8a",
    "voice_conversion_media.py": "785d3cf14aa38c3e6f41f4dd3b4d05d5d63c0f3788ace1c881c119b4a017b92f",
    "voice_conversion_contract.py": "c40e7f0555bedc215cf2dc920f1455c58ab0fe49f1cfbb4c4cc12fafe8f08412",
    "voice_studio_runtime.py": "7dadbe031b1b7249e61c906675b9c1bc80c0efbaea82ad5552077e06f7ff2ae5",
}
MODEL_SHA = "39b79042fd5560a1c642ac96cef451dbc81c08880f85e9c4b92b685add60f500"
PROFILE = {
    "id": SEEDVC_PROFILE_ID,
    "engineId": SEEDVC_ENGINE_ID,
    "name": "Troca de voz sincronizada",
    "mediaType": "audio",
    "maxDurationSeconds": 300,
    "referenceMaxSeconds": 30,
}


@dataclass(frozen=True)
class ConversionSource:
    id: str
    path: Path
    sha256: str
    media: dict


def conversion_source(conn: sqlite3.Connection, library: Assets, project_id: str, asset_id: str) -> ConversionSource:
    asset = require_asset(conn, asset_id)
    media_type = MEDIA_BY_MIME.get(asset["mime"])
    if asset["project_id"] != project_id or not media_type or media_type.kind not in ("audio", "video"):
        raise WorkspaceError(422, "VOICE_SOURCE_INVALID", "Escolha um vídeo ou áudio da biblioteca deste projeto.")
    path = library.source(asset)
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", *_input_options(media_type), "-show_entries",
                "format=duration,start_time:stream=index,codec_type,codec_name,duration,start_time,channels:stream_tags=language",
                "-of", "json", str(path),
            ], capture_output=True, timeout=12, check=True, creationflags=CREATE_NO_WINDOW,
        )
        data = json.loads(result.stdout)
        video = next((stream for stream in data["streams"] if stream["codec_type"] == "video"), None)
        duration = float((video or {}).get("duration") or data["format"]["duration"])
        origin = float((video or {}).get("start_time") or data["format"].get("start_time") or 0)
        tracks = [
            {"index": stream["index"], "channels": stream.get("channels"), "language": stream.get("tags", {}).get("language", ""),
             "offsetSeconds": float(stream.get("start_time") or 0) - origin}
            for stream in data["streams"] if stream["codec_type"] == "audio" and stream["index"] <= 255
        ]
        if not (0 < duration <= 300 and math.isfinite(origin) and tracks and all(abs(track["offsetSeconds"]) <= 300 for track in tracks)):
            raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise WorkspaceError(422, "VOICE_SOURCE_INVALID", "Use um vídeo ou áudio com faixa de som e até cinco minutos.") from exc
    media = {"duration": duration, "samples": round(duration * 44100), "sampleRate": 44100, "timelineOrigin": origin, "hasVideo": bool(video), "tracks": tracks}
    return ConversionSource(asset_id, path, asset["sha256"], media)


class SeedVCRegistry:
    @property
    def configured(self) -> bool:
        return bool(settings.seedvc_adapter and settings.seedvc_cli and settings.seedvc_models and settings.drama3_source)

    def check(self) -> dict:
        reasons = []
        if not self.configured:
            reasons.append("SEEDVC_RUNTIME_NOT_CONFIGURED")
        elif not self._ready():
            reasons.append("SEEDVC_RUNTIME_UNVERIFIED")
        return {
            "schemaVersion": "1.0", "id": SEEDVC_ENGINE_ID, "displayName": "Seed-VC local",
            "mediaTypes": ["audio"], "modes": ["voice_conversion"], "checkedAt": utc_now(),
            "status": "disabled" if reasons else "available", "reasons": reasons, "workflowId": SEEDVC_PROFILE_ID,
            "capabilities": {
                "nativeMaxDurationSeconds": 300, "nativeResolutions": [], "aspectRatios": [],
                "maxReferences": 1, "supportsLora": False, "supportsNativeAudio": True,
            },
        }

    def _ready(self) -> bool:
        try:
            return bool(
                settings.seedvc_cli.is_file() and SCRIPT.is_file()
                and (settings.drama3_source / ".venv/Scripts/python.exe").is_file()
                and (settings.seedvc_models / "seed-vc-mlx-f16.gguf").is_file()
                and shutil.which("nvidia-smi") and shutil.which("ffmpeg") and shutil.which("ffprobe")
                and all(hashlib.sha256((settings.seedvc_adapter / name).read_bytes()).hexdigest() == digest for name, digest in ADAPTER_HASHES.items())
            )
        except OSError:
            return False

    def select(self, request: ConversionRequest) -> dict:
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(409, manifest["reasons"][0], "O conversor Seed-VC está indisponível.")
        if request.preserveBackground and not self.background_ready():
            raise WorkspaceError(409, "SEEDVC_SEPARATOR_UNAVAILABLE", "O separador de voz e fundo está indisponível.")
        return {"engineId": SEEDVC_ENGINE_ID, "profileId": SEEDVC_PROFILE_ID, "selectionReason": "Troca de voz sincronizada pelo Seed-VC local."}

    def background_ready(self) -> bool:
        return bool(self.configured and (settings.seedvc_models / "htdemucs-f16.gguf").is_file())

    def synthesize(self, request: ConversionRequest, source: ConversionSource, reference: VoiceReference, output: Path,
                   keep_running: Callable[[], bool], *, seed: int) -> dict:
        with TemporaryDirectory(prefix="seedvc-", dir=output.parent.parent, ignore_cleanup_errors=True) as scratch:
            root = Path(scratch)
            job = root / "jobs" / str(request.requestId)
            job.mkdir(parents=True)
            media = root / "media" / source.id / f"source{source.path.suffix}"
            media.parent.mkdir(parents=True)
            shutil.copyfile(source.path, media)
            prepare_reference(reference, job / "reference.wav")
            reference_hash = hashlib.sha256((job / "reference.wav").read_bytes()).hexdigest()
            (job / "request.json").write_text(json.dumps({
                "schema": "pemara-voice-conversion-v1", "id": job.name,
                "source": source.media | {"sha256": source.sha256, "file": media.name},
                "reference": {"authorized": True, "sha256": reference_hash},
                "settings": {"mediaId": source.id, "audioTrack": request.audioTrack, "preserveBackground": request.preserveBackground, "seed": seed},
            }), encoding="utf-8")
            python = settings.drama3_source / ".venv/Scripts/python.exe"
            run_local_voice_worker([str(python), "-B", str(SCRIPT), str(settings.seedvc_adapter), str(settings.seedvc_cli), str(settings.seedvc_models), str(job)], job, keep_running, timeout=900)
            result = json.loads((job / "result.json").read_text(encoding="utf-8"))
            if (result.get("modelSha256") != MODEL_SHA or result.get("sourceSha256") != source.sha256
                or result.get("referenceSha256") != reference_hash or result.get("sourceSamples") != source.media["samples"]
                or result.get("outputSamples") != source.media["samples"] or result.get("timeStretch") is not False):
                raise ValueError("Seed-VC receipt does not match the authorized source timeline")
            shutil.copyfile(job / "speech.wav", output)
            return result
