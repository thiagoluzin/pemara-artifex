from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from time import monotonic, sleep
from uuid import NAMESPACE_URL, uuid4, uuid5

from PIL import Image

from app.persistence.assets import Assets
from app.persistence.database import Database, utc_now
from app.workspace.errors import WorkspaceError
from app.workspace.media import PNG

from . import cinema_profile, music, quick_video, visual_refs
from .owner_retirement import RETIRED_ENGINES
from .registry import FIX, HIDREAM, ENGINE_NAMES, ENGINE_FILES
from .music_production import produce
from .sonus_profile import SonusCanceled
from .cinema_run import (
    CinemaRun,
    automatic_background,
    graph as cinema_graph,
    guided,
    initial_candidate,
)
from .live_preview import LivePreview
from .comfy import ComfyClient, ComfyError, Runtime
from .contracts import BACKGROUND_ENGINE_ID
from .jobs import ACTIVE, QUEUED, Jobs, prompt_identity
from .sonus_foley import FoleyRegistry
from .sonus_profile import SonusRegistry
from .sonus_run import SonusRun
from .sonus_seedvc import SeedVCRegistry
from .registry import (
    PROFILES,
    QWEN,
    QWEN_VRAM_MIN,
    MODEL_REVISION,
    RAM_MIN,
    VRAM_MIN,
    EngineRegistry,
    graph_hash,
    workflow,
)

RECONCILE_SECONDS = 120
MEDIA_ORDER = ("image", "video", "audio")


