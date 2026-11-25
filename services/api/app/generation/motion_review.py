"""Measure a short Cinema asset on the CPU, independently of artistic approval."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from uuid import uuid4

from app.workspace.errors import WorkspaceError

_slot = Lock()
MODEL_KEYS = ("ARTIFEX_PERSON_ONNX", "ARTIFEX_POSE_TORCHSCRIPT")


def _local_models(files):
    config = files.path("motion-models.json")
    try:
        saved = json.loads(config.read_text("utf-8")) if config.is_file() else {}
        paths = {key: Path(os.environ.get(key) or saved.get(key, "")) for key in MODEL_KEYS}
        if any(not path.is_absolute() or not path.is_file() for path in paths.values()):
            raise ValueError("missing model")
    except (OSError, TypeError, ValueError, AttributeError) as exc:
        raise WorkspaceError(503, "MOTION_MODELS_UNAVAILABLE", "Configure os dois modelos de pose no servidor.") from exc
    return paths


def review(assets, asset_id):
    asset = assets.get(asset_id)
    if asset["kind"] != "image" and (
        asset["mime"] != "video/mp4" or not 0 < (asset["durationSeconds"] or 0) <= 12
    ):
        raise WorkspaceError(422, "MOTION_CLIP_REQUIRED", "Escolha uma imagem ou MP4 de até 12 segundos.")
    path, _ = assets.preview(asset_id)
    models = _local_models(assets.files)
    script = Path(__file__).resolve().parents[3] / "worker" / "motion_probe.py"
    fingerprint = hashlib.sha256(script.read_bytes())
    for model in models.values():
        stat = model.stat()
        fingerprint.update(f"{model}:{stat.st_size}:{stat.st_mtime_ns}".encode("utf-8"))
    version = fingerprint.hexdigest()[:16]
    cache = assets.files.path(f"motion_review/{asset['sha256']}-{version}.json")
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != asset["sha256"]:
            raise WorkspaceError(409, "ASSET_CHANGED", "A mídia diverge do recibo.")
    if cache.is_file():
        return json.loads(cache.read_text("utf-8"))
    if not _slot.acquire(blocking=False):
        raise WorkspaceError(409, "MOTION_REVIEW_BUSY", "Uma análise está em andamento. Tente novamente após a conclusão.")
    try:
        run = subprocess.run(
            [sys.executable, str(script), str(path)], capture_output=True, timeout=240,
            env={**os.environ, **{key:str(value) for key,value in models.items()}},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if run.returncode:
            raise WorkspaceError(422, "MOTION_ANALYSIS_FAILED", "O rastreador local não conseguiu medir este clipe.")
        result = {**json.loads(run.stdout), "sha256": asset["sha256"], "analyzer": version}
        cache.parent.mkdir(exist_ok=True)
        temporary = cache.with_suffix("." + uuid4().hex + ".tmp")
        temporary.write_text(json.dumps(result, allow_nan=False), "utf-8")
        os.replace(temporary, cache)
        return result
    except subprocess.TimeoutExpired as exc:
        raise WorkspaceError(503, "MOTION_TIMEOUT", "A análise local excedeu o tempo disponível.") from exc
    finally:
        _slot.release()
