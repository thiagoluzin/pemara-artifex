from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import wave
from pathlib import Path
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from pydantic import ValidationError

from app.persistence.assets import Assets, asset_view, require_asset
from app.persistence.database import Database, utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import WAV

from .contracts import SONUS_ENGINE_ID, SONUS_PROFILE_ID, NarrationRequest
from .jobs import ACTIVE, Jobs
from .sonus_profile import SonusCanceled, SonusRegistry

MAX_DURATION = 120
MAX_SAMPLE_RATE = 48000
MAX_BYTES = MAX_DURATION * MAX_SAMPLE_RATE * 2 + 65536


def inspect_narration(path: Path) -> dict:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Narration exceeds its byte limit")
    with wave.open(str(path), "rb") as file:
        frames, sample_rate = file.getnframes(), file.getframerate()
        if (
            file.getcomptype() != "NONE"
            or file.getnchannels() != 1
            or file.getsampwidth() != 2
            or not 8000 <= sample_rate <= MAX_SAMPLE_RATE
            or not sample_rate // 10 <= frames <= MAX_DURATION * sample_rate
        ):
            raise ValueError("Unsupported narration format")
        content = file.readframes(frames)
    if len(content) != frames * 2:
        raise ValueError("Truncated narration")
    magnitudes = np.abs(np.frombuffer(content, dtype="<i2").astype(np.int32))
    if magnitudes.max() < 64:
        raise ValueError("Silent narration")
    return {
        "sampleRate": sample_rate,
        "sampleCount": frames,
        "channels": 1,
        "codec": "pcm_s16le",
        "waveform": [
            round(int(part.max()) / 32768, 4) for part in np.array_split(magnitudes, 96)
        ],
    }


class SonusRun:
    def __init__(self, database: Database, registry: SonusRegistry):
        self.database = database
        self.registry = registry
        self.jobs = Jobs(database)
        self.assets = Assets(database)

    def run(self, job: sqlite3.Row, worker_id: str) -> None:
        identifier = job["id"]
        if job["status"] in ACTIVE:
            # A local narration completes synchronously. An active row here was interrupted.
            self._stop(identifier, "INTERRUPTED", "SONUS_INTERRUPTED")
            return
        try:
            request = NarrationRequest.model_validate(
                json.loads(job["request_json"])["request"]
            )
            self.registry.select(request)
        except WorkspaceError as exc:
            self.jobs.wait(identifier, exc.code)
            return
        except (ValidationError, KeyError, ValueError):
            self.jobs.transition(
                identifier,
                {job["status"]},
                "FAILED",
                "FAILED",
                error="SONUS_SYNTHESIS_FAILED",
            )
            return
        if not self.jobs.dispatch(identifier, worker_id):
            return

        last_beat = monotonic()

        def keep_running() -> bool:
            nonlocal last_beat
            if monotonic() - last_beat >= 4:
                self.jobs.heartbeat(worker_id, os.getpid(), identifier)
                last_beat = monotonic()
            return not bool(self.jobs.raw(identifier)["cancel_requested"])

        stage = None
        failure = "ASSET_REGISTER_FAILED"
        try:
            stage = self.assets.stage(
                job["project_id"], f"Narracao-{identifier[:8]}.wav", WAV, None
            )
            failure = "SONUS_SYNTHESIS_FAILED"
            self.jobs.transition(identifier, ACTIVE, "RUNNING", "SONUS_SYNTHESIZING")
            self.registry.synthesize(request, stage.source, keep_running)
            if not self.jobs.verify(identifier):
                return
            failure = "SONUS_OUTPUT_INVALID"
            audio = inspect_narration(stage.source) | {
                "voiceId": request.voiceId,
                "locale": "pt-BR",
            }
            with stage.source.open("rb") as file:
                sha256 = hashlib.file_digest(file, "sha256").hexdigest()
            failure = "ASSET_REGISTER_FAILED"

            def finalize(conn, asset):
                receipt = {
                    "artifactId": asset["id"],
                    "jobId": identifier,
                    "kind": "audio",
                    "sha256": sha256,
                    "bytes": asset["sizeBytes"],
                    "mime": WAV.mime,
                    "durationSeconds": audio["sampleCount"] / audio["sampleRate"],
                    "engineId": SONUS_ENGINE_ID,
                    "engineVersion": str(sys.getwindowsversion().build)
                    if sys.platform == "win32"
                    else None,
                    "workflowId": SONUS_PROFILE_ID,
                    "workflowHash": None,
                    "modelIdentifiers": [],
                    "loraVersions": [],
                    "seed": None,
                    "createdAt": utc_now(),
                    "sourceAssetIds": [],
                    "sourceHashes": {},
                    "humanReviewStatus": "PENDING",
                    "previewUrl": asset["previewUrl"],
                    "thumbnailUrl": None,
                    "audio": audio,
                }
                if not self.jobs.complete_registered(conn, identifier, receipt):
                    raise SonusCanceled

            try:
                self.assets.register(
                    job["project_id"],
                    str(uuid5(NAMESPACE_URL, f"artifex:sonus:asset:{identifier}")),
                    stage,
                    sha256,
                    stage.source.stat().st_size,
                    job_id=identifier,
                    finalize=finalize,
                )
            except WorkspaceError as exc:
                if exc.code != "ASSET_DUPLICATE":
                    raise
                with self.database.transaction(write=True) as conn:
                    existing = require_asset(conn, exc.details["assetId"])
                    if (
                        existing["project_id"] != job["project_id"]
                        or existing["sha256"] != sha256
                    ):
                        raise
                    finalize(conn, asset_view(existing))
        except SonusCanceled:
            self.jobs.transition(identifier, ACTIVE, "CANCELED", "CANCELED")
        except (EOFError, OSError, ValueError, wave.Error, WorkspaceError):
            self._stop(identifier, "FAILED", failure)
        finally:
            if stage:
                stage.cleanup()

    def _stop(self, identifier: str, status: str, error: str) -> None:
        if self.jobs.raw(identifier)["cancel_requested"]:
            self.jobs.transition(identifier, ACTIVE, "CANCELED", "CANCELED")
        else:
            self.jobs.transition(identifier, ACTIVE, status, status, error=error)