def gpu_free_mib(index: int) -> int | None:
    executable = shutil.which("nvidia-smi.exe" if os.name == "nt" else "nvidia-smi")
    if not executable:
        return None
    try:
        result = subprocess.run(
            [
                executable,
                f"--id={index}",
                "--query-gpu=memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            check=True,
            timeout=3,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return int(result.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


class Worker:
    def __init__(
        self,
        database: Database,
        client: ComfyClient | None,
        gpu_probe=gpu_free_mib,
        *,
        cinema_client: ComfyClient | None = None,
        cinema_encoder: str = "h264_nvenc",
        sonus_registry: SonusRegistry | None = None,
        seedvc_registry: SeedVCRegistry | None = None,
        foley_registry: FoleyRegistry | None = None,
    ):
        self.database = database
        self.client = client
        self.registry = EngineRegistry(client)
        self.music = music.MusicRegistry(client)
        self.extra_images = {e: EngineRegistry(client, e) for e in (FIX,)}
        self.qwen = EngineRegistry(client, QWEN)
        self.jobs = Jobs(database)
        self.assets = Assets(database)
        self.id = str(uuid4())
        self.gpu_probe = gpu_probe
        self._last_beat = 0.0
        self._last_kind = "video"
        self.live = LivePreview()
        self.cinema_registry = cinema_profile.CinemaRegistry(cinema_client)
        self.cinema = CinemaRun(database, cinema_client, encoder=cinema_encoder)
        self.sonus = SonusRun(
            database,
            sonus_registry or SonusRegistry(),
            seedvc_registry or SeedVCRegistry(),
            foley_registry or FoleyRegistry(),
        )

    @contextmanager
    def lease(self):
        path = self.database.files.path("generation-worker.lock")
        with path.open("a+b") as lock:
            if path.stat().st_size == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Fechar o descritor libera o lease inclusive após encerramento abrupto.
            yield

    def run(self) -> None:
        with self.lease():
            while True:
                try:
                    self.tick()
                except (OSError, sqlite3.Error):
                    # O estado durável será consultado novamente. O prompt tem identidade fixa.
                    pass
                sleep(1.25)

    def tick(self) -> None:
        choices = tuple(
            row
            for row in (
                self.jobs.next() if self.client else None,
                self.jobs.next(
                    "video",
                    engine_id=None if self.cinema.client else BACKGROUND_ENGINE_ID,
                ),
                self.jobs.next("audio"),
            )
            if row is not None
        )
        job = next((row for row in choices if row["status"] in ACTIVE), None)
        if job is None and choices:
            start = MEDIA_ORDER.index(self._last_kind) + 1
            order = MEDIA_ORDER[start:] + MEDIA_ORDER[:start]
            job = next(
                (row for kind in order for row in choices if row["media_type"] == kind),
                choices[0],
            )
        if monotonic() - self._last_beat >= 4:
            self.jobs.heartbeat(self.id, os.getpid(), job["id"] if job else None)
            self._last_beat = monotonic()
        if not job:
            self.live.close()
            return
        self._last_kind = job["media_type"]
        if job["media_type"] == "audio" and job["engine_id"] not in (music.ENGINE, music.ACE):
            self.live.close()
            self.sonus.run(job, self.id, self.gpu_probe(0))
            return
        if job["media_type"] == "audio" and job["status"] in ACTIVE and (
            job["engine_id"] == music.ACE or job["stage"] == "MUSIC_COMPOSING"
        ):
            self.jobs.transition(job["id"], ACTIVE, "INTERRUPTED", "INTERRUPTED", error="MUSIC_INTERRUPTED")
            return
        if job["media_type"] == "video" and initial_candidate(job):
            if job["status"] in QUEUED and not self.jobs.dispatch(job["id"], self.id):
                return
            self._verify_cinema(self.jobs.raw(job["id"]), None, None)
            return
        if job["status"] in QUEUED:
            self._dispatch(job)
        else:
            self._observe(job)

    def _dispatch(self, job: sqlite3.Row) -> None:
        identifier = job["id"]
        if job["engine_id"] in RETIRED_ENGINES:
            self.jobs.transition(identifier, QUEUED, "FAILED", "MODEL_REMOVED_BY_OWNER", error="MODEL_REMOVED_BY_OWNER")
            return
        cinema = self.cinema if job["media_type"] == "video" else None
        client = cinema.client if cinema else self.client
        is_quick = job["engine_id"] in quick_video.ENGINE_IDS
        if is_quick:
            recipe = json.loads(job["request_json"])["request"]
            status, _ = self.cinema_registry.native_status(
                recipe["profileId"], recipe.get("clipMode", "text"), recipe.get("cameraProfile"),
                reference_count=len(recipe.get("referenceAssetIds", [])),
            )
        elif cinema:
            status = self.cinema_registry.check(guided=guided(job))["status"]
        elif job["media_type"] == "audio":
            status = self.music.check(job["engine_id"])["status"]
        else:
            registry = self.qwen if job["engine_id"] == QWEN else self.extra_images.get(job["engine_id"], self.registry)
            status = registry.check()["status"]
        if client is None or status != "available":
            self.jobs.wait(
                identifier,
                "CINEMA_ENGINE_UNAVAILABLE" if cinema else "ENGINE_UNAVAILABLE",
            )
            return
        try:
            runtime = client.runtime()
            if client.queue():
                self.jobs.wait(identifier, "COMFY_QUEUE_BUSY")
                return
        except ComfyError:
            self.jobs.wait(identifier, "COMFY_QUEUE_UNVERIFIED")
            return
        if cinema and self.client and client.port != self.client.port:
            try:
                if self.client.queue():
                    self.jobs.wait(identifier, "COMFY_QUEUE_BUSY")
                    return
            except ComfyError:
                pass  # A admissão por memória da GPU continua obrigatória se Imago estiver desligado.
        free = self.gpu_probe(runtime.gpu_index)
        if free is None:
            self.jobs.wait(identifier, "GPU_UNVERIFIED")
            return
        vram_min, ram_min = (
            (cinema_profile.VRAM_MIN, cinema_profile.RAM_MIN)
            if cinema
            else (music.VRAM_MIN, music.RAM_MIN) if job["media_type"] == "audio"
            else (QWEN_VRAM_MIN if job["engine_id"] in (QWEN, FIX) else VRAM_MIN, RAM_MIN)
        )
        if (
            min(free * 1024**2, runtime.vram_free) < vram_min
            or runtime.ram_free < ram_min
        ):
            self.jobs.wait_for_memory(
                identifier,
                min(free * 1024**2, runtime.vram_free),
                vram_min,
                runtime.ram_free,
                ram_min,
            )
            return

        try:
            if is_quick:
                from .lighting_project import verify
                verify(self.assets, job["project_id"], recipe, json.loads(job["request_json"])["selection"].get("sceneLighting"))
                visual_refs.stage(self.assets, client, job, recipe)
                workflow = quick_video.workflow(job)
            elif cinema:
                cinema.prepare(job)
                workflow = cinema_graph(job)
            else:
                workflow = None if job["media_type"] == "audio" else _graph(job)
                if job["media_type"] == "image":
                    visual_refs.stage(self.assets, client, job, json.loads(job["request_json"])["request"])
        except (ValueError, OSError, WorkspaceError) as exc:
            code = exc.code if isinstance(exc, WorkspaceError) and exc.code.startswith(("MASK_", "EXPANSION_", "LIGHTING_")) else "CINEMA_INPUT_INVALID"
            self.jobs.transition(
                identifier,
                QUEUED,
                "FAILED",
                code,
                error=code,
            )
            return
        if not self.jobs.dispatch(identifier, self.id):
            return
        if job["media_type"] == "audio":
            workflow = produce(self, job)
            if workflow is None:
                return
            self.jobs.transition(identifier, ACTIVE, "RUNNING", "COMFY_PENDING")
        try:
            self.live.attach(client.port, prompt_identity(job))
            client.submit(prompt_identity(job), workflow)
            self.jobs.transition(identifier, ACTIVE, "RUNNING", "COMFY_PENDING")
        except ComfyError as exc:
            if exc.code == "COMFY_PROMPT_REJECTED":
                self.jobs.transition(
                    identifier, ACTIVE, "FAILED", "FAILED", error=exc.code
                )
            else:
                self.jobs.transition(identifier, ACTIVE, "RUNNING", "RECONCILING")

    def _observe(self, job: sqlite3.Row) -> None:
        identifier = job["id"]
        prompt_id = prompt_identity(job)
        client = self.cinema.client if job["media_type"] == "video" else self.client
        if client is None:
            return
        if job["prompt_id"] != prompt_id:
            self.jobs.transition(
                identifier,
                ACTIVE,
                "INTERRUPTED",
                "INTERRUPTED",
                error="COMFY_JOB_OWNERSHIP_UNVERIFIED",
            )
            return
        try:
            runtime = client.runtime()
            self.live.attach(client.port, prompt_id)
            if job["media_type"] == "video":
                sampler = "16"
                if job["engine_id"] in quick_video.ENGINE_IDS:
                    sampler = "13" if job["engine_id"] == "pika_flex" else "11"
            else:
                sampler = "9" if job["engine_id"] == HIDREAM else "5"
            if job["engine_id"] in quick_video.ABIRAY_PROFILES:
                timing = self.assets.files.path(f"projects/{job['project_id']}/timing/{identifier}.jsonl")
                timing.parent.mkdir(parents=True, exist_ok=True)
                steps, image = self.live.read(sampler, timing)
            else:
                steps, image = self.live.read(sampler)
            if steps or image:
                self.jobs.update_live(identifier, prompt_id, steps, image)
            history = client.history(prompt_id)
            if history:
                self._finish(job, runtime, history)
                return
            entry = next(
                (item for item in client.queue() if item.prompt_id == prompt_id),
                None,
            )
            if entry:
                if not entry.owned:
                    raise ComfyError("COMFY_JOB_OWNERSHIP_UNVERIFIED")
                if job["cancel_requested"]:
                    if job["stage"] != "CANCELING":
                        client.cancel(entry)
                        self.jobs.transition(identifier, ACTIVE, "RUNNING", "CANCELING")
                else:
                    self.jobs.transition(
                        identifier,
                        ACTIVE,
                        "RUNNING",
                        "COMFY_RUNNING" if entry.running else "COMFY_PENDING",
                    )
                return
            if job["stage"] == "CANCELING":
                self.jobs.transition(identifier, ACTIVE, "CANCELED", "CANCELED")
                return
        except ComfyError as exc:
            if exc.code == "COMFY_JOB_OWNERSHIP_UNVERIFIED":
                self.jobs.transition(
                    identifier, ACTIVE, "INTERRUPTED", "INTERRUPTED", error=exc.code
                )
            # An unavailable runtime cannot confirm the absence of a submitted prompt.
            return
        # History and queue are separate reads. The prompt may finish between them.
        # Start the grace period on its first confirmed absence, even for a long render.
        if job["stage"] != "RECONCILING":
            self.jobs.transition(identifier, ACTIVE, "RUNNING", "RECONCILING")
            return
        elapsed = (
            datetime.now(timezone.utc) - datetime.fromisoformat(job["updated_at"])
        ).total_seconds()
        if elapsed >= RECONCILE_SECONDS:
            self.jobs.transition(
                identifier,
                ACTIVE,
                "INTERRUPTED",
                "INTERRUPTED",
                error="COMFY_SUBMISSION_UNCONFIRMED",
            )

    def _finish(self, job: sqlite3.Row, runtime: Runtime, history: dict) -> None:
        identifier = job["id"]
        result = history.get("status")
        if (
            not isinstance(result, dict)
            or result.get("status_str") != "success"
            or result.get("completed") is not True
        ):
            self.jobs.transition(
                identifier,
                ACTIVE,
                "CANCELED" if job["cancel_requested"] else "FAILED",
                "CANCELED" if job["cancel_requested"] else "FAILED",
                error=None if job["cancel_requested"] else "COMFY_EXECUTION_FAILED",
            )
            return
        if job["media_type"] == "video":
            self._verify_cinema(job, runtime, history)
            return
        if not self.jobs.verify(identifier):
            return
        try:
            if job["engine_id"] == music.ENGINE:
                music.register_music(self.assets, self.jobs, job, self.client.music(identifier, history), runtime.version)
                return
            content = self.client.image(identifier, history)
            with Image.open(io.BytesIO(content), formats=["PNG"]) as image:
                profile = _image_profile(job)
                if image.size != (profile["width"], profile["height"]):
                    raise ValueError
                image.verify()
            self.jobs.complete(identifier, self._register(job, runtime, content))
        except ComfyError as exc:
            if exc.code == "COMFY_UNREACHABLE":
                return
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error="COMFY_OUTPUT_INVALID"
            )
        except SonusCanceled:
            self.jobs.transition(identifier, ACTIVE, "CANCELED", "CANCELED")
        except (OSError, SyntaxError, ValueError, subprocess.SubprocessError):
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error="COMFY_OUTPUT_INVALID"
            )
        except WorkspaceError as exc:
            code = exc.code if exc.code.startswith(("MASK_", "EXPANSION_", "LIGHTING_")) else "ASSET_REGISTER_FAILED"
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error=code
            )

    def _verify_cinema(
        self, job: sqlite3.Row, runtime: Runtime | None, history: dict | None
    ) -> None:
        if not self.jobs.verify(job["id"]):
            return
        try:
            if job["engine_id"] in quick_video.ENGINE_IDS:
                quick_video.finish(self, job, runtime, history)
            elif automatic_background(job):
                self.cinema.repair_automatically(
                    job,
                    lambda progress: self.jobs.background_progress(
                        job["id"], progress, self.id, os.getpid()
                    ),
                )
            else:
                self.cinema.finish(job, runtime, history)
        except ComfyError as exc:
            if exc.code != "COMFY_UNREACHABLE":
                self.jobs.transition(
                    job["id"], ACTIVE, "FAILED", "FAILED", error="COMFY_OUTPUT_INVALID"
                )
        except (
            OSError,
            SyntaxError,
            ValueError,
            subprocess.SubprocessError,
            WorkspaceError,
        ) as exc:
            error = (
                "BACKGROUND_COMPOSITION_FAILED"
                if job["engine_id"] == BACKGROUND_ENGINE_ID
                else "COMFY_OUTPUT_INVALID"
            )
            if isinstance(exc, WorkspaceError) and exc.code in {
                "CINEMA_INPUT_INVALID",
                "CINEMA_CANDIDATE_INVALID",
                "CINEMA_RETAKE_SOURCE_AUDIO",
                "CINEMA_RETAKE_UNCHANGED",
                "BACKGROUND_AREA_UNVERIFIED",
                "BACKGROUND_REPAIR_NO_CHANGE",
                "BACKGROUND_SOURCE_INVALID",
                "BACKGROUND_FORMAT_UNSUPPORTED",
                "BACKGROUND_TOOLS_UNAVAILABLE",
                "ASSET_INTEGRITY_MISMATCH",
            }:
                error = exc.code
            self.jobs.transition(job["id"], ACTIVE, "FAILED", error, error=error)

    def _register(self, job: sqlite3.Row, runtime: Runtime, content: bytes) -> dict:
        identifier = job["id"]
        project_id = job["project_id"]
        profile = _image_profile(job)
        request = json.loads(job["request_json"])["request"]
        masked = None
        expanded = None
        if request.get("maskAssetId"):
            from .image_masks import compose

            content, masked = compose(self.assets, job, request, content, profile)
        elif request.get("expansion"):
            from .image_expansion import compose

            content, expanded = compose(self.assets, job, request, content, profile)
        sha = hashlib.sha256(content).hexdigest()
        qwen = profile["engineId"] in (QWEN, FIX)
        label = ENGINE_NAMES[profile["engineId"]]
        stage = self.assets.stage(
            project_id, f"{label} {identifier[:8]}.png", PNG, len(content)
        )
        try:
            with stage.source.open("xb") as target:
                target.write(content)
                target.flush()
                os.fsync(target.fileno())
            request_id = str(uuid5(NAMESPACE_URL, f"artifex:artifact:{identifier}"))
            try:
                asset = self.assets.register(
                    project_id, request_id, stage, sha, len(content), job_id=identifier,
                    derivation=({"type": "masked_edit", **masked} if masked else
                                {"type": "canvas_expansion", **expanded} if expanded else None)
                )
            except WorkspaceError as exc:
                if exc.code != "ASSET_DUPLICATE":
                    raise
                asset = self.assets.get(exc.details["assetId"])
                path, _ = self.assets.preview(asset["id"])
                with path.open("rb") as source:
                    if hashlib.file_digest(source, "sha256").hexdigest() != sha:
                        raise ValueError(
                            "O original do catálogo diverge do resultado."
                        ) from exc
            return {
                "artifactId": asset["id"],
                "jobId": identifier,
                "kind": "image",
                "sha256": sha,
                "bytes": len(content),
                "mime": "image/png",
                "width": asset["width"],
                "height": asset["height"],
                **({"maskedEdit": masked} if masked else {}),
                **({"expansion": expanded} if expanded else {}),
                "nativeWidth": profile["nativeWidth"],
                "nativeHeight": profile["nativeHeight"],
                "resize": profile["resize"],
                "engineId": profile["engineId"],
                "engineVersion": runtime.version,
                "modelRevision": "5dc5850eb514a3685f6a03a2641728a8f7549c69"
                if qwen
                else "hidream_o1_image_bf16" if profile["engineId"] == HIDREAM else MODEL_REVISION,
                "workflowId": profile["id"],
                "workflowHash": graph_hash(_graph(job)),
                "modelIdentifiers": [f[1] for f in ENGINE_FILES[profile["engineId"]]],
                "loraVersions": [ENGINE_FILES[FIX][-1][1]] if profile["engineId"] == FIX else [],
                "seed": json.loads(job["request_json"])["seed"],
                "createdAt": utc_now(),
                "sourceAssetIds": json.loads(job["request_json"])["request"].get("referenceAssetIds", []),
                "localRelativePath": f"projects/{project_id}/assets/{asset['id']}/source.png",
                "humanReviewStatus": "PENDING",
                "previewUrl": asset["previewUrl"],
                "thumbnailUrl": asset["thumbnailUrl"],
            }
        finally:
            stage.cleanup()


def _image_profile(job: sqlite3.Row) -> dict:
    return PROFILES[json.loads(job["request_json"])["request"]["profileId"]]


def _graph(job: sqlite3.Row) -> dict:
    detail = json.loads(job["request_json"])
    return workflow(
        detail["request"]["prompt"],
        detail["seed"],
        job["id"],
        detail["request"]["profileId"], detail["request"].get("imageMode", "text"),
    )
