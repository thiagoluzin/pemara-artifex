from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
from functools import lru_cache
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.persistence.assets import Assets, asset_view, require_asset
from app.persistence.database import utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import WAV

from .comfy import ComfyClient, ComfyError
from .contracts import MusicRequest
from .jobs import Jobs
from .registry import _options, graph_hash
from .music_production import ace_ready, composer_ready
from .sonus_profile import SonusCanceled
from .sonus_run import inspect_speech

ENGINE = "yue2_local"
MODEL = "yue2_3b_int8_convrot.safetensors"
MODEL_SHA = "96fe199377309001ed8cd26a944baeee8cc31a20ba7c36d1d3c0a7e1f4149db6"
PROFILE = {
    "id": "music_yue2_v1",
    "engineId": ENGINE,
    "name": "YuE2 · composição local",
    "minDurationSeconds": 6,
    "maxDurationSeconds": 120,
}
ACE = "ace_step_local"
ACE_PROFILE = {
    "id": "music_ace_turbo_v1",
    "engineId": ACE,
    "name": "ACE-Step 1.5 Turbo",
    "minDurationSeconds": 10,
    "maxDurationSeconds": 120,
}
GENRES = {
    "heavy_metal": "Heavy Metal",
    "thrash_metal": "Thrash Metal",
    "punk_rock": "Punk Rock",
    "death_metal": "Death Metal",
    "from_prompt": "Personalizado",
}
VRAM_MIN = 22 * 1024**3
RAM_MIN = 6 * 1024**3


def workflow(style: str, lyrics: str, seconds: int, seed: int, identifier: str) -> dict:
    def node(kind, **inputs):
        return {"class_type": kind, "inputs": inputs}

    return {
        "1": node("CheckpointLoaderSimple", ckpt_name=MODEL),
        "2": node(
            "YuE2GenerateMusic",
            clip=["1", 1],
            style=style,
            lyrics=lyrics or "[Instrumental]",
            abc=["8", 0],
            mode="full",
            max_duration=seconds,
            seed=seed,
            temperature=1.0,
            top_p=0.95,
            top_k=100,
            repetition_penalty=1.2,
        ),
        "3": node("ConditioningZeroOut", conditioning=["2", 0]),
        "4": node("EmptyYuE2LatentAudio", seconds=["2", 1], batch_size=1),
        "5": node(
            "KSampler",
            model=["1", 0],
            positive=["2", 0],
            negative=["3", 0],
            latent_image=["4", 0],
            seed=seed,
            steps=32,
            cfg=1.0,
            sampler_name="dpm_2",
            scheduler="sgm_uniform",
            denoise=1.0,
        ),
        "6": node("VAEDecodeAudio", samples=["5", 0], vae=["1", 2]),
        "8": node(
            "YuE2GenerateABC",
            clip=["1", 1],
            style=style,
            lyrics=lyrics or "[Instrumental]",
            seed=seed,
            mode="full",
            max_abc_tokens=8192,
            temperature=0.7,
            top_p=0.9,
            top_k=30,
            repetition_penalty=1.005,
            penalty_window=100,
        ),
        "7": node(
            "SaveAudio", audio=["6", 0], filename_prefix=f"artifex/{identifier}/result"
        ),
    }


def job_graph(job: sqlite3.Row) -> dict:
    data = json.loads(job["request_json"])
    request = MusicRequest.model_validate(data["request"])
    song = data["composition"]
    return workflow(
        song["caption"],
        song["lyrics"],
        request.durationSeconds,
        data["seed"],
        job["id"],
    )


@lru_cache(maxsize=4)
def model_matches(path: Path, size: int, mtime_ns: int) -> bool:
    if size != 3960938800:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == MODEL_SHA


