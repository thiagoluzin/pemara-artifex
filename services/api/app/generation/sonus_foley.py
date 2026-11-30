"""Local Foley and sound-effect generation via isolated MMAudio 44.1 kHz runtime."""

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

from .contracts import FOLEY_ENGINE_ID, FOLEY_PROFILE_ID, FOLEY_PROMPT_LIMIT, FoleyRequest
from .sonus_profile import CREATE_NO_WINDOW, run_local_voice_worker

SCRIPT = Path(__file__).resolve().parents[3] / "worker" / "sonus_foley_runtime.py"
MODEL_FILE = "mmaudio_large_44k_v2.pth"
MODEL_SHA = "a6bf693424fbd4ce0244fff8c412347714d5ac586e28dbeffadfa0f2b647af74"
PROFILE = {
    "id": FOLEY_PROFILE_ID,
    "engineId": FOLEY_ENGINE_ID,
    "name": "MMAudio · Foley e SFX 44,1 kHz",
    "mediaType": "audio",
    "format": "wav",
    "maxPromptCharacters": FOLEY_PROMPT_LIMIT,
    "minDurationSeconds": 1,
    "maxDurationSeconds": 15,
    "sampleRate": 44100,
}


@dataclass(frozen=True)
class FoleyVideoSource:
    id: str
    path: Path
    sha256: str
    duration: float


def foley_video_source(
    conn: sqlite3.Connection, library: Assets, project_id: str, asset_id: str
) -> FoleyVideoSource:
    asset = require_asset(conn, asset_id)
    media_type = MEDIA_BY_MIME.get(asset["mime"])
    if asset["project_id"] != project_id or not media_type or media_type.kind != "video":
        raise WorkspaceError(422, "FOLEY_SOURCE_INVALID", "Escolha um vídeo da biblioteca deste projeto.")
    path = library.source(asset)
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                *_input_options(media_type),
                "-show_entries",
                "format=duration:stream=codec_type,duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            timeout=12,
            check=True,
            creationflags=CREATE_NO_WINDOW,
        )
        data = json.loads(result.stdout)
        video = next((stream for stream in data["streams"] if stream["codec_type"] == "video"), None)
        if not video:
            raise ValueError
        duration = float(video.get("duration") or data["format"]["duration"])
        if not (0.5 <= duration <= 300 and math.isfinite(duration)):
            raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise WorkspaceError(422, "FOLEY_SOURCE_INVALID", "Use um vídeo válido de até cinco minutos.") from exc
    return FoleyVideoSource(asset_id, path, asset["sha256"], duration)


class FoleyRegistry:
    def __init__(self, root: Path | None = None, clip: Path | None = None):
        self.root = root or settings.foley_root
        self.clip = clip or settings.foley_clip or (self.root.parent / "clip" if self.root else None)

    @property
    def configured(self) -> bool:
        return bool(self.root and self.clip)

    @property
    def python(self) -> Path:
        return self.root / ".venv/Scripts/python.exe"

    def check(self) -> dict:
        reasons: list[str] = []
        if not self.configured:
            reasons.append("SONUS_SFX_ENGINE_UNAVAILABLE")
        elif not self._files_ready():
            reasons.append("SONUS_FOLEY_RUNTIME_MISSING")
        elif not (shutil.which("nvidia-smi") and shutil.which("ffmpeg") and shutil.which("ffprobe")):
            reasons.append("SONUS_TOOLS_UNAVAILABLE")
        return {
            "schemaVersion": "1.0",
            "id": FOLEY_ENGINE_ID,
            "displayName": "MMAudio local · Foley e SFX",
            "mediaTypes": ["audio"],
            "modes": ["sfx", "video_foley"],
            "checkedAt": utc_now(),
            "status": "disabled" if reasons else "available",
            "reasons": reasons,
            "workflowId": FOLEY_PROFILE_ID,
            "license": "MIT License · MMAudio / Synchformer e Apache-2.0 · DFN5B-CLIP",
            "capabilities": {
                "nativeMaxDurationSeconds": 15,
                "nativeResolutions": [],
                "aspectRatios": [],
                "maxReferences": 1,
                "supportsLora": False,
                "supportsNativeAudio": True,
            },
        }

    def _files_ready(self) -> bool:
        try:
            return bool(
                SCRIPT.is_file()
                and self.python.is_file()
                and (self.root / "weights" / MODEL_FILE).is_file()
                and (self.root / "ext_weights/v1-44.pth").is_file()
                and (self.root / "ext_weights/synchformer_state_dict.pth").is_file()
                and (self.clip / "open_clip_config.json").is_file()
                and (self.clip / "open_clip_pytorch_model.bin").is_file()
            )
        except OSError:
            return False

    def select(self, request: FoleyRequest) -> dict:
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(409, manifest["reasons"][0], "O gerador de Foley/SFX local está indisponível.")
        return {
            "engineId": FOLEY_ENGINE_ID,
            "profileId": FOLEY_PROFILE_ID,
            "selectionReason": "Foley e efeitos sonoros com MMAudio local.",
        }

    def synthesize(
        self,
        request: FoleyRequest,
        output: Path,
        keep_running: Callable[[], bool],
        *,
        seed: int,
        source: FoleyVideoSource | None = None,
    ) -> dict:
        with TemporaryDirectory(prefix="foley-", dir=output.parent.parent, ignore_cleanup_errors=True) as scratch:
            job = Path(scratch)
            video_name = None
            if source:
                video_name = f"source{source.path.suffix}"
                shutil.copyfile(source.path, job / video_name)
                if hashlib.sha256((job / video_name).read_bytes()).hexdigest() != source.sha256:
                    raise ValueError("Source video bytes changed")
            (job / "request.json").write_text(
                json.dumps(
                    {
                        "prompt": request.prompt,
                        "negativePrompt": request.negativePrompt,
                        "durationSeconds": request.durationSeconds,
                        "seed": seed,
                        "video": video_name,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            run_local_voice_worker(
                [str(self.python), "-B", str(SCRIPT), str(self.root), str(self.clip), str(job)],
                job,
                keep_running,
                timeout=600,
            )
            result = json.loads((job / "result.json").read_text(encoding="utf-8"))
            out_wav = job / "foley.wav"
            actual_sha = hashlib.sha256(out_wav.read_bytes()).hexdigest()
            if result.get("wavSha256") != actual_sha:
                raise ValueError("Foley output receipt mismatch")
            shutil.copyfile(out_wav, output)
            return result
