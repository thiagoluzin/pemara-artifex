from __future__ import annotations

import hashlib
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
from app.generation.worker import Worker
from app.persistence.database import Database

from .test_generation import serve_artifex
from .test_sonus import REPO, SAMPLE, FixtureDrama, FixtureSeedVC, write_fixture_wave
from .test_workspace import create_project


@pytest.mark.skipif(os.environ.get("ARTIFEX_RUN_SONUS_UI") != "1", reason="E2E explícito no Edge")
def test_sonus_voice_library_draft_presets_and_synchronized_preview(tmp_path, monkeypatch):
    playwright = pytest.importorskip("playwright.sync_api")
    available_ffmpeg = shutil.which("ffmpeg")
    if not available_ffmpeg:
        pytest.skip("O teste faz uma mídia curta com FFmpeg")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        web_port = listener.getsockname()[1]
    monkeypatch.setattr(settings, "web_port", web_port)
    db = Database(tmp_path / "workspace")
    db.initialize()
    drama, seed = FixtureDrama(), FixtureSeedVC()
    service = GenerationService(db, EngineRegistry(None), sonus=drama, seedvc=seed)
    worker = Worker(db, None, sonus_registry=drama, seedvc_registry=seed, gpu_probe=lambda _: 29000)
    reference = tmp_path / "referencia_sintetica.wav"
    video = tmp_path / "fonte_sintetica.mp4"
    write_fixture_wave(reference, 1)
    subprocess.run([available_ffmpeg, "-v", "error", "-nostdin", "-f", "lavfi", "-i",
                    "testsrc2=size=320x180:rate=24:duration=2", "-i", str(reference),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(video)], check=True, timeout=20)
    worker.tick()
    web = f"http://127.0.0.1:{web_port}"

    with serve_artifex(db, service, monkeypatch) as http:
        project = create_project(http, "Sonus · Estúdio de teste")
        pid = project["id"]
        env = os.environ | {"ARTIFEX_API_PORT": str(http.base_url.port),
                            "ARTIFEX_WEB_PORT": str(web_port), "ARTIFEX_BRIDGE_TOKEN": settings.bridge_token}
        with (tmp_path / "vite.log").open("wb") as log, subprocess.Popen(
            [shutil.which("node"), "node_modules/vite/bin/vite.js"], cwd=REPO / "apps/web", env=env,
            stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as frontend:
            try:
                deadline = monotonic() + 12
                while monotonic() < deadline:
                    assert frontend.poll() is None
                    try:
                        if httpx.get(f"{web}/v1/health", timeout=1).json()["status"] == "ok":
                            break
                    except (ValueError, httpx.HTTPError):
                        pass
                    sleep(0.15)
                else:
                    pytest.fail("A API proxy do Sonus não ficou pronta")

                def finish_job(count):
                    deadline = monotonic() + 12
                    while monotonic() < deadline:
                        response = http.get("/v1/generations", params={"projectId": pid, "mediaType": "audio"})
                        items = response.json()["items"]
                        if len(items) == count:
                            job = items[0]
                            assert job["status"] == "QUEUED", job
                            worker.tick()
                            completed = http.get(f"/v1/generations/{job['jobId']}").json()
                            assert completed["status"] == "COMPLETED", completed
                            return completed
                        sleep(0.12)
                    pytest.fail("O App Server de teste não registrou o job")

                with playwright.sync_playwright() as engine:
                    browser = engine.chromium.launch(channel="msedge", args=["--disable-gpu", "--mute-audio"])
                    page = browser.new_page(viewport={"width": 1440, "height": 940})
                    expect = playwright.expect
                    page.goto(f"{web}/#sonus/{pid}")
                    page.get_by_role("button", name="Modo avançado", exact=True).click()
                    script = page.get_by_role("textbox", name="Texto da narração")
                    script.fill(SAMPLE)
                    page.get_by_role("button", name="Minhas vozes", exact=True).click()
                    page.get_by_role("button", name="Adicionar voz").click()
                    page.get_by_role("textbox", name="Nome da voz").fill("Referência sintética")
                    page.get_by_label("Áudio de referência", exact=True).set_input_files(reference)
                    page.get_by_role("textbox", name="Transcrição exata").fill("Sinal sintético de teste.")
                    expect(page.get_by_role("button", name="Salvar voz")).to_be_disabled()
                    page.get_by_role("checkbox", name="Confirmo que a voz é minha", exact=False).check()
                    page.get_by_role("checkbox", name="Autorizar também a troca de voz", exact=False).check()
                    page.get_by_role("button", name="Salvar voz").click()
                    page.get_by_role("button", name="Usar no roteiro").click(timeout=12000)
                    expect(script).to_have_value(SAMPLE)
                    preset = page.get_by_role("combobox", name="Perfil de interpretação")
                    expect(preset.locator("option")).to_have_text(["Narrador", "Locutor", "Voz grave", "Entusiasmado"])
                    preset.select_option("entusiasmado")
                    with page.expect_request("**/v1/codex/turns") as request:
                        page.get_by_role("button", name="Gerar narração").click(timeout=12000)
                    payload = request.value.post_data_json
                    assert payload["audioGeneration"]["text"] == SAMPLE and SAMPLE not in payload["prompt"]
                    assert payload["audioGeneration"]["voiceProfileId"] and payload["audioGeneration"]["presetId"] == "entusiasmado"
                    narration = finish_job(1)
                    assert narration["engineId"] == "drama3_local" and narration["intent"] == "voice_clone"
                    expect(page.get_by_role("img", name="Forma de onda da narração")).to_be_visible(timeout=12000)
                    expect(page.get_by_label("Prévia da narração")).to_have_attribute("src", narration["receipt"]["previewUrl"])
                    if os.environ.get("ARTIFEX_CAPTURE_SONUS") == "1":
                        page.screenshot(path=REPO / "evidence/sonus_drama3_roteiro.png", full_page=True, animations="disabled")

                    page.get_by_role("button", name="Trocar voz de vídeo", exact=True).click()
                    page.get_by_label("Arquivo", exact=True).set_input_files(video)
                    page.get_by_role("button", name="Importar arquivo").click()
                    selector = page.get_by_role("combobox", name="Voz autorizada")
                    selector.select_option(label="Referência sintética")
                    expect(page.get_by_role("combobox", name="Faixa de áudio")).to_have_value("1")
                    with page.expect_request("**/v1/codex/turns") as request:
                        page.get_by_role("button", name="Trocar voz e sincronizar").click(timeout=12000)
                    assert request.value.post_data_json["audioGeneration"]["profileId"] == "sonus_seed_vc_v1"
                    conversion = finish_job(2)
                    audio = page.get_by_label("Áudio com a voz convertida")
                    expect(audio).to_have_attribute("src", conversion["receipt"]["previewUrl"], timeout=12000)
                    assert conversion["receipt"]["audio"]["sourceSamples"] == conversion["receipt"]["audio"]["sampleCount"]
                    data = http.get(conversion["receipt"]["previewUrl"]).content
                    assert hashlib.sha256(data).hexdigest() == conversion["receipt"]["sha256"]
                    page.get_by_role("button", name="Ver vídeo com a nova voz").click()
                    page.wait_for_function("document.querySelector('.sonus-comparison video').muted && document.querySelector('.sonus-comparison audio').currentTime > 0.2")
                    page.get_by_role("button", name="Voltar ao áudio original").click()
                    expect(page.get_by_role("link", name="Baixar WAV sincronizado")).to_be_visible()
                    if os.environ.get("ARTIFEX_CAPTURE_SONUS") == "1":
                        page.screenshot(path=REPO / "evidence/sonus_drama3_conversao.png", full_page=True, animations="disabled")
                    page.get_by_role("button", name="Histórico", exact=True).click()
                    expect(page.get_by_role("article", name="Geração de áudio")).to_have_count(2)
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    browser.close()
            finally:
                if frontend.poll() is None:
                    frontend.terminate()
                    frontend.wait(timeout=5)