class MusicRegistry:
    def __init__(self, client: ComfyClient | None):
        self.client = client

    def check(self, engine=ENGINE) -> dict:
        if engine == ACE:
            manifest = self._manifest(ACE)
            if (
                not ace_ready()
                or self.client is None
                or not shutil.which("ffmpeg")
                or not shutil.which("ffprobe")
            ):
                manifest.update(status="disabled", reasons=["MUSIC_ACE_UNAVAILABLE"])
            else:
                try:
                    self.client.runtime()
                except ComfyError as exc:
                    manifest.update(status="unknown", reasons=[exc.code])
            return manifest
        return self._manifest(engine)

    def _manifest(self, engine) -> dict:
        graph = workflow("", "", 12, 0, "<jobId>")
        status, reasons = self._status(graph) if engine == ENGINE else ("available", [])
        if status == "available" and not composer_ready():
            status, reasons = "disabled", ["MUSIC_QWEN_UNAVAILABLE"]
        return {
            "schemaVersion": "1.0",
            "id": engine,
            "displayName": "YuE2 local" if engine == ENGINE else "ACE-Step 1.5 Turbo",
            "mediaTypes": ["audio"],
            "modes": ["music"],
            "status": status,
            "reasons": reasons,
            "checkedAt": utc_now(),
            "modelRefs": [MODEL] if engine == ENGINE else ["acestep-v15-turbo"],
            "baseFamily": engine,
            "workflowId": (PROFILE if engine == ENGINE else ACE_PROFILE)["id"],
            "workflowHash": graph_hash(graph) if engine == ENGINE else None,
            "license": "CC BY-NC 4.0" if engine == ENGINE else "MIT (ACE-Step 1.5)",
            "nodeRequirements": [n["class_type"] for n in graph.values()]
            if engine == ENGINE
            else [],
            "capabilities": {
                "nativeMaxDurationSeconds": 900 if engine == ENGINE else 600,
                "nativeResolutions": [],
                "aspectRatios": [],
                "maxReferences": 0,
                "supportsLora": False,
                "estimatedVramBytes": VRAM_MIN,
            },
        }

    def _status(self, graph):
        if self.client is None:
            return "disabled", ["ADAPTERS_NOT_CONFIGURED"]
        try:
            self.client.runtime()
            path = self.client.root / "models" / "checkpoints" / MODEL
            if not path.is_file() or not model_matches(
                path.resolve(), path.stat().st_size, path.stat().st_mtime_ns
            ):
                return "missing_model", [MODEL]
            for item in graph.values():
                kind = item["class_type"]
                node = self.client.node(kind)
                inputs = node.get("input", {})
                if (
                    not node
                    or node.get("api_node")
                    or not item["inputs"].keys()
                    <= (inputs.get("required", {}) | inputs.get("optional", {})).keys()
                ):
                    return "missing_nodes", [kind]
                if kind == "CheckpointLoaderSimple" and MODEL not in _options(
                    node, "ckpt_name"
                ):
                    return "missing_model", [MODEL]
            if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
                return "disabled", ["SONUS_MEDIA_TOOLS_UNAVAILABLE"]
            return "available", []
        except ComfyError as exc:
            return "unknown", [exc.code]
        except (OSError, KeyError, TypeError, ValueError):
            return "unknown", ["COMFY_REQUIREMENTS_UNVERIFIED"]

    def select(self, request):
        profile = PROFILE if request.profileId == PROFILE["id"] else ACE_PROFILE
        engine = profile["engineId"]
        if self.check(engine)["status"] != "available":
            raise WorkspaceError(
                409,
                "MUSIC_UNAVAILABLE",
                "O compositor ou motor de música selecionado está indisponível.",
            )
        return {
            "engineId": engine,
            "profileId": profile["id"],
            "selectionReason": "Motor escolhido em Música.",
        }


def register_music(assets: Assets, jobs: Jobs, job, content: bytes, version: str):
    data = json.loads(job["request_json"])
    request = MusicRequest.model_validate(data["request"])
    identifier = job["id"]
    if not content.startswith(b"fLaC"):
        raise ValueError("FLAC inválido")
    stage = assets.stage(job["project_id"], f"Música-{identifier[:8]}.wav", WAV, None)
    try:
        # Decode only the local Comfy output, with a duration guard and a bounded artifact.
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "pipe",
                "-f",
                "flac",
                "-i",
                "pipe:0",
                "-map",
                "0:a:0",
                "-map_metadata",
                "-1",
                "-t",
                str(request.durationSeconds + 2),
                "-ac",
                "2",
                "-ar",
                "44100",
                "-c:a",
                "pcm_s16le",
                "-f",
                "wav",
                str(stage.source),
            ],
            input=content,
            capture_output=True,
            check=True,
            timeout=45,
        )
        audio = inspect_speech(
            stage.source, channels=2, max_duration=request.durationSeconds + 1
        )
        with stage.source.open("rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()

        def finalize(conn, asset):
            receipt = {
                "music": {
                    "genre": request.genre,
                    "composer": data["composition"]["writer_model"],
                    "plan": data["composition"]["production_plan"],
                    "lyrics": data["composition"]["lyrics"],
                },
                "artifactId": asset["id"],
                "jobId": identifier,
                "kind": "audio",
                "engineId": job["engine_id"],
                "sha256": sha,
                "mime": WAV.mime,
                "bytes": asset["sizeBytes"],
                "audio": audio,
                "durationSeconds": audio["sampleCount"] / audio["sampleRate"],
                "engineVersion": version,
                "workflowId": request.profileId,
                "workflowHash": graph_hash(job_graph(job))
                if job["engine_id"] == ENGINE
                else None,
                "modelIdentifiers": [MODEL]
                if job["engine_id"] == ENGINE
                else ["acestep-v15-turbo"],
                "modelRevision": MODEL_SHA if job["engine_id"] == ENGINE else version,
                "seed": data["seed"],
                "loraVersions": [],
                "sourceAssetIds": [],
                "createdAt": utc_now(),
                "humanReviewStatus": "PENDING",
                "previewUrl": asset["previewUrl"],
                "thumbnailUrl": None,
            }
            if not jobs.complete_registered(conn, identifier, receipt):
                raise SonusCanceled

        try:
            assets.register(
                job["project_id"],
                str(uuid5(NAMESPACE_URL, f"artifex:music:{identifier}")),
                stage,
                sha,
                stage.source.stat().st_size,
                job_id=identifier,
                finalize=finalize,
            )
        except WorkspaceError as exc:
            if exc.code != "ASSET_DUPLICATE":
                raise
            with jobs.database.transaction(write=True) as conn:
                row = require_asset(conn, exc.details["assetId"])
                if row["project_id"] != job["project_id"] or row["sha256"] != sha:
                    raise
                finalize(conn, asset_view(row))
    finally:
        stage.cleanup()
