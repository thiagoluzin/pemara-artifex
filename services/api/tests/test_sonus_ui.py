from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
from time import monotonic, sleep

import httpx
import pytest

from app.config import settings
from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.generation.sonus_profile import SonusRegistry
from app.generation.worker import Worker
from app.persistence.database import Database

from .test_generation import serve_artifex
from .test_sonus import REPO, SAMPLE
from .test_workspace import create_project


@pytest.mark.skipif(
    os.environ.get("ARTIFEX_RUN_SONUS_UI") != "1", reason="E2E explícito no Edge"
)
def test_sonus_edge_over_public_frontend(tmp_path, monkeypatch):
    playwright = pytest.importorskip("playwright.sync_api")
    registry = SonusRegistry()
    manifest = registry.check()
    assert manifest["status"] == "available"
    voices = manifest["capabilities"]["modesInfo"]["narration"]["voices"]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        web_port = listener.getsockname()[1]
    monkeypatch.setattr(settings, "web_port", web_port)
    database = Database(tmp_path / "sonus-ui")
    database.initialize()
    service = GenerationService(database, EngineRegistry(None), sonus=registry)
    worker = Worker(database, None, sonus_registry=registry)
    worker.tick()
    web = f"http://127.0.0.1:{web_port}"
    project_name = "Sonus · Narração piloto"

    with serve_artifex(database, service, monkeypatch) as http:
        project = create_project(http, project_name)
        env = os.environ | {
            "ARTIFEX_API_PORT": str(http.base_url.port),
            "ARTIFEX_WEB_PORT": str(web_port),
            "ARTIFEX_BRIDGE_TOKEN": settings.bridge_token,
        }
        with (
            (tmp_path / "vite.log").open("wb") as log,
            subprocess.Popen(
                [shutil.which("node"), "node_modules/vite/bin/vite.js"],
                cwd=REPO / "apps/web",
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as frontend,
        ):
            try:
                deadline = monotonic() + 12
                while monotonic() < deadline:
                    assert frontend.poll() is None
                    try:
                        if (
                            httpx.get(f"{web}/v1/health", timeout=1).json()["status"]
                            == "ok"
                        ):
                            break
                    except (ValueError, httpx.HTTPError):
                        pass
                    sleep(0.15)
                else:
                    pytest.fail("A API proxy do Sonus não ficou pronta")

                with playwright.sync_playwright() as engine:
                    browser = engine.chromium.launch(
                        channel="msedge", args=["--disable-gpu", "--mute-audio"]
                    )
                    page = browser.new_page(viewport={"width": 1440, "height": 940})
                    page.goto(f"{web}/#sonus/{project['id']}")
                    expect = playwright.expect
                    expect(
                        page.get_by_role("heading", name="Sonus", exact=True)
                    ).to_be_visible()
                    expect(
                        page.get_by_role("link", name="Biblioteca de áudio")
                    ).to_be_visible()
                    voice = page.get_by_role("combobox", name="Voz", exact=True)
                    expect(voice).to_have_value(voices[0]["id"])
                    if any(item["id"] == "maria" for item in voices):
                        voice.select_option("maria")
                    expect(
                        page.locator("details.sonus-advanced")
                    ).not_to_have_attribute("open", "")
                    page.get_by_role("textbox", name="Texto da narração").fill(SAMPLE)
                    with page.expect_request("**/v1/codex/turns") as request:
                        page.get_by_role("button", name="Gerar narração").click(
                            timeout=12000
                        )
                    payload = request.value.post_data_json
                    assert (
                        payload["audioGeneration"]["text"] == SAMPLE
                        and SAMPLE not in payload["prompt"]
                    )
                    jobs = "/v1/generations"
                    deadline = monotonic() + 12
                    while monotonic() < deadline:
                        items = http.get(
                            jobs,
                            params={"projectId": project["id"], "mediaType": "audio"},
                        ).json()["items"]
                        if items:
                            assert len(items) == 1 and items[0]["status"] == "QUEUED"
                            worker.tick()
                            break
                        sleep(0.15)
                    else:
                        pytest.fail("O Codex de teste não registrou a narração")
                    expect(
                        page.get_by_role("status", name="Estado da geração")
                    ).to_have_text("Narração registrada na biblioteca", timeout=12000)
                    expect(
                        page.get_by_role("img", name="Forma de onda da narração")
                    ).to_be_visible()
                    player = page.get_by_label("Prévia da narração")
                    player.evaluate("audio => audio.play()")
                    page.wait_for_function(
                        "document.querySelector('.sonus-player').currentTime > 0.4"
                    )
                    player.evaluate("audio => audio.pause()")
                    preview_url = player.get_attribute("src")

                    if os.environ.get("ARTIFEX_CAPTURE_SONUS") == "1":
                        job = http.get(f"{jobs}/{items[0]['jobId']}").json()
                        receipt = job["receipt"]
                        wav = http.get(receipt["previewUrl"]).content
                        assert hashlib.sha256(wav).hexdigest() == receipt["sha256"]
                        output = REPO / "storage/dev/fase_05_sonus"
                        output.mkdir(parents=True, exist_ok=True)
                        (output / "narracao_piloto.wav").write_bytes(wav)
                        (REPO / "evidence/fase_05_aceite.json").write_text(
                            json.dumps(
                                {
                                    "appServer": "fixture",
                                    "tts": "Windows nativo",
                                    "job": job,
                                },
                                ensure_ascii=False,
                                indent=2,
                            )
                            + "\n",
                            encoding="utf-8",
                        )
                        page.screenshot(
                            path=REPO / "evidence/fase_05_sonus_1440x940.png",
                            full_page=True,
                            animations="disabled",
                        )

                    page.get_by_role("link", name="Abrir na biblioteca").click()
                    expect(
                        page.get_by_role("heading", name="Biblioteca", exact=True)
                    ).to_be_visible()
                    expect(
                        page.get_by_role("region", name="Arquivo selecionado").locator(
                            "audio"
                        )
                    ).to_have_attribute("src", preview_url)
                    page.go_back()
                    page.get_by_role("button", name="Sonorizar vídeo").click()
                    page.get_by_role("link", name="Abrir montagem e trilhas").click()
                    expect(
                        page.get_by_role(
                            "button", name="Continuação e edição", exact=True
                        )
                    ).to_have_attribute("aria-pressed", "true")
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.goto(f"{web}/#sonus/{project['id']}")
                    expect(
                        page.get_by_role("combobox", name="Voz", exact=True)
                    ).to_have_value(voices[0]["id"])
                    expect(
                        page.get_by_role("img", name="Forma de onda da narração")
                    ).to_be_visible()
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth + 1"
                    )
                    if os.environ.get("ARTIFEX_CAPTURE_SONUS") == "1":
                        page.screenshot(
                            path=REPO / "evidence/fase_05_sonus_390x844.png",
                            full_page=True,
                            animations="disabled",
                        )
                    browser.close()
            finally:
                if frontend.poll() is None:
                    frontend.terminate()
                    frontend.wait(timeout=5)
