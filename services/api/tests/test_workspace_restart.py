from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep

import httpx

from .test_workspace import IMAGE, TOKEN, change, create_project, upload


def _launch(root, api_port, web_port):
    api_dir = Path(__file__).resolve().parents[1]
    environment = os.environ | {
        "ARTIFEX_DATA_ROOT": str(root),
        "ARTIFEX_API_PORT": str(api_port),
        "ARTIFEX_WEB_PORT": str(web_port),
        "ARTIFEX_BRIDGE_TOKEN": TOKEN,
        "ARTIFEX_CODEX_ENABLED": "0",
    }
    return subprocess.Popen(
        [sys.executable, str(api_dir / "run_dev.py")],
        cwd=api_dir,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )


def _wait_ready(client, child):
    deadline = monotonic() + 10
    while monotonic() < deadline:
        assert child.poll() is None, "A API de teste encerrou ao iniciar"
        try:
            if client.get("/v1/health", timeout=0.5).is_success:
                return
        except httpx.TransportError:
            sleep(0.05)
    raise AssertionError("A API de teste não respondeu")


def _stop(child):
    if child.poll() is None:
        child.kill()
    child.wait(timeout=8)


def test_committed_workspace_survives_process_kill(tmp_path):
    root = tmp_path / "restart-data"
    with socket.socket() as local:
        local.bind(("127.0.0.1", 0))
        api_port = local.getsockname()[1]
    web_port = 5186
    host = f"127.0.0.1:{web_port}"
    headers = {
        "Host": host,
        "Origin": f"http://{host}",
        "X-Artifex-Bridge-Token": TOKEN,
    }
    with httpx.Client(
        base_url=f"http://127.0.0.1:{api_port}", headers=headers, timeout=5
    ) as client:
        process = _launch(root, api_port, web_port)
        try:
            _wait_ready(client, process)
            project = create_project(client, "Projeto durável")
            resource = f"/v1/projects/{project['id']}"
            episode = change(
                client, "POST", resource + "/episodes", 1, title="Episódio"
            )
            scene = change(
                client,
                "POST",
                resource + "/scenes",
                2,
                title="Cena",
                episodeId=episode["entityId"],
            )
            change(
                client,
                "POST",
                f"{resource}/scenes/{scene['entityId']}/takes",
                3,
                title="Take",
            )
            asset_response = upload(
                client, project["id"], "Aurora.webp", IMAGE.read_bytes()
            )
            assert asset_response.status_code == 201
            asset = asset_response.json()
            detail = client.get(resource).json()
            assert detail["project"]["revision"] == 5
        finally:
            _stop(process)

    with httpx.Client(
        base_url=f"http://127.0.0.1:{api_port}", headers=headers, timeout=5
    ) as client:
        process = _launch(root, api_port, web_port)
        try:
            _wait_ready(client, process)
            assert client.get(resource).json() == detail
            assert client.get(asset["previewUrl"]).content == IMAGE.read_bytes()
            assert client.get(f"{resource}/history").json()["items"][0]["revision"] == 5
        finally:
            _stop(process)
