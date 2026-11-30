from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import wave
from pathlib import Path
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from app.persistence.assets import Assets, asset_view, require_asset
from app.persistence.database import Database, utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import WAV

from .contracts import FOLEY_ENGINE_ID, SEEDVC_ENGINE_ID, SONUS_ENGINE_ID, ConversionRequest, FoleyRequest, NarrationRequest
from .jobs import ACTIVE, QUEUED, Jobs
from .sonus_foley import FoleyRegistry, foley_video_source
from .sonus_profile import GPU_RESERVE_MIB, SonusCanceled, SonusRegistry
from .sonus_references import VoiceReference, require_voice_reference
from .sonus_seedvc import SeedVCRegistry, conversion_source

MAX_RATE = 44100


def inspect_speech(path: Path, *, channels: int, max_duration: int) -> dict:
    if path.stat().st_size > max_duration * MAX_RATE * channels * 2 + 65536:
        raise ValueError("Output exceeds the qualified byte limit")
    with wave.open(str(path), "rb") as file:
        frames, sample_rate = file.getnframes(), file.getframerate()
        if (
            file.getcomptype() != "NONE"
            or file.getnchannels() != channels
            or file.getsampwidth() != 2
            or sample_rate != MAX_RATE
            or not sample_rate // 10 <= frames <= max_duration * sample_rate
        ):
            raise ValueError("Unsupported output audio format")
        content = file.readframes(frames)
    if len(content) != frames * channels * 2:
        raise ValueError("Truncated speech")
    magnitudes = np.abs(np.frombuffer(content, dtype="<i2").astype(np.int32)).reshape(-1, channels)
    if magnitudes.max() < 64:
        raise ValueError("Silent speech")
    return {
        "sampleRate": sample_rate, "sampleCount": frames, "channels": channels, "codec": "pcm_s16le",
        "waveform": [round(int(part.max()) / 32768, 4) for part in np.array_split(magnitudes, 96)],
    }


