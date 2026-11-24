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

from .comfy import ComfyClient, ComfyError, Runtime
from .jobs import ACTIVE, QUEUED, Jobs
from .registry import (
    ENGINE_ID,
    HEIGHT,
    MODEL_REFS,
    MODEL_REVISION,
    PROFILE_ID,
    RAM_MIN,
    VRAM_MIN,
    WIDTH,
    EngineRegistry,
    graph_hash,
    workflow,
)

RECONCILE_SECONDS = 120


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
    def __init__(self, database: Database, client: ComfyClient, gpu_probe=gpu_free_mib):
        self.database = database
        self.client = client
        self.registry = EngineRegistry(client)
        self.jobs = Jobs(database)
        self.assets = Assets(database)
        self.id = str(uuid4())
        self.gpu_probe = gpu_probe
        self._last_beat = 0.0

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
        job = self.jobs.next()
        if monotonic() - self._last_beat >= 4:
            self.jobs.heartbeat(self.id, os.getpid(), job["id"] if job else None)
            self._last_beat = monotonic()
        if not job:
            return
        if job["status"] in QUEUED:
            self._dispatch(job)
        else:
            self._observe(job)

    def _dispatch(self, job: sqlite3.Row) -> None:
        identifier = job["id"]
        manifest = self.registry.check()
        if manifest["status"] != "available":
            self.jobs.wait(identifier, "ENGINE_UNAVAILABLE")
            return
        try:
            runtime = self.client.runtime()
            if self.client.queue():
                self.jobs.wait(identifier, "COMFY_QUEUE_BUSY")
                return
        except ComfyError:
            self.jobs.wait(identifier, "COMFY_QUEUE_UNVERIFIED")
            return
        free = self.gpu_probe(runtime.gpu_index)
        if free is None:
            self.jobs.wait(identifier, "GPU_UNVERIFIED")
            return
        if (
            min(free * 1024**2, runtime.vram_free) < VRAM_MIN
            or runtime.ram_free < RAM_MIN
        ):
            self.jobs.wait(identifier, "INSUFFICIENT_RESOURCES")
            return

        if not self.jobs.dispatch(identifier, self.id):
            return
        try:
            self.client.submit(identifier, _graph(job))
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
        if job["prompt_id"] != identifier:
            self.jobs.transition(
                identifier,
                ACTIVE,
                "INTERRUPTED",
                "INTERRUPTED",
                error="COMFY_JOB_OWNERSHIP_UNVERIFIED",
            )
            return
        try:
            runtime = self.client.runtime()
            history = self.client.history(identifier)
            if history:
                self._finish(job, runtime, history)
                return
            entry = next(
                (item for item in self.client.queue() if item.prompt_id == identifier),
                None,
            )
            if entry:
                if not entry.owned:
                    raise ComfyError("COMFY_JOB_OWNERSHIP_UNVERIFIED")
                if job["cancel_requested"]:
                    if job["stage"] != "CANCELING":
                        self.client.cancel(entry)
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
        if not self.jobs.verify(identifier):
            return
        try:
            content = self.client.image(identifier, history)
            with Image.open(io.BytesIO(content), formats=["PNG"]) as image:
                if image.size != (WIDTH, HEIGHT):
                    raise ValueError
                image.verify()
            self.jobs.complete(identifier, self._register(job, runtime, content))
        except ComfyError as exc:
            if exc.code == "COMFY_UNREACHABLE":
                return
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error="COMFY_OUTPUT_INVALID"
            )
        except (OSError, SyntaxError, ValueError):
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error="COMFY_OUTPUT_INVALID"
            )
        except WorkspaceError:
            self.jobs.transition(
                identifier, ACTIVE, "FAILED", "FAILED", error="ASSET_REGISTER_FAILED"
            )

    def _register(self, job: sqlite3.Row, runtime: Runtime, content: bytes) -> dict:
        identifier = job["id"]
        project_id = job["project_id"]
        sha = hashlib.sha256(content).hexdigest()
        stage = self.assets.stage(
            project_id, f"H3 Image {identifier[:8]}.png", PNG, len(content)
        )
        try:
            with stage.source.open("xb") as target:
                target.write(content)
                target.flush()
                os.fsync(target.fileno())
            request_id = str(uuid5(NAMESPACE_URL, f"artifex:artifact:{identifier}"))
            try:
                asset = self.assets.register(
                    project_id, request_id, stage, sha, len(content), job_id=identifier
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
                "width": WIDTH,
                "height": HEIGHT,
                "engineId": ENGINE_ID,
                "engineVersion": runtime.version,
                "modelRevision": MODEL_REVISION,
                "workflowId": PROFILE_ID,
                "workflowHash": graph_hash(_graph(job)),
                "modelIdentifiers": MODEL_REFS,
                "loraVersions": [],
                "seed": json.loads(job["request_json"])["seed"],
                "createdAt": utc_now(),
                "sourceAssetIds": [],
                "localRelativePath": f"projects/{project_id}/assets/{asset['id']}/source.png",
                "humanReviewStatus": "PENDING",
                "previewUrl": asset["previewUrl"],
                "thumbnailUrl": asset["thumbnailUrl"],
            }
        finally:
            stage.cleanup()


def _graph(job: sqlite3.Row) -> dict:
    detail = json.loads(job["request_json"])
    return workflow(detail["request"]["prompt"], detail["seed"], job["id"])
