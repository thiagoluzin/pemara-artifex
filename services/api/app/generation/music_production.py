from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from time import monotonic
from urllib.request import ProxyHandler, build_opener

from .contracts import MusicRequest
from .jobs import ACTIVE
from .sonus_profile import SonusCanceled

SERVICES = Path(__file__).resolve().parents[3]
STUDIO = Path(
    os.environ.get(
        "ARTIFEX_MUSIC_STUDIO", SERVICES.parents[1] / "maestro/pemara/services/studio"
    )
).resolve()
ACE_ROOT = STUDIO.parents[1] / "ferramentas/audio_neural/music_ai_runtime"
ACE_SOURCE = ACE_ROOT / "sources/ACE-Step-1.5-20261005"
ACE_PYTHON = ACE_SOURCE / ".venv/Scripts/python.exe"
ACE_CLI = ACE_ROOT / "ace_create_cli.py"
ACE_MODELS = ACE_ROOT / "models/ace_step"
ACE_REVISION = "ca1e85fe9430179831e6bc6be790c332190a3866"
QWEN_MODEL = "qwen3.8-27b-uncensored-yarn-524k:latest"
QWEN_URL = "http://127.0.0.1:11435"


def composer_ready():
    if not all(
        (STUDIO / name).is_file()
        for name in (
            "music_writer.py",
            "music_style_agents.py",
            "music_style_guard.py",
            "music_qwen.py",
        )
    ):
        return False
    try:
        with build_opener(ProxyHandler({})).open(
            QWEN_URL + "/api/tags", timeout=2
        ) as res:
            return any(
                row["name"] == QWEN_MODEL
                for row in json.loads(res.read(1048576))["models"]
            )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def ace_ready():
    return all(
        p.is_file()
        for p in (ACE_PYTHON, ACE_CLI, ACE_MODELS / "acestep-v15-turbo/config.json")
    ) and all(
        any((ACE_MODELS / name).glob("*.safetensors"))
        for name in ("acestep-v15-turbo", "vae", "Qwen3-Embedding-0.6B")
    )


def _run_owned(command, folder, env, jobs, job_id, worker_id, progress, timeout):
    started = monotonic()
    with (folder / "runtime.log").open("ab") as log:
        process = subprocess.Popen(
            command,
            cwd=folder,
            env=env,
            stdout=log,
            stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            while True:
                if not jobs.background_progress(
                    job_id, progress, worker_id, os.getpid()
                ):
                    raise SonusCanceled
                if monotonic() - started > timeout:
                    raise TimeoutError("Tempo do motor musical excedido.")
                try:
                    if process.wait(timeout=2):
                        raise ValueError("Execução do motor musical falhou.")
                    return
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


def produce(worker, job):
    from . import music

    ident = job["id"]
    data = json.loads(job["request_json"])
    request = MusicRequest.model_validate(data["request"])
    env = os.environ | {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "PYTHONIOENCODING": "utf-8",
        "MAESTRO_MUSIC_WRITER_URL": QWEN_URL,
        "MAESTRO_MUSIC_WRITER_MODEL": QWEN_MODEL,
    }
    jobs = worker.jobs
    code = "MUSIC_COMPOSITION_FAILED"
    try:
        base = worker.database.files.path("music")
        base.mkdir(exist_ok=True)
        folder = worker.database.files.path("music/" + ident)
        folder.mkdir()
        req = folder / "request.json"
        req.write_text(request.model_dump_json(), "utf-8")
        jobs.transition(ident, ACTIVE, "RUNNING", "MUSIC_COMPOSING")
        _run_owned(
            [
                sys.executable,
                str(SERVICES / "worker/music_compose.py"),
                str(STUDIO),
                str(folder),
            ],
            folder,
            env,
            jobs,
            ident,
            worker.id,
            0.04,
            1000,
        )
        composition = json.loads((folder / "composition.json").read_text("utf-8"))
        if not composition["music_style_review"]["passed"]:
            raise ValueError("Estilo musical sem confirmação")
        with worker.database.transaction(write=True) as conn:
            conn.execute(
                "UPDATE jobs SET request_json=json_set(request_json,'$.composition',json(?)) WHERE id=?",
                (json.dumps(composition), ident),
            )
        if not jobs.background_progress(ident, 0.16, worker.id, os.getpid()):
            raise SonusCanceled
        job = jobs.raw(ident)
        if job["engine_id"] == music.ENGINE:
            return music.job_graph(job)
        code = "MUSIC_ACE_FAILED"
        jobs.transition(ident, ACTIVE, "RUNNING", "MUSIC_ACE_RENDERING")
        spec = {
            "prompt": composition["caption"],
            "lyrics": composition["lyrics"],
            "instrumental": request.instrumental,
            "duration": request.durationSeconds,
            "bpm": composition["production_plan"]["bpm"],
            "seed": data["seed"],
            "model": "acestep-v15-turbo",
        }
        req.write_text(json.dumps(spec), "utf-8")
        env.update(ACESTEP_CHECKPOINTS_DIR=str(ACE_MODELS), PYTHONPATH=str(ACE_SOURCE))
        _run_owned(
            [
                str(ACE_PYTHON),
                str(ACE_CLI),
                "--request",
                str(req),
                "--output-dir",
                str(folder),
                "--project-root",
                str(ACE_SOURCE),
            ],
            folder,
            env,
            jobs,
            ident,
            worker.id,
            0.20,
            3600,
        )
        result = json.loads((folder / "result.json").read_text("utf-8"))
        source = Path(result["path"]).resolve()
        if (
            not source.is_relative_to(folder.resolve())
            or source.suffix != ".flac"
            or source.stat().st_size > 32 * 1024**2
            or result["model"] != spec["model"]
            or result["seed"] != spec["seed"]
        ):
            raise ValueError("Saída ACE-Step incompatível com o pedido")
        if jobs.verify(ident):
            music.register_music(
                worker.assets, jobs, job, source.read_bytes(), ACE_REVISION
            )
    except SonusCanceled:
        jobs.transition(ident, ACTIVE, "CANCELED", "CANCELED")
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        sqlite3.Error,
        music.WorkspaceError,
    ):
        jobs.transition(ident, ACTIVE, "FAILED", "FAILED", error=code)
    return None