class SonusRun:
    def __init__(self, database: Database, registry: SonusRegistry, seedvc: SeedVCRegistry, foley: FoleyRegistry | None = None):
        self.database = database
        self.registry = registry
        self.seedvc = seedvc
        self.foley = foley or FoleyRegistry()
        self.jobs = Jobs(database)
        self.assets = Assets(database)

    def _reference(self, conn: sqlite3.Connection, request: NarrationRequest | ConversionRequest | FoleyRequest) -> VoiceReference | None:
        if isinstance(request, (NarrationRequest, ConversionRequest)) and request.voiceProfileId:
            return require_voice_reference(
                conn, self.assets, str(request.projectId), str(request.voiceProfileId),
                conversion=isinstance(request, ConversionRequest),
            )
        return None

    def run(self, job: sqlite3.Row, worker_id: str, free_mib: int | None) -> None:
        identifier = job["id"]
        engine = job["engine_id"]
        if engine not in {SONUS_ENGINE_ID, SEEDVC_ENGINE_ID, FOLEY_ENGINE_ID}:
            self.jobs.transition(identifier, ACTIVE | QUEUED, "INTERRUPTED", "SONUS_ENGINE_RETIRED", error="SONUS_ENGINE_RETIRED")
            return
        if job["status"] in ACTIVE:
            self._stop(identifier, "INTERRUPTED", "SONUS_INTERRUPTED")
            return
        conversion = engine == SEEDVC_ENGINE_ID
        foley = engine == FOLEY_ENGINE_ID
        registry = self.seedvc if conversion else self.foley if foley else self.registry
        contract = ConversionRequest if conversion else FoleyRequest if foley else NarrationRequest
        try:
            payload = json.loads(job["request_json"])
            request = contract.model_validate(payload["request"])
            registry.select(request)
        except WorkspaceError as exc:
            self.jobs.wait(identifier, exc.code)
            return
        except (KeyError, ValueError):
            self.jobs.transition(identifier, QUEUED, "FAILED", "FAILED", error="SONUS_SYNTHESIS_FAILED")
            return
        if free_mib is None:
            self.jobs.wait(identifier, "GPU_UNVERIFIED")
            return
        if free_mib < (10 * 1024 if (conversion or foley) else GPU_RESERVE_MIB):
            self.jobs.wait(identifier, "SONUS_GPU_BUSY")
            return
        try:
            with self.database.transaction() as conn:
                reference = self._reference(conn, request)
                source = (
                    conversion_source(conn, self.assets, job["project_id"], str(request.sourceAssetId))
                    if conversion
                    else foley_video_source(conn, self.assets, job["project_id"], str(request.sourceAssetId))
                    if foley and request.sourceAssetId
                    else None
                )
            if conversion and source and request.audioTrack not in {item["index"] for item in source.media["tracks"]}:
                raise WorkspaceError(422, "VOICE_SOURCE_INVALID", "A faixa de áudio selecionada está indisponível.")
        except WorkspaceError as exc:
            status = "CANCELED" if exc.code == "VOICE_CONSENT_REQUIRED" else "FAILED"
            self.jobs.transition(identifier, QUEUED, status, exc.code, error=exc.code)
            return
        if not self.jobs.dispatch(identifier, worker_id):
            return

        last_beat = monotonic()
        revoked = False

        def keep_running() -> bool:
            nonlocal last_beat, revoked
            if monotonic() - last_beat >= 4:
                self.jobs.heartbeat(worker_id, os.getpid(), identifier)
                last_beat = monotonic()
            if reference:
                try:
                    with self.database.transaction() as conn:
                        revoked = self._reference(conn, request) != reference
                except WorkspaceError:
                    revoked = True
            return not revoked and not bool(self.jobs.raw(identifier)["cancel_requested"])

        stage = None
        failure = "ASSET_REGISTER_FAILED"
        try:
            prefix = "Conversao" if conversion else ("Foley" if foley and source else "SFX") if foley else "Narracao"
            stage = self.assets.stage(job["project_id"], f"{prefix}-{identifier[:8]}.wav", WAV, None)
            failure = "SONUS_CONVERSION_FAILED" if conversion else "SONUS_FOLEY_FAILED" if foley else "SONUS_SYNTHESIS_FAILED"
            running_stage = "SONUS_CONVERTING" if conversion else "SONUS_FOLEY_GENERATING" if foley else "SONUS_SYNTHESIZING"
            self.jobs.transition(identifier, ACTIVE, "RUNNING", running_stage)
            seed = payload["seed"] % (2**31) if (conversion or foley) else 123
            if conversion:
                result = self.seedvc.synthesize(request, source, reference, stage.source, keep_running, seed=seed)
            elif foley:
                result = self.foley.synthesize(request, stage.source, keep_running, seed=seed, source=source)
            else:
                result = self.registry.synthesize(request, stage.source, keep_running, seed=seed, reference=reference)
            if not self.jobs.verify(identifier):
                return
            failure = "SONUS_OUTPUT_INVALID"
            audio = inspect_speech(stage.source, channels=2 if (conversion or foley) else 1, max_duration=300 if conversion else 16 if foley else 120)
            with stage.source.open("rb") as file:
                sha256 = hashlib.file_digest(file, "sha256").hexdigest()
            if (conversion or foley) and result.get("wavSha256") != sha256:
                raise ValueError("Output wav hash does not match worker receipt")
            if conversion and result["outputSamples"] != audio["sampleCount"]:
                raise ValueError("Output does not match the conversion receipt")
            audio.update(
                {"sourceAssetId": source.id, "audioTrack": request.audioTrack, "preservedBackground": request.preserveBackground, "sourceSamples": source.media["samples"]}
                if conversion
                else {
                    "intent": request.intent,
                    "prompt": request.prompt,
                    "durationSeconds": round(audio["sampleCount"] / audio["sampleRate"], 3),
                    **({"sourceAssetId": source.id} if source else {}),
                }
                if foley
                else {"presetId": request.presetId, "locale": "pt-BR"}
            )
            source_hashes = {reference.asset_id: reference.sha256} if reference else {}
            if source:
                source_hashes[source.id] = source.sha256
            failure = "ASSET_REGISTER_FAILED"

            def finalize(conn, asset):
                nonlocal revoked
                if reference:
                    try:
                        revoked = self._reference(conn, request) != reference
                    except WorkspaceError:
                        revoked = True
                    if revoked:
                        raise SonusCanceled
                receipt = {
                    "artifactId": asset["id"], "jobId": identifier, "kind": "audio",
                    "sha256": sha256, "bytes": asset["sizeBytes"], "mime": WAV.mime,
                    "durationSeconds": audio["sampleCount"] / audio["sampleRate"],
                    "engineId": engine, "engineVersion": "0.8.1" if conversion else result["version"],
                    "workflowId": request.profileId, "workflowHash": None,
                    "modelIdentifiers": [result["modelSha256"]] if conversion else [result["model"]] if foley and result.get("model") else [],
                    "loraVersions": [], "seed": seed, "createdAt": utc_now(),
                    "sourceAssetIds": list(source_hashes), "sourceHashes": source_hashes,
                    "humanReviewStatus": "PENDING", "previewUrl": asset["previewUrl"], "thumbnailUrl": None,
                    "audio": audio,
                }
                if not self.jobs.complete_registered(conn, identifier, receipt):
                    raise SonusCanceled

            try:
                self.assets.register(
                    job["project_id"], str(uuid5(NAMESPACE_URL, f"artifex:sonus:asset:{identifier}")),
                    stage, sha256, stage.source.stat().st_size, job_id=identifier, finalize=finalize,
                )
            except WorkspaceError as exc:
                if exc.code != "ASSET_DUPLICATE":
                    raise
                with self.database.transaction(write=True) as conn:
                    existing = require_asset(conn, exc.details["assetId"])
                    if existing["project_id"] != job["project_id"] or existing["sha256"] != sha256:
                        raise
                    finalize(conn, asset_view(existing))
        except SonusCanceled:
            stage_code = "VOICE_CONSENT_REVOKED" if revoked else "CANCELED"
            self.jobs.transition(identifier, ACTIVE, "CANCELED", stage_code)
        except (EOFError, KeyError, OSError, ValueError, wave.Error, subprocess.SubprocessError, WorkspaceError):
            self._stop(identifier, "FAILED", failure)
        finally:
            if stage:
                stage.cleanup()

    def _stop(self, identifier: str, status: str, error: str) -> None:
        if self.jobs.raw(identifier)["cancel_requested"]:
            self.jobs.transition(identifier, ACTIVE, "CANCELED", "CANCELED")
        else:
            self.jobs.transition(identifier, ACTIVE, status, status, error=error)
