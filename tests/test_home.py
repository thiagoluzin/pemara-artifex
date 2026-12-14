"""Exercita a Home no Vite com a API de desenvolvimento ativa."""

import os
import re
import subprocess
from uuid import uuid4
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect, sync_playwright

WEB_PORT = os.environ.get("ARTIFEX_HOME_TEST_PORT")
pytestmark = pytest.mark.skipif(
    not WEB_PORT, reason="Defina ARTIFEX_HOME_TEST_PORT para o E2E da Home"
)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        yield instance
        instance.close()


@pytest.fixture
def page(browser: Browser):
    instance = browser.new_page(viewport={"width": 1440, "height": 900})
    yield instance
    instance.close()


def open_home(page, *, chat=False):
    response = page.goto(f"http://127.0.0.1:{WEB_PORT}/")
    assert response.ok
    expect(page.get_by_role("heading", name="O que vamos criar?")).to_be_visible()
    if chat:
        page.get_by_role("button", name="Conversar com o Codex", exact=True).click()


def use_demo_projects(page):
    page.route(
        re.compile(r"/v1/projects\?limit=6$"),
        lambda route: route.fulfill(json={"items": [], "nextCursor": None}),
    )


def test_expired_maestro_session_recovers_without_resending_draft(page):
    login_required = {"error": {"code": "MAESTRO_LOGIN_REQUIRED", "message": "Entre com sua conta do Maestro."}}
    writes = []
    page.on("request", lambda request: writes.append(request.method) if request.method != "GET" else None)
    page.route("**/v1/capabilities", lambda route: route.fulfill(status=401, json=login_required))
    page.route("**/v1/health", lambda route: route.fulfill(status=401, json=login_required))
    page.set_viewport_size({"width": 390, "height": 844})
    open_home(page, chat=True)
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Conserve o plano de abertura da cena.")
    notice = page.get_by_role("region", name="Sessão do Maestro")
    expect(notice.get_by_role("alert")).to_contain_text("Sessão do Maestro expirada")
    expect(notice.get_by_role("link", name="Entrar em nova aba")).to_have_attribute("target", "_blank")
    assert page.locator(".remote-session").evaluate("element => element.scrollWidth <= element.clientWidth")
    verify = notice.get_by_role("button", name="Verificar acesso")
    verify.click()
    expect(notice.get_by_role("status")).to_contain_text("Acesso ainda indisponível")
    page.unroute("**/v1/health")
    page.unroute("**/v1/capabilities")
    with page.expect_response("**/v1/capabilities") as resumed:
        verify.click()
    assert resumed.value.ok
    expect(notice).to_have_count(0)
    expect(draft).to_have_value("Conserve o plano de abertura da cena.")
    assert not writes


def test_cinema_exposes_only_reference_slots_verified_by_the_runtime(page):
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
        "workerReady": True,
        "engines": [{
            "profileId": "h3_base_native_v1", "engineId": "h3_base_native", "name": "MiniMax H3 Base",
            "fixedSteps": None, "modes": {
                "text": {"available": True, "reasons": []},
                "reference": {"available": True, "reasons": [], "referenceCounts": [1, 2]},
            },
        }],
        "tiers": {"production": {"width": 1088, "height": 608, "steps": 10}},
    }))
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#cinema")
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    page.get_by_role("combobox", name="Modo de vídeo").select_option("reference")
    expect(page.get_by_text("Este modo aceita 1 a 2 referências.")).to_be_visible()
    add = page.get_by_role("button", name="Adicionar referência", exact=True)
    add.click()
    expect(add).to_have_count(0)
    page.get_by_role("button", name="Remover última referência").click()
    expect(add).to_be_visible()
    page.get_by_role("button", name="Modo simples", exact=True).click()
    expect(page.get_by_role("button", name="Adicionar foto", exact=True)).to_be_visible()
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    expect(page.get_by_label("Modo de vídeo", exact=True)).to_have_value("reference")


def test_models_show_exact_license_evidence_and_unresolved_adapter(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#modelos")
    section = page.locator("section.workspace-panel").filter(
        has=page.get_by_role("heading", name="Pika Flex", exact=True)
    )
    section.get_by_text("Origem e licenças", exact=True).click()
    expect(section.get_by_text("pika_h3_flex_ref2va_v1_bf16.safetensors", exact=True)).to_be_visible()
    expect(section.get_by_role("link", name="MiniMax H3 Community License").first).to_be_visible()
    assert section.evaluate("section => section.scrollWidth <= section.clientWidth")
    fix = page.locator("section.workspace-panel").filter(
        has=page.get_by_role("heading", name=re.compile(r"^Qwen-Image 2.1 \+"))
    )
    fix.get_by_text("Origem e licenças", exact=True).click()
    expect(fix.get_by_text("Licença ou origem a confirmar", exact=False)).to_be_visible()


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 720), (390, 844)])
def test_layout_and_real_capability_response(page, width, height):
    use_demo_projects(page)
    page.set_viewport_size({"width": width, "height": height})
    with page.expect_response("**/v1/capabilities") as capability:
        open_home(page, chat=True)
    capabilities = capability.value.json()
    if os.environ.get("ARTIFEX_EXPECT_CODEX") == "1":
        assert capabilities["assistant"]["reason"] == "CODEX_SESSION_READY"
    else:
        assert capabilities["assistant"]["status"] in ("available", "unavailable")
    generation = capabilities["generation"]
    assert generation["status"] in ("available", "unavailable")
    if os.environ.get("ARTIFEX_EXPECT_LOCAL_IMAGE") == "1":
        assert generation["reason"] == "LOCAL_IMAGE_READY"
        assert (generation["profile"]["width"], generation["profile"]["height"]) == (
            2560,
            1440,
        )
    expect(page.locator("#engine-status")).to_have_text(
        "Geração de imagem local disponível em Imago."
        if generation["status"] == "available"
        else "Motores de geração indisponíveis."
    )
    expect(page.get_by_role("button", name="Enviar ao Codex")).to_be_disabled()
    assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
        '.content, .panel, .modules, .projects'
    )].every(element => element.scrollWidth <= element.clientWidth)""")
    expect(page.locator(".project-card").first).to_be_hidden()
    page.get_by_text("Ver projetos de exemplo", exact=True).click()
    expect(page.locator(".project-card .demo-badge")).to_have_count(3)
    assert page.locator(".project-thumb").evaluate_all(
        "images => images.length === 3 && images.every(img => img.complete && img.naturalWidth === 576)"
    )

    if os.environ.get("ARTIFEX_CAPTURE_HOME") == "1" and width in (1440, 390):
        evidence = Path(__file__).resolve().parents[1] / "evidence"
        page.screenshot(
            path=evidence / f"fase_01_home_{width}x{height}.png", animations="disabled"
        )


def test_context_changes_by_keyboard_and_preserves_each_draft(page):
    writes = []
    page.on(
        "request",
        lambda request: (
            writes.append(request.method) if request.method != "GET" else None
        ),
    )
    open_home(page, chat=True)
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Crie uma cena de um farol.")
    draft.press("Enter")
    page.get_by_role("button", name=re.compile(r"^Criar imagem")).press("Enter")
    expect(page.get_by_role("heading", name="Criar imagem", exact=True)).to_be_focused()
    expect(page.get_by_role("button", name="Gerar imagem", exact=True)).to_be_visible()
    expect(page.get_by_label("Projeto da imagem")).to_have_count(0)
    page.get_by_role("button", name="Modo avançado").click()
    page.get_by_role("button", name="Conversar com o Codex").press("Enter")
    expect(draft).to_have_value("")
    draft.fill("Fotografe o farol ao amanhecer.")
    page.get_by_role("link", name="Voltar ao início").click()
    page.get_by_role("button", name=re.compile(r"^Criar vídeo")).click()
    expect(page.get_by_label("Como você imagina seu vídeo?")).to_have_value("Crie uma cena de um farol.\n")
    page.get_by_role("link", name="Voltar ao início").click()
    page.get_by_role("button", name=re.compile(r"^Criar imagem")).click()
    expect(draft).to_have_value("Fotografe o farol ao amanhecer.")
    page.get_by_role("button", name="Conversar com o Codex").click()

    advanced = page.locator(".advanced")
    expect(advanced).not_to_have_attribute("open", "")
    advanced.locator("summary").press("Enter")
    expect(advanced).to_have_attribute("open", "")
    assert writes == []


def test_search_focus_filter_and_demo_details(page):
    use_demo_projects(page)
    open_home(page)
    page.keyboard.press("Control+k")
    field = page.get_by_role("searchbox")
    expect(field).to_be_focused()
    field.fill("frequencia")
    field.press("Enter")
    expect(page.get_by_role("region", name="Projetos recentes")).to_be_focused()
    expect(page.locator(".project-card")).to_have_count(1)
    page.get_by_text("Ver projetos de exemplo", exact=True).click()
    page.locator(".project-card summary").press("Enter")
    expect(page.get_by_text(re.compile(r"Uma noite na cidade"))).to_be_visible()
    field.fill("sem resultados")
    expect(page.get_by_text("Nenhum projeto de exemplo encontrado.")).to_be_visible()


def test_mobile_menu_opens_and_navigates(page):
    page.set_viewport_size({"width": 390, "height": 844})
    open_home(page)
    menu = page.get_by_role("button", name="Menu principal")
    nav = page.get_by_role("navigation", name="Navegação principal")
    expect(nav).to_be_hidden()
    menu.press("Enter")
    expect(nav.get_by_role("button", name="Fechar navegação")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(nav.get_by_text("Ferramentas", exact=True)).to_be_focused()
    page.keyboard.press("Escape")
    expect(nav).to_be_hidden()
    expect(menu).to_be_focused()
    menu.press("Enter")
    expect(nav).to_be_visible()
    expect(nav.get_by_role("link", name="Minhas criações")).to_be_visible()
    nav.get_by_role("link", name="Projetos").press("Enter")
    expect(page.get_by_role("heading", name="Projetos", exact=True)).to_be_visible()
    expect(page.get_by_role("main")).to_be_focused()
    expect(nav).to_be_hidden()


def test_api_error_can_retry_without_enabling_send(page):
    route_pattern = "**/v1/capabilities"
    page.route(route_pattern, lambda route: route.fulfill(status=503))
    open_home(page, chat=True)
    expect(page.get_by_role("status")).to_have_text(
        "Não foi possível consultar a API local do ARTIFEX."
    )
    expect(page.get_by_role("button", name="Enviar ao Codex")).to_be_disabled()
    page.unroute(route_pattern)
    page.get_by_role("button", name="Verificar conexão").press("Enter")
    expect(page.locator("#engine-status")).to_have_text(
        re.compile(r"Geração de imagem local disponível|Motores de geração indisponíveis")
    )


def capabilities(status="available", reason="CODEX_SESSION_READY"):
    return {
        "schemaVersion": "1.0",
        "assistant": {"status": status, "reason": reason},
        "generation": {"status": "unavailable"},
    }


@pytest.fixture
def conversation(page):
    expected_requests = []
    state = {
        "status": "running",
        "text": "O farol",
        "disconnect": False,
        "canceled": [],
    }
    page.route("**/v1/capabilities", lambda route: route.fulfill(json=capabilities()))

    def handle_turn(route):
        request = route.request
        if request.url.endswith("/turns"):
            expected_requests.append(request.post_data_json)
            if state["disconnect"]:
                route.abort("connectionreset")
                return
            status, text = "pending", ""
        else:
            assert expected_requests, "A UI consultou um pedido não enviado"
            turn = expected_requests[-1]
            assert f"/{turn['conversationId']}/{turn['requestId']}" in request.url
            if request.url.endswith("/cancel"):
                assert request.method == "POST"
                state["canceled"].append(turn["requestId"])
                state.update(status="canceled")
            else:
                assert request.method == "GET"
            status, text = state["status"], state["text"]
        route.fulfill(
            status=202 if request.url.endswith("/turns") else 200,
            json={
                "requestId": expected_requests[-1]["requestId"],
                "status": status,
                "text": text,
                "error": None,
                "contextReset": False,
                "jobId": state.get("jobId"),
            },
        )

    page.route(re.compile(r"/v1/codex/turns(?:/|$)"), handle_turn)
    return expected_requests, state


def test_simple_video_preserves_text_after_failed_photo_and_reconnect(page, conversation):
    requests, _ = conversation
    options = {
        "workerReady": False,
        "engines": [{"profileId": "h3_base_native_v1", "name": "MiniMax H3 Base",
                     "modes": {"text": {"available": True, "reasons": []}}}],
        "tiers": {"production": {"width": 1088, "height": 608, "steps": 14}},
    }
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json=options))
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#cinema")
    field = page.get_by_label("Como você imagina seu vídeo?")
    submit = page.get_by_role("button", name="Gerar vídeo", exact=True)
    field.fill("Uma onda quebra nas pedras.")
    page.get_by_role("button", name="Animação", exact=True).click()
    expect(submit).to_be_disabled()
    options["workerReady"] = True
    page.get_by_role("button", name="Tentar de novo").click()
    expect(submit).to_be_enabled()
    page.get_by_label("Escolher foto").set_input_files({
        "name": "foto.jpg", "mimeType": "image/jpeg", "buffer": b"invalid",
    })
    expect(page.get_by_role("alert")).to_contain_text("A foto não foi adicionada")
    expect(submit).to_be_disabled()
    field.press("Control+Enter")
    page.get_by_role("button", name="Continuar sem essa foto").click()
    expect(submit).to_be_enabled()
    expect(field).to_have_value("Uma onda quebra nas pedras.")
    assert not requests


@pytest.mark.parametrize("mode", ["text", "first", "reference"])
def test_simple_video_from_home(page, conversation, mode):
    requests, state = conversation
    job_id = str(uuid4())
    state.update(status="completed", jobId=job_id)
    available = {"available": True, "reasons": []}
    options = {
        "workerReady": True,
        "engines": [{"profileId": "h3_base_native_v1", "name": "MiniMax H3 Base", "modes": {
            "text": available, "first": available, "reference": {**available, "referenceCounts": [1, 2]},
        }}],
        "tiers": {"production": {"width": 1088, "height": 608, "steps": 14}},
    }
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json=options))
    job = {"jobId": job_id, "status": "QUEUED", "mediaType": "video", "progress": 0, "receipt": None}
    page.route(f"**/v1/generations/{job_id}", lambda route: route.fulfill(json=job))
    page.route("**/example.mp4", lambda route: route.fulfill(body=b"", content_type="video/mp4"))
    open_home(page)
    collection = page.request.get(f"http://127.0.0.1:{WEB_PORT}/v1/quick").json()["collectionId"]
    page.get_by_role("button", name=re.compile("^Criar vídeo")).click()
    field = page.get_by_label("Como você imagina seu vídeo?")
    submit = page.get_by_role("button", name="Gerar vídeo", exact=True)
    field.fill("O farol acende e ilumina o mar.")
    expect(submit).to_be_disabled()
    page.get_by_role("button", name="Filmagem real").click()
    expect(submit).to_be_enabled()
    expect(page.get_by_label("Modo de vídeo", exact=True)).to_have_count(0)
    files = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo"
    ids = []

    def add_photo(name, button):
        with page.expect_file_chooser() as chooser:
            page.get_by_role("button", name=button).click()
        with page.expect_request(re.compile(r"/v1/assets/[0-9a-f-]+$")) as linked:
            chooser.value.set_files(files / name)
        ids.append(linked.value.url.split("/")[-1])
        expect(page.get_by_text(name, exact=True)).to_be_visible()

    if mode != "text":
        add_photo("atlas-boreal.webp", "Adicionar foto")
        expect(page.get_by_role("button", name="Começar com esta foto")).to_have_attribute("aria-pressed", "true")
    if mode == "reference":
        page.get_by_role("button", name="Usar como referência").click()
        add_photo("jardim-de-pedra.webp", "Adicionar outra referência")
        expect(page.get_by_role("button", name="Adicionar outra referência")).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.get_by_role("main").evaluate("el => el.scrollWidth <= el.clientWidth")
    assert not requests
    submit.click()
    expect(page.get_by_text("Seu vídeo está na fila.")).to_be_visible()
    expect(submit).to_be_disabled()
    assert len(requests) == 1
    assert requests[0]["module"] == "cinema" and requests[0]["prompt"] == "O farol acende e ilumina o mar."
    video = requests[0]["videoGeneration"]
    assert video["projectId"] == collection and video["profileId"] == "h3_base_native_v1"
    assert video["contentKind"] == "live_action" and video["userApproval"] is True
    assert video["clipMode"] == mode and video["referenceAssetIds"] == ids
    job.update(status="COMPLETED", receipt={"previewUrl": "/example.mp4"})
    expect(page.get_by_role("link", name="Baixar vídeo")).to_have_attribute("href", "/example.mp4")
    page.get_by_role("button", name="Usar o mesmo texto").click()
    expect(field).to_have_value("O farol acende e ilumina o mar.")
    assert len(requests) == 1


def test_cinema_creates_reviews_and_continues_on_the_same_screen(page, conversation, tmp_path):
    requests, state = conversation
    collection, job_id, video_id, anchor_id = (str(uuid4()) for _ in range(4))
    page.route("**/v1/quick", lambda route: route.fulfill(json={"collectionId": collection, "videoReady": True}))
    modes = {name: {"available": True, "reasons": []} for name in ("text", "first")}
    fast = "fasth3_text_video_v1"
    base = "h3_base_native_v1"
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
        "workerReady": True, "engines": [
            {"profileId": base, "name": "MiniMax H3 Base", "modes": modes},
            {"profileId": fast, "name": "FastH3 V2", "modes": {"text": modes["text"]}},
        ], "tiers": {"production": {"width": 1088, "height": 608, "steps": 10}},
    }))
    poster = "/fixture-cinema-poster.webp"
    source = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo/atlas-boreal.webp"
    page.route(f"**{poster}", lambda route: route.fulfill(path=source, content_type="image/webp"))
    media = tmp_path / "cinema.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=144x256:rate=24",
        "-frames:v", "124", "-c:v", "libx264", "-preset", "ultrafast", "-movflags", "+faststart", str(media),
    ], check=True, timeout=20)
    media_bytes = media.read_bytes()

    def serve_video(route):
        bounds = re.fullmatch(r"bytes=(\d+)-(\d*)", route.request.headers.get("range", ""))
        if bounds:
            start = int(bounds[1])
            end = min(int(bounds[2]) if bounds[2] else len(media_bytes) - 1, len(media_bytes) - 1)
            route.fulfill(status=206, content_type="video/mp4", body=media_bytes[start:end + 1], headers={
                "Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(media_bytes)}",
            })
        else:
            route.fulfill(body=media_bytes, content_type="video/mp4", headers={"Accept-Ranges": "bytes"})

    page.route("**/fixture-cinema.mp4", serve_video)
    job = {"jobId": job_id, "projectId": collection, "mediaType": "video", "status": "QUEUED",
           "stage": None, "progress": 0, "engineId": "fasth3_text_video", "receipt": None}
    page.route(f"**/v1/generations?projectId={collection}&mediaType=video", lambda route: route.fulfill(json={
        "items": [job] if requests else [],
    }))
    anchor = {"id": anchor_id, "projectId": collection, "kind": "image", "filename": "quadro-final.png", "thumbnailUrl": poster}
    page.route("**/v1/assets?*", lambda route: route.fulfill(json={"items": [], "nextCursor": None}))
    page.route(f"**/v1/assets/{anchor_id}", lambda route: route.fulfill(json=anchor))
    page.route(f"**/v1/assets/{video_id}/frames", lambda route: route.fulfill(status=409, json={
        "error": {"code": "ASSET_DUPLICATE", "message": "Quadro já registrado.", "details": {"assetId": anchor_id}},
    }))
    open_home(page)
    expect(page.get_by_role("button", name=re.compile("^Criar vídeo"))).to_be_visible()
    for label in ("Continuar vídeo", "Montar filme", "Criar imagem", "Criar áudio", "Compor música"):
        expect(page.locator(".module-card").filter(has_text=label)).to_be_visible()
    page.get_by_role("button", name=re.compile(r"^Criar vídeo")).click()
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    url = page.url
    results = page.get_by_role("region", name="Resultados", exact=True)
    expect(results.get_by_text("Os vídeos da fila e os resultados aparecem aqui.")).to_be_visible()
    expect(page.get_by_role("combobox", name="Motor de vídeo")).to_be_hidden()
    page.get_by_text(re.compile(r"^Opções de vídeo")).press("Enter")
    page.get_by_role("combobox", name="Motor de vídeo").select_option(fast)
    page.get_by_text(re.compile(r"^Opções de vídeo")).press("Enter")
    draft = page.get_by_role("textbox", name="O que você quer pedir ao Codex?")
    draft.fill("Um farol se acende ao anoitecer.")
    page.get_by_role("combobox", name="Tipo de produção").select_option("animation")
    state.update(status="completed", jobId=job_id)
    page.get_by_role("button", name="Gerar vídeo").press("Enter")
    expect(results.get_by_role("status", name="Estado da geração")).to_have_text("Na fila")
    expect(draft).to_have_value("")
    job.update(status="COMPLETED", receipt={
        "artifactId": video_id, "previewUrl": "/fixture-cinema.mp4", "thumbnailUrl": poster,
        "fps": 24, "durationSeconds": 124 / 24, "width": 144, "height": 256, "contentKind": "animation",
    })
    player = results.get_by_label("Prévia do vídeo gerado")
    expect(player).to_be_visible()
    player.evaluate("element => element.play()")
    page.wait_for_function("document.querySelector('.cinema-result video').currentTime > 0")
    player.evaluate("element => { element.pause(); element.currentTime = 1.02 }")
    page.wait_for_function("""() => {
        const video = document.querySelector('.cinema-result video')
        return video.paused && !video.seeking && Math.abs(video.currentTime - 1.02) < 0.01
    }""")
    player.hover()
    assert player.evaluate("video => video.paused")
    expect(results.get_by_role("button", name="Usar quadro exibido")).to_be_visible()
    extend = results.get_by_role("button", name="Continuar do último quadro")
    expect(extend).to_be_disabled()
    results.get_by_label("Motor para continuar").select_option(base)
    if capture := os.environ.get("PEMARA_CINEMA_CAPTURE"):
        page.screenshot(path=Path(capture) / "cinema-desktop.png", animations="disabled")
    with page.expect_request(f"**/v1/assets/{video_id}/frames") as extraction:
        extend.click()
    assert extraction.value.post_data_json["frame"] == 123
    expect(draft).to_be_focused()
    expect(page.get_by_text("Quadro 124 como âncora inicial.", exact=False)).to_be_visible()
    expect(page.get_by_role("combobox", name="Âncora inicial")).to_have_value(anchor_id)
    expect(page.get_by_role("combobox", name="Tipo de produção")).to_have_value("animation")
    expect(page).to_have_url(url)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
    page.get_by_role("button", name="Ver resultados").press("Enter")
    expect(results.get_by_role("heading", name="Resultados")).to_be_focused()
    page.wait_for_function("""() => {
        const video = document.querySelector('.cinema-result video')
        return Math.abs(video.currentTime - 1.02) < 0.01 && !video.seeking
    }""", timeout=5000)
    with page.expect_request(f"**/v1/assets/{video_id}/frames") as displayed:
        results.get_by_role("button", name="Usar quadro exibido").click()
    assert displayed.value.post_data_json["frame"] == 24
    expect(page.get_by_text("Quadro 25 como âncora inicial.", exact=False)).to_be_visible()
    if capture:
        page.screenshot(path=Path(capture) / "cinema-mobile.png", animations="disabled", full_page=True)
    draft.fill("A câmera se aproxima lentamente do farol.")
    with page.expect_request("**/v1/codex/turns") as continuation:
        page.get_by_role("button", name="Gerar vídeo").press("Enter")
    payload = continuation.value.post_data_json["videoGeneration"]
    assert (payload["projectId"], payload["profileId"], payload["clipMode"]) == (collection, base, "first")
    assert payload["referenceAssetIds"] == [anchor_id]
    assert payload["orientation"] == "portrait"
    assert len(requests) == 2
    expect(page).to_have_url(url)


def test_cinema_previews_ordered_clips_and_keeps_the_sequence_per_destination(page, tmp_path):
    collection, project, first, second = (str(uuid4()) for _ in range(4))
    page.route("**/v1/quick", lambda route: route.fulfill(json={"collectionId": collection, "videoReady": True}))
    page.route("**/v1/projects?limit=100", lambda route: route.fulfill(json={"items": [
        {"project": {"id": project, "name": "Outro projeto"}},
    ]}))
    jobs = [{"jobId": str(uuid4()), "projectId": collection, "mediaType": "video", "status": "COMPLETED",
             "receipt": {"artifactId": identifier, "previewUrl": f"/v1/assets/{identifier}/preview"}}
            for identifier in (first, second)]
    page.route("**/v1/generations?*", lambda route: route.fulfill(json={
        "items": jobs if f"projectId={collection}" in route.request.url else [],
    }))
    media = tmp_path / "sequence.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=24",
        "-frames:v", "24", "-c:v", "libx264", "-preset", "ultrafast", "-movflags", "+faststart", str(media),
    ], check=True, timeout=20)
    page.route("**/v1/assets/*/preview", lambda route: route.fulfill(path=media, content_type="video/mp4"))
    poster = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo/atlas-boreal.webp"
    page.route("**/v1/assets/*/thumbnail", lambda route: route.fulfill(path=poster, content_type="image/webp"))
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#cinema")
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    cinema_url = page.url
    cards = page.get_by_role("article", name="Vídeo gerado")
    cards.nth(0).get_by_role("button", name="Adicionar à sequência").click()
    cards.nth(1).get_by_role("button", name="Adicionar à sequência").click()
    sequence = page.get_by_role("region", name="Prévia da sequência")
    video = sequence.get_by_label("Player da sequência")
    expect(video).to_have_attribute("src", f"/v1/assets/{first}/preview")
    sequence.get_by_role("button", name="Mover clipe 2 para cima").click()
    expect(video).to_have_attribute("src", f"/v1/assets/{second}/preview")
    sequence.get_by_role("button", name="Reproduzir sequência").click()
    expect(video).to_have_attribute("src", f"/v1/assets/{first}/preview")
    expect(sequence.get_by_role("status")).to_have_text("Clipe 2 de 2 · Fim da sequência.")
    expect(page).to_have_url(cinema_url)
    page.reload()
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    expect(video).to_have_attribute("src", f"/v1/assets/{second}/preview")
    destination = page.get_by_role("combobox", name="Salvar em")
    destination.select_option(project)
    expect(sequence).to_have_count(0)
    destination.select_option("")
    expect(video).to_have_attribute("src", f"/v1/assets/{second}/preview")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
    if capture := os.environ.get("PEMARA_SEQUENCE_CAPTURE"):
        sequence.screenshot(path=Path(capture) / "sequencia.png", animations="disabled")
    sequence.get_by_role("button", name="Remover clipe 1 da sequência").click()
    expect(video).to_have_attribute("src", f"/v1/assets/{first}/preview")


def test_musica_generates_without_any_projects(page, conversation):
    requests, state = conversation
    collection_id = str(uuid4())
    state.update(jobId=str(uuid4()), status="completed")
    page.route("**/v1/projects?*", lambda r: r.fulfill(json={"items": []}))
    page.route("**/v1/music", lambda r: r.fulfill(json={
        "collectionId": collection_id,
        "engines": [{"id": "music_ace_turbo_v1", "name": "ACE-Step", "available": True,
                     "minDurationSeconds": 10, "maxDurationSeconds": 120, "reasons": []}],
        "genres": [{"id": "death_metal", "name": "Death Metal"}],
    }))
    page.route("**/v1/generations?*", lambda r: r.fulfill(json={"items": []}))
    open_home(page)
    with page.expect_request(f"**/v1/generations?projectId={collection_id}&mediaType=audio&intent=music"):
        page.locator(".module-card").filter(has_text="Música").click()
    expect(page.get_by_label("Salvar em")).to_have_value("")
    page.get_by_label("Gênero musical").select_option(label="Death Metal")
    button = page.get_by_role("button", name="Gerar música")
    expect(button).to_be_disabled()
    page.get_by_role("checkbox").check()
    with page.expect_response("**/v1/codex/turns"):
        button.click()
    assert len(requests) == 1
    consent = requests[0]["audioGeneration"]
    assert (consent["projectId"], consent["profileId"], consent["genre"]) == (
        collection_id, "music_ace_turbo_v1", "death_metal"
    )
    expect(page.get_by_role("heading", name="Histórico de músicas")).to_be_visible()
    expect(page).to_have_url(re.compile(r"#musica$"))


def test_imago_requires_one_explicit_local_approval(page, conversation):
    requests, state = conversation
    project_id, job_id = str(uuid4()), str(uuid4())
    state.update(jobId=job_id, status="completed", text="Fixture: imagem enfileirada.")
    mock = capabilities()
    mock["generation"] = {
        "status": "available",
        "reason": "LOCAL_IMAGE_READY",
        "profile": {
            "id": "h3_image_2560_v1",
            "engineId": "minimax_h3_image",
            "name": "H3 Image",
            "width": 2560,
            "height": 1440,
            "aspectRatio": "16:9",
        },
    }
    page.route("**/v1/capabilities", lambda route: route.fulfill(json=mock))
    page.route(
        re.compile(r"/v1/projects\?limit=100$"),
        lambda route: route.fulfill(
            json={
                "items": [
                    {
                        "project": {"id": project_id, "name": "Projeto de fixture"},
                    }
                ]
            }
        ),
    )
    page.route(
        f"**/v1/generations/{job_id}",
        lambda route: route.fulfill(
            json={
                "jobId": job_id,
                "projectId": project_id,
                "status": "WAITING_FOR_RESOURCES",
                "stage": "INSUFFICIENT_RESOURCES",
                "cancellationRequested": False,
                "receipt": None,
                "error": None,
            }
        ),
    )
    open_home(page)
    page.get_by_role("button", name=re.compile(r"^Criar imagem")).press("Enter")
    page.get_by_role("button", name="Modo avançado").click()
    page.get_by_role("button", name="Conversar com o Codex").click()
    approve = page.get_by_role("checkbox", name="Autorizar uma imagem local")
    expect(approve).not_to_be_checked()
    approve.check()
    page.get_by_label("O que você quer pedir ao Codex?").fill(
        "Uma ilustração de teste."
    )
    send = page.get_by_role("button", name="Enviar ao Codex")
    expect(send).to_be_disabled()
    page.get_by_label("Projeto da imagem").select_option(project_id)
    send.press("Enter")
    expect(page.get_by_role("status", name="Estado da geração")).to_have_text(
        "Aguardando recursos"
    )
    expect(approve).not_to_be_checked()
    assert requests[0]["generation"] == {
        "projectId": project_id,
        "profileId": "h3_image_2560_v1",
        "aspectRatio": "16:9",
        "engineSelection": {"mode": "manual", "engineId": "minimax_h3_image"},
        "userApproval": True,
    }
    assert len(requests) == 1


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_chat_streams_increments_and_sends_preferences_by_keyboard(
    page, conversation, width, height
):
    page.set_viewport_size({"width": width, "height": height})
    requests, state = conversation
    open_home(page, chat=True)
    expect(page.locator("#assistant-status")).to_have_text("Codex conectado.")
    expect(page.locator("#engine-status")).to_have_text(
        "Motores de geração indisponíveis."
    )

    advanced = page.locator(".advanced")
    expect(advanced).not_to_have_attribute("open", "")
    advanced.locator("summary").press("Enter")
    page.get_by_label("Duração desejada").select_option("30")
    page.get_by_label("Proporção desejada").select_option("16:9")
    page.get_by_label("Estilo desejado").fill("Suspense")
    advanced.locator("summary").press("Enter")
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Crie uma cena curta de um farol.")
    draft.press("Control+Enter")
    draft.press("Control+Enter")

    transcript = page.get_by_role("list", name="Conversa de cinema")
    expect(transcript).to_contain_text("O farol")
    expect(page.get_by_role("status", name="Estado do pedido")).to_have_text(
        "Codex está respondendo…"
    )
    expect(page.get_by_role("button", name="Enviar ao Codex")).to_be_disabled()
    assert len(requests) == 1
    assert requests[0]["preferences"] == {
        "durationSeconds": 30,
        "format": "16:9",
        "style": "Suspense",
    }
    assert requests[0]["module"] == "cinema"

    state.update(
        status="completed",
        text="O farol acende quando a última embarcação cruza a baía.",
    )
    expect(transcript).to_contain_text(state["text"])
    expect(draft).to_have_value("")
    expect(page.get_by_role("status", name="Estado do pedido")).to_have_text(
        "Resposta concluída."
    )
    assert page.evaluate(
        "document.documentElement.scrollWidth === document.documentElement.clientWidth"
    )

    if os.environ.get("ARTIFEX_CAPTURE_HOME") == "1":
        evidence = Path(__file__).resolve().parents[1] / "evidence"
        if width == 390:
            page.locator("#panel-title").evaluate(
                "heading => heading.scrollIntoView({block: 'start'})"
            )
        page.screenshot(
            path=evidence / f"fase_01_conversa_{width}x{height}.png",
            animations="disabled",
        )


def test_chat_can_cancel_and_keep_draft(page, conversation):
    requests, state = conversation
    open_home(page, chat=True)
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Rascunho que deve continuar disponível.")
    page.get_by_role("button", name="Enviar ao Codex").click()
    expect(page.get_by_role("status", name="Estado do pedido")).to_have_text(
        "Codex está respondendo…"
    )
    page.get_by_role("button", name="Cancelar pedido").press("Enter")
    expect(page.get_by_role("status", name="Estado do pedido")).to_have_text(
        "Pedido cancelado. O rascunho foi preservado."
    )
    assert state["canceled"] == [requests[0]["requestId"]]
    expect(draft).to_have_value("Rascunho que deve continuar disponível.")
    page.get_by_role("button", name=re.compile(r"^Criar imagem")).click()
    expect(page.get_by_label("Como você imagina sua imagem?")).to_have_value("")
    expect(page.get_by_role("list", name="Conversa de cinema")).to_have_count(0)


def test_chat_recovers_unconfirmed_submit_without_sending_again(page, conversation):
    requests, state = conversation
    state["disconnect"] = True
    open_home(page, chat=True)
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Um pedido que chegou antes de cair a conexão.")
    send = page.get_by_role("button", name="Enviar ao Codex")
    send.click()
    recover = page.get_by_role("button", name="Consultar pedido")
    expect(recover).to_be_visible()
    expect(draft).to_have_value("Um pedido que chegou antes de cair a conexão.")
    expect(send).to_be_disabled()
    state.update(status="completed", text="Resposta recuperada da mesma conversa.")
    recover.press("Space")
    expect(page.get_by_role("list", name="Conversa de cinema")).to_contain_text(
        state["text"]
    )
    assert len(requests) == 1


def test_sign_in_required_preserves_draft_when_rechecking(page):
    pattern = "**/v1/capabilities"
    page.route(
        pattern,
        lambda route: route.fulfill(
            json=capabilities("unavailable", "CODEX_LOGIN_REQUIRED")
        ),
    )
    open_home(page, chat=True)
    expect(page.locator("#assistant-status")).to_contain_text("Entre no Codex")
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Pedido guardado enquanto verifico a conta.")
    send = page.get_by_role("button", name="Enviar ao Codex")
    expect(send).to_be_disabled()

    page.unroute(pattern)
    page.route(pattern, lambda route: route.fulfill(json=capabilities()))
    page.get_by_role("button", name="Verificar conexão").click()
    expect(send).to_be_enabled()
    expect(draft).to_have_value("Pedido guardado enquanto verifico a conta.")


def test_flow_scenebuilder_ingredients_and_camera_presets(page, tmp_path):
    collection = str(uuid4())
    project_id = str(uuid4())
    video_id = str(uuid4())
    page.route("**/v1/quick", lambda route: route.fulfill(json={"collectionId": collection, "videoReady": True}))
    page.route("**/v1/projects?limit=100", lambda route: route.fulfill(json={
        "items": [{"project": {"id": project_id, "name": "Curta Flow", "kind": "film", "aspectRatio": "16:9", "summary": "", "revision": 1, "createdAt": "2026-11-28T00:00:00Z", "updatedAt": "2026-11-28T00:00:00Z"}, "sceneCount": 1}],
        "nextCursor": None,
    }))
    page.route(f"**/v1/projects/{project_id}", lambda route: route.fulfill(json={
        "project": {"id": project_id, "name": "Curta Flow", "kind": "film", "aspectRatio": "16:9", "summary": "", "revision": 1, "createdAt": "2026-11-28T00:00:00Z", "updatedAt": "2026-11-28T00:00:00Z"},
        "episodes": [],
        "scenes": [],
        "takes": [],
    }))
    page.route(f"**/v1/projects/{project_id}/timeline", lambda route: route.fulfill(json={
        "currentRevision": 1,
        "history": [{"revision": 1, "source": "manual", "createdAt": "2026-11-28T00:00:00Z"}],
        "backgroundJobs": [],
        "timeline": {
            "id": str(uuid4()),
            "projectId": project_id,
            "name": "Montagem",
            "width": 1088,
            "height": 608,
            "fps": 24,
            "revision": 1,
            "durationFrames": 24,
            "tracks": [{"id": "t-video", "kind": "video", "name": "Vídeo", "position": 0}],
            "clips": [{"id": "c-1", "trackId": "t-video", "assetId": video_id, "startFrame": 0, "sourceInFrame": 0, "sourceOutFrame": 24, "volume": 1}],
            "assets": [{"id": video_id, "projectId": project_id, "kind": "video", "filename": "take-flow.mp4", "sha256": "a" * 64, "sizeBytes": 1024, "mime": "video/mp4", "createdAt": "2026-11-28T00:00:00Z", "width": 1088, "height": 608, "durationSeconds": 1.0, "previewUrl": "/fixture-flow.mp4", "thumbnailUrl": "/fixture-flow.webp"}],
        },
    }))
    page.route(f"**/v1/projects/{project_id}/timeline/exports", lambda route: route.fulfill(json={"items": []}))
    automatic = []
    page.on("request", lambda req: automatic.append(req.method) if req.url.endswith("/background-repairs/automatic") else None)
    page.route(f"**/v1/projects/{project_id}/cinema", lambda route: route.fulfill(json={"characters": [], "versions": []}))
    page.route("**/v1/codex/projects/*/drafts", lambda route: route.fulfill(json={"items": []}))
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
        "workerReady": True,
        "engines": [{"profileId": "h3_base_native_v1", "engineId": "h3_base_native", "name": "MiniMax H3 Base", "fixedSteps": None, "modes": {"text": {"available": True, "reasons": []}}}],
        "tiers": {"production": {"width": 1088, "height": 608, "steps": 10}},
    }))
    media = tmp_path / "flow.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=24",
        "-frames:v", "24", "-c:v", "libx264", "-preset", "ultrafast", "-movflags", "+faststart", str(media),
    ], check=True, timeout=20)
    poster = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo/atlas-boreal.webp"
    page.route("**/fixture-flow.mp4", lambda route: route.fulfill(path=media, content_type="video/mp4"))
    page.route("**/fixture-flow.webp", lambda route: route.fulfill(path=poster, content_type="image/webp"))
    page.route("**/v1/assets?*", lambda route: route.fulfill(json={"items": [], "nextCursor": None}))
    page.route("**/v1/generations?*", lambda route: route.fulfill(json={
        "items": [{
            "jobId": str(uuid4()), "projectId": collection, "mediaType": "video", "status": "COMPLETED",
            "stage": "COMPLETED", "progress": 1, "engineId": "h3_base_native", "cancellationRequested": False,
            "error": None,
            "receipt": {
                "artifactId": video_id, "previewUrl": "/fixture-flow.mp4", "thumbnailUrl": "/fixture-flow.webp",
                "width": 160, "height": 90, "fps": 24, "frames": 24, "durationSeconds": 1.0,
                "seed": 42, "sha256": "b" * 64, "engineVersion": "0.45.0", "workflowHash": "h" * 12,
            },
        }],
    }))

    page.goto(f"http://127.0.0.1:{WEB_PORT}/#cinema")
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    ingredients_toggle = page.get_by_role("button", name="Referências da cena", exact=True)
    ingredients_toggle.click()
    expect(page.get_by_role("region", name="Ingredientes da cena")).to_be_visible()
    ingredients_toggle.click()

    page.get_by_text(re.compile(r"^Opções de vídeo")).click()
    page.get_by_role("button", name="Push-in", exact=True).click()
    expect(page.get_by_role("combobox", name="Direção textual de câmera")).to_have_value(
        "A câmera se aproxima lentamente do sujeito em uma trajetória contínua."
    )

    page.get_by_role("button", name="Inspecionar", exact=True).click()
    dialog = page.get_by_role("dialog", name="Inspecionar mídia")
    expect(dialog).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    page.get_by_role("link", name="Montagem", exact=True).click()
    expect(page.get_by_role("heading", name="Montagem do projeto", exact=True)).to_be_visible()
    selector = page.get_by_role("combobox", name="Projeto", exact=True)
    expect(selector).to_have_value("")
    expect(page.get_by_role("region", name="Monitor de sequência")).to_have_count(0)
    selector.select_option(project_id)
    expect(page.get_by_role("region", name="Monitor de sequência")).to_be_visible()
    expect(page.get_by_role("button", name="Estender último clipe no Cinema")).to_be_visible()
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    expect(page.get_by_role("button", name="Modo simples", exact=True)).to_be_visible()
    page.get_by_role("button", name="Modo simples", exact=True).click()
    assert not automatic
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def test_obsidian_flow_covers_camera_popover_imago_looks_and_models_filters(page):
    collection = str(uuid4())
    film_id = str(uuid4())
    photo_id = str(uuid4())
    asset_id = str(uuid4())
    poster = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo/atlas-boreal.webp"

    film_proj = {
        "id": film_id,
        "name": "Filme Capa Real",
        "kind": "film",
        "aspectRatio": "16:9",
        "summary": "",
        "revision": 1,
        "createdAt": "2026-11-29T00:00:00Z",
        "updatedAt": "2026-11-29T00:00:00Z",
    }
    photo_proj = {
        "id": photo_id,
        "name": "Ensaio Fotografia",
        "kind": "photo",
        "aspectRatio": "16:9",
        "summary": "",
        "revision": 1,
        "createdAt": "2026-11-29T00:00:00Z",
        "updatedAt": "2026-11-29T00:00:00Z",
    }

    page.route("**/v1/quick", lambda r: r.fulfill(json={"collectionId": collection, "videoReady": True, "generationReady": True}))
    page.route(
        re.compile(r"/v1/projects\?"),
        lambda r: r.fulfill(json={
            "items": [
                {"project": film_proj, "sceneCount": 1, "coverUrl": "/fixture-cover.webp"},
                {"project": photo_proj, "sceneCount": 0, "coverUrl": None},
            ],
            "nextCursor": None,
        }),
    )
    page.route(f"**/v1/projects/{film_id}", lambda r: r.fulfill(json={
        "project": film_proj, "episodes": [], "scenes": [], "takes": [],
    }))
    page.route("**/fixture-cover.webp", lambda r: r.fulfill(path=poster, content_type="image/webp"))
    page.route("**/v1/cinema/options", lambda r: r.fulfill(json={
        "workerReady": True,
        "engines": [{
            "profileId": "h3_base_native_v1",
            "engineId": "h3_base_native",
            "name": "MiniMax H3 Base",
            "fixedSteps": None,
            "modes": {"text": {"available": True, "reasons": []}, "first": {"available": True, "reasons": []}},
        }],
        "tiers": {"production": {"width": 1088, "height": 608, "steps": 10}},
    }))
    page.route("**/v1/codex/projects/*/drafts", lambda r: r.fulfill(json={"items": []}))
    page.route("**/v1/assets?*", lambda r: r.fulfill(json={"items": [], "nextCursor": None}))

    def handle_generations(route):
        url = route.request.url
        if "mediaType=" in url:
            route.fulfill(json={"items": []})
        else:
            route.fulfill(json={
                "items": [{
                    "jobId": str(uuid4()),
                    "projectId": collection,
                    "mediaType": "image",
                    "status": "COMPLETED",
                    "stage": "COMPLETED",
                    "progress": 1,
                    "engineId": "qwen_image_21",
                    "cancellationRequested": False,
                    "error": None,
                    "receipt": {
                        "artifactId": asset_id,
                        "previewUrl": "/fixture-cover.webp",
                        "thumbnailUrl": "/fixture-cover.webp",
                        "width": 640,
                        "height": 360,
                        "seed": 7,
                        "sha256": "c" * 64,
                        "engineVersion": "0.45.0",
                        "workflowHash": "w" * 12,
                    },
                }]
            })

    page.route("**/v1/generations?*", handle_generations)

    # 1. #inicio: capa real e filtros por categoria
    open_home(page)
    cover = page.locator(".flow-tile-cover").first
    expect(cover).to_be_visible()
    filters = page.get_by_role("group", name="Filtrar projetos por categoria")
    filters.get_by_role("button", name="Fotografia", exact=True).click()
    expect(page.get_by_text("Filme Capa Real")).to_have_count(0)
    expect(page.get_by_text("Ensaio Fotografia")).to_be_visible()
    filters.get_by_role("button", name="Todos", exact=True).click()
    expect(page.get_by_text("Filme Capa Real")).to_be_visible()

    resume = page.locator(".flow-project-tile").filter(has_text="Filme Capa Real").get_by_role("link", name="Continuar edição")
    expect(resume).to_have_attribute("href", f"#projetos/{film_id}/timeline")
    resume.click()
    expect(page.get_by_role("button", name="Continuação e edição", exact=True)).to_have_attribute("aria-pressed", "true")

    # 2. #cinema: gatilho e popover Direção de câmera
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#cinema")
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    page.get_by_role("button", name="Câmera: Livre", exact=True).click()
    cam_dialog = page.get_by_role("dialog", name="Direção de câmera")
    expect(cam_dialog).to_be_visible()
    cam_dialog.get_by_role("button", name=re.compile(r"Push-in$")).click()
    expect(cam_dialog).to_have_count(0)
    expect(page.get_by_role("button", name=re.compile(r"Câmera:\s*Push-in"))).to_be_visible()

    # 3. #imago: vitrine Estilos Visuais sincronizada com Perfil visual
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#imago")
    page.get_by_role("button", name="Modo avançado").click()
    looks_region = page.get_by_role("region", name="Estilos Visuais · Imago")
    looks_region.get_by_text("Explorar estilos de imagem").click()
    looks_region.get_by_role("button", name=re.compile(r"Cinema$")).click()
    page.get_by_text(re.compile(r"^Opções de imagem")).click()
    expect(page.get_by_label("Perfil visual")).to_have_value(
        "Plano cinematográfico, iluminação motivada e profundidade de campo seletiva."
    )

    # 4. #avulsos: cards concluídos media-first sem progressbar
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#avulsos")
    expect(page.get_by_role("status", name="Estado da geração")).to_be_visible()
    expect(page.get_by_role("progressbar")).to_have_count(0)
    expect(page.get_by_role("link", name="Animar no Cinema", exact=True)).to_be_visible()

    # 5. #modelos: filtros Bento por mídia
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#modelos")
    model_filters = page.get_by_role("group", name="Filtrar modelos por mídia")
    model_filters.get_by_role("button", name="Vídeo", exact=True).click()
    expect(page.get_by_role("heading", name="MiniMax H3 Base", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="MiniMax H3 Image", exact=True)).to_have_count(0)
    model_filters.get_by_role("button", name="Todos", exact=True).click()
    expect(page.get_by_role("heading", name="MiniMax H3 Image", exact=True)).to_be_visible()

    # 6. #projetos/<id>: atalho direto Abrir no Flow -> e responsividade 390x844
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#projetos/{film_id}")
    expect(page.get_by_role("link", name="Abrir montagem", exact=True)).to_have_attribute("href", f"#flow/{film_id}")
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


@pytest.mark.parametrize("width", [390, 1440])
def test_simple_navigation_and_project_form(page, width):
    page.set_viewport_size({"width": width, "height": 900})
    open_home(page)
    if width == 390:
        page.get_by_role("button", name="Menu principal").click()
    nav = page.get_by_role("navigation", name="Navegação principal")
    expect(nav.get_by_role("link")).to_have_count(4)
    expect(nav.get_by_role("link", name="Galeria", exact=True)).to_have_attribute("href", "#avulsos")
    nav.get_by_text("Ferramentas", exact=True).press("Enter")
    expect(nav.get_by_role("link", name="Vídeo · Cinema", exact=True)).to_be_visible()
    nav.get_by_role("link", name="Modelos").press("Escape")
    expect(nav.get_by_text("Ferramentas", exact=True)).to_be_focused()
    if width == 390:
        nav.get_by_role("button", name="Fechar navegação").click()
    page.get_by_role("link", name="Novo projeto", exact=True).click()
    expect(page.get_by_role("form", name="Novo projeto")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


@pytest.mark.parametrize("width", [390, 1366])
def test_return_to_simple_after_advanced_choices(page, width):
    page.set_viewport_size({"width": width, "height": 844})
    writes = []
    page.on("request", lambda req: writes.append(req.method) if req.method != "GET" else None)
    advanced = page.get_by_role("button", name="Modo avançado", exact=True)
    back = page.get_by_role("button", name="Modo simples", exact=True)
    for route in ("cinema", "imago", "sonus"):
        page.goto(f"http://127.0.0.1:{WEB_PORT}/#{route}")
        prompt = page.locator("#spoken-text" if route == "sonus" else "#creation-request")
        prompt.fill("Uma caminhada pela floresta.")
        advanced.click()
        expect(back).to_be_in_viewport(ratio=0.99)
        if route == "cinema":
            page.get_by_role("button", name="Câmera: Livre", exact=True).click()
            page.get_by_role("button", name=re.compile(r"Push-in$")).click()
        if route == "imago":
            page.get_by_label("Modo de imagem", exact=True).select_option("mask")
        back.click()
        expect(advanced).to_be_visible()
        expect(prompt).to_have_value("Uma caminhada pela floresta.")
        if route != "sonus":
            advanced.click()
            if route == "cinema":
                expect(page.get_by_role("button", name="Câmera: Push-in")).to_be_visible()
            else:
                expect(page.get_by_label("Modo de imagem", exact=True)).to_have_value("mask")
            back.click()
            expect(advanced).to_be_visible()
    assert not writes


@pytest.mark.parametrize("width", [390, 1366])
def test_internal_workspaces_navigation_and_layout(page, width):
    page.set_viewport_size({"width": width, "height": 840})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    for route, heading in (
        ("cinema", "Criar vídeo"), ("imago", "Criar imagem"), ("flow", "Montagem do projeto"),
        ("projetos", "Projetos"), ("biblioteca", "Minhas criações"), ("avulsos", "Galeria de criações"),
        ("sonus", "Texto para voz"), ("musica", "Compor música"),
        ("modelos", "Modelos"), ("perfis", "Perfis dos motores"),
    ):
        page.goto(f"http://127.0.0.1:{WEB_PORT}/#{route}")
        main = page.get_by_role("main")
        expect(main.get_by_role("heading", name=heading, exact=True).first).to_be_visible()
        if route in ("cinema", "imago"):
            prompt = main.locator("#creation-request")
            expect(prompt).to_be_visible()
            expect(main.get_by_label("Motor de vídeo", exact=True)).to_have_count(0)
            main.get_by_role("button", name="Modo avançado").click()
            options = main.get_by_text(re.compile("^Opções de " + ("vídeo" if route == "cinema" else "imagem")))
            expect(options).to_be_visible()
            expect(options.locator("..")).not_to_have_attribute("open", "")
            options.press("Enter")
            expect(options.locator("..")).to_have_attribute("open", "")
        assert main.evaluate("el => el.scrollWidth <= el.clientWidth"), route
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), route
    assert not errors


def test_continue_uploaded_video_in_same_project_without_generating(page, tmp_path):
    media = tmp_path / "entrada.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=144x256:rate=25",
        "-frames:v", "27", "-c:v", "libx264", "-preset", "ultrafast", str(media),
    ], check=True, timeout=20)
    writes = []
    page.on("request", lambda req: writes.append(req.url) if req.method != "GET" else None)
    open_home(page)
    page.get_by_role("link", name="Continuar vídeo", exact=True).click()
    expect(page.get_by_role("heading", name="Continuar vídeo", exact=True)).to_be_visible()
    page.get_by_role("link", name="Novo projeto", exact=True).click()
    form = page.get_by_role("form", name="Novo projeto", exact=True)
    form.get_by_label("Nome do projeto").fill("Continuação " + str(uuid4())[:8])
    form.get_by_role("button", name="Criar projeto").click()
    page.get_by_label("Arquivo de mídia").set_input_files(media)
    project = page.url.split("/")[-2]
    page.get_by_role("button", name="Registrar na biblioteca").click()
    preview = page.get_by_role("region", name="Arquivo selecionado")
    with page.expect_response("**/v1/assets/*/frames") as response:
        preview.get_by_role("button", name="Continuar do último quadro").click()
    assert response.value.request.post_data_json["frame"] == "last"
    anchor = response.value.json()
    assert anchor["projectId"] == project and anchor["filename"].endswith("-quadro-26.png")
    expect(page.get_by_role("heading", name="Continuar vídeo", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Vertical", exact=True)).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="Modo avançado").click()
    expect(page.get_by_label("Salvar em", exact=True)).to_have_value(project)
    expect(page.get_by_label("Modo de vídeo", exact=True)).to_have_value("first")
    expect(page.get_by_label("Âncora inicial", exact=True)).to_have_value(anchor["id"])
    expect(page.get_by_label("Tipo de produção", exact=True)).to_have_value("")
    expect(page.get_by_role("button", name="Gerar vídeo")).to_be_disabled()
    expect(page.get_by_placeholder("O que acontece depois do último quadro?")).to_be_visible()
    page.get_by_text(re.compile("^Opções de vídeo")).click()
    expect(page.get_by_label("Orientação do vídeo", exact=True)).to_have_value("portrait")
    page.get_by_text(re.compile("^Opções de vídeo")).click()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.get_by_role("main").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.get_by_role("link", name="Projeto", exact=True).click()
    studio = page.get_by_role("region", name="Criar neste projeto")
    expect(page.get_by_role("region", name="Arquivos recentes").get_by_text("entrada.mp4")).to_be_visible()
    for label, route in (("Criar imagem", "imago"), ("Criar áudio", "sonus"), ("Abrir montagem", "flow")):
        expect(studio.get_by_role("link", name=label)).to_have_attribute("href", f"#{route}/{project}")
    studio.get_by_role("link", name="Continuar vídeo").click()
    page.get_by_role("button", name=re.compile("^entrada.mp4")).click()
    expect(preview.get_by_role("button", name="Continuar do último quadro")).to_be_in_viewport()
    assert page.get_by_role("main").evaluate("el => el.scrollWidth <= el.clientWidth")
    assert len(writes) == 3, writes


@pytest.mark.parametrize("kind", ["image", "audio"])
def test_simple_image_and_voice_without_project(page, conversation, kind):
    sent, state = conversation
    job_id = str(uuid4())
    state.update(status="completed", jobId=job_id)
    collection = page.request.get(f"http://127.0.0.1:{WEB_PORT}/v1/quick").json()["collectionId"]
    caps = capabilities()
    caps["generation"] = {
        "status": "available", "reason": "LOCAL_IMAGE_READY",
        "profiles": [{"id": "h3_image_2560_v1", "engineId": "minimax_h3_image", "aspectRatio": "16:9", "tier": "2K"}],
        "imageEngines": [{"id": "minimax_h3_image", "available": True, "maxReferences": 1}],
    }
    page.route("**/v1/capabilities", lambda r: r.fulfill(json=caps))
    page.route("**/v1/sonus", lambda r: r.fulfill(json={"narration": {
        "status": "available", "profile": {"id": "sonus_drama3_ptbr_v1", "maxTextCharacters": 600},
        "presets": [{"id": "narrador", "label": "Narrador"}, {"id": "grave", "label": "Voz grave"}],
    }}))
    output = "/fixture-result.webp" if kind == "image" else "/fixture-result.wav"
    page.route("**" + output, lambda r: r.fulfill(body=b""))
    job = {"jobId": job_id, "projectId": collection, "mediaType": kind, "status": "COMPLETED",
           "receipt": {"previewUrl": output, "artifactId": str(uuid4())}}
    page.route(f"**/v1/generations/{job_id}", lambda r: r.fulfill(json=job))
    page.set_viewport_size({"width": 390, "height": 844})
    open_home(page)
    is_image = kind == "image"
    page.get_by_role("button", name=re.compile("^Criar imagem" if is_image else "^Criar áudio")).click()
    submit = page.get_by_role("button", name="Gerar imagem" if is_image else "Gerar narração")
    expect(submit).to_be_disabled()
    phrase = "O farol ilumina o mar."
    if is_image:
        page.get_by_label("Como você imagina sua imagem?").fill(phrase)
        file = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo/frequencia-da-cidade.webp"
        page.get_by_label("Escolher foto").set_input_files(file)
        expect(page.get_by_text(file.name, exact=True)).to_be_visible()
    else:
        page.get_by_label("O que a voz deve dizer?").fill(phrase)
        page.get_by_role("button", name="Voz grave").click()
    page.reload()
    if is_image:
        expect(page.get_by_label("Como você imagina sua imagem?")).to_have_value(phrase)
        expect(page.get_by_text(file.name, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name="Alterar uma parte")).to_be_enabled()
        expect(page.get_by_role("button", name="Ampliar bordas")).to_be_disabled()
    else:
        expect(page.get_by_label("O que a voz deve dizer?")).to_have_value(phrase)
        expect(page.get_by_role("button", name="Voz grave")).to_have_attribute("aria-pressed", "true")
    assert not sent
    submit.click()
    expect(page.get_by_role("link", name="Baixar imagem" if is_image else "Baixar narração")).to_have_attribute("href", output)
    assert len(sent) == 1
    request = sent[0]["generation" if is_image else "audioGeneration"]
    assert request["userApproval"] is True and request["projectId"] == collection
    if is_image:
        assert request["imageMode"] == "reference" and len(request["referenceAssetIds"]) == 1
        expect(page.get_by_role("link", name="Animar esta imagem")).to_have_attribute(
            "href", f"#cinema/{collection}/{job['receipt']['artifactId']}")
    else:
        assert request["presetId"] == "grave" and request["text"] == phrase
        assert "voiceProfileId" not in request and phrase not in sent[0]["prompt"]
    assert page.get_by_role("main").evaluate("el => el.scrollWidth <= el.clientWidth")


def test_simple_montage_upload_swap_and_download(page):
    root = Path(os.environ["ARTIFEX_DATA_ROOT"]).resolve()
    if not root.parent.name.startswith("web-test-") or root.parent.parent != Path(__file__).resolve().parents[1] / "storage":
        pytest.skip("A exportação de teste exige armazenamento isolado.")
    from app.persistence.assets import Assets
    from app.persistence.database import Database
    from app.timeline.exports import Exports

    page.goto(f"http://127.0.0.1:{WEB_PORT}/#projetos/novo")
    form = page.get_by_role("form", name="Novo projeto")
    form.get_by_label("Nome do projeto").fill("Montagem guiada " + str(uuid4())[:8])
    form.get_by_role("button", name="Criar projeto").click()
    page.get_by_role("region", name="Criar neste projeto").get_by_role("link", name="Abrir montagem").click()
    page.get_by_role("button", name="Criar montagem").click()
    page.set_viewport_size({"width": 390, "height": 844})
    folder = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo"
    for index, name in enumerate(["atlas-boreal.webp", "jardim-de-pedra.webp"], 1):
        page.get_by_label("Arquivo para a montagem").set_input_files(folder / name)
        expect(page.get_by_role("combobox", name="Arquivos do projeto").locator("option:checked")).to_have_text(name)
        page.get_by_role("button", name="Adicionar clipe").click()
        expect(page.locator(".montage-clip")).to_have_count(index)
    page.get_by_role("button", name="Antes", exact=True).last.click()
    expect(page.locator(".montage-clip").first).to_contain_text("jardim-de-pedra.webp")
    page.reload()
    expect(page.locator(".montage-clip").first).to_contain_text("jardim-de-pedra.webp")
    page.locator(".montage-clip").last.click()
    expect(page.get_by_role("region", name="Monitor de sequência").get_by_role("img")).to_have_attribute("alt", "atlas-boreal.webp")
    page.locator(".montage-clip").first.click()
    expect(page.get_by_label("Descreva a alteração")).to_be_visible()
    expect(page.get_by_role("button", name="Aplicar alteração")).to_be_disabled()
    export = page.get_by_role("button", name="Criar arquivo MP4")
    expect(export).to_be_disabled()
    page.get_by_label("Tipo de produção", exact=True).select_option("animation")
    export.click()
    expect(page.get_by_text("MP4 · Na fila")).to_be_visible()
    db = Database(root)
    assert Exports(db, Assets(db)).tick()
    link = page.get_by_role("link", name="Baixar MP4")
    expect(link).to_be_visible(timeout=15000)
    with page.expect_download() as download:
        link.click()
    assert download.value.path().read_bytes()[4:8] == b"ftyp"
    assert page.get_by_role("main").evaluate("el => el.scrollWidth <= el.clientWidth")


def test_open_project_and_start_empty_timeline(page):
    title = "Estudo de montagem " + str(uuid4())[:8]
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#projetos/novo")
    form = page.get_by_role("form", name="Novo projeto", exact=True)
    form.get_by_label("Nome do projeto", exact=True).fill(title)
    form.get_by_role("button", name="Criar projeto", exact=True).click()
    expect(page.get_by_role("heading", name=title)).to_be_visible()
    page.get_by_role("link", name="Abrir montagem", exact=True).click()
    expect(page.get_by_text("Dimensões personalizadas", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Apagar", exact=True)).to_be_hidden()
    page.get_by_text("Ferramentas do projeto", exact=True).click()
    expect(page.get_by_role("button", name="Apagar", exact=True)).to_be_visible()
    page.get_by_text("Ferramentas do projeto", exact=True).click()
    page.get_by_role("button", name="Criar montagem", exact=True).click()
    montage = page.get_by_role("region", name="Montagem", exact=True)
    expect(montage.get_by_role("button", name="Adicionar clipe")).to_be_disabled()
    expect(montage.get_by_role("button", name="Escolher arquivo")).to_be_visible()
    page.get_by_role("button", name="Modo avançado", exact=True).click()
    expect(page.get_by_role("region", name="Continuação e edição")).to_be_visible()
    page.get_by_role("button", name="Modo simples", exact=True).click()
    expect(montage.get_by_role("button", name="Escolher arquivo")).to_be_visible()
    page.get_by_text("Ferramentas do projeto", exact=True).click()
    page.get_by_role("link", name="Estrutura", exact=True).click()
    expect(page.get_by_role("region", name="Cenas", exact=True)).to_be_visible()


def test_idea_photos_reload_and_recovery(page, conversation):
    requests, _ = conversation
    available = {"available": True, "reasons": []}
    page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
        "workerReady": True,
        "engines": [{"profileId": "h3_base_native_v1", "name": "MiniMax H3 Base", "modes": {
            "text": available, "first": available, "reference": {**available, "referenceCounts": [1, 2]},
        }}], "tiers": {"production": {"width": 1088, "height": 608, "steps": 14}},
    }))
    page.set_viewport_size({"width": 390, "height": 844})
    open_home(page)
    prompt = "Uma caminhada na praia de 30 segundos."
    page.get_by_label("Descreva seu vídeo").fill(prompt)
    demo = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo"
    page.get_by_label("Anexar foto ao vídeo").set_input_files(demo / "atlas-boreal.webp")
    field = page.get_by_label("Como você imagina seu vídeo?")
    expect(field).to_have_value(prompt)
    page.get_by_role("button", name="Filmagem real").click()
    second = page.get_by_role("button", name="Adicionar outra referência")
    expect(second).to_be_visible()
    page.once("dialog", lambda d: d.dismiss())
    second.click()
    expect(page.get_by_role("button", name="Começar com esta foto")).to_have_attribute("aria-pressed", "true")
    page.once("dialog", lambda d: d.accept())
    with page.expect_file_chooser() as chooser:
        second.click()
    chooser.value.set_files(demo / "jardim-de-pedra.webp")
    remove = page.get_by_role("button", name="Retirar do pedido")
    expect(remove).to_have_count(2)
    page.reload()
    expect(field).to_have_value(prompt)
    expect(remove).to_have_count(2)
    submit = page.get_by_role("button", name="Gerar vídeo", exact=True)
    expect(submit).to_be_enabled()
    expect(submit).to_be_in_viewport(ratio=0.99)
    expect(page.get_by_text(re.compile("duração não confirmada"))).to_be_visible()
    remove.last.click()
    remove.first.click()
    page.reload()
    expect(remove).to_have_count(0)
    assert requests == []


def test_search_goes_beyond_six_recent_projects(page):
    open_home(page)
    origin = f"http://127.0.0.1:{WEB_PORT}"
    key = uuid4().hex[:8]
    for i in range(8):
        result = page.request.post(origin + "/v1/projects", headers={"Origin": origin},
            data={"name": f"Férias {key} {i}", "kind": "film", "requestId": str(uuid4())})
        assert result.ok
        if not i:
            target = result.json()["id"]
    page.reload()
    expect(page.get_by_role("link", name=re.compile(f"^Férias {key} 7"))).to_be_visible()
    expect(page.get_by_role("link", name=re.compile(f"^Férias {key} 0"))).to_have_count(0)
    field = page.get_by_role("searchbox")
    field.fill(f"Férias {key} 0")
    field.press("Enter")
    expect(page.get_by_role("heading", name="Projetos", exact=True)).to_be_visible()
    found = page.locator(f'a[href="#projetos/{target}"]')
    expect(found).to_be_visible()
    expect(found).to_contain_text(f"Férias {key} 0")


def test_multifile_transport_never_retargets_edits(page):
    writes = []
    page.on("request", lambda req: writes.append(req.url) if req.method != "GET" else None)
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#flow")
    demo = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo"
    page.get_by_label("Arquivos para começar").set_input_files([demo / "atlas-boreal.webp", demo / "jardim-de-pedra.webp"])
    expect(page.locator(".file-order li")).to_have_count(2)
    page.get_by_role("button", name="Incluir na montagem").click()
    clips = page.locator(".montage-clip")
    expect(clips).to_have_count(2)
    clips.first.click()
    edit = page.get_by_label("Descreva a alteração")
    prompt = "Deixe a primeira foto na tela por um segundo."
    edit.fill(prompt)
    authorize = page.get_by_label("Autorizar uma nova revisão deste clipe")
    authorize.check()
    page.get_by_role("button", name="Reproduzir sequência").click()
    slider = page.get_by_label("Posição no filme")
    expect(slider).not_to_have_value("0")
    expect(page.get_by_text(re.compile("Clipe 2 de 2"))).to_be_visible()
    expect(clips.first).to_have_attribute("aria-pressed", "true")
    expect(edit).to_have_value(prompt)
    expect(page.get_by_role("button", name="Reproduzir do início")).to_be_visible()
    page.get_by_role("button", name="Reproduzir do início").click()
    expect(page.get_by_text(re.compile("Clipe 1 de 2"))).to_be_visible()
    page.get_by_role("button", name="Pausar").click()
    clips.last.click()
    expect(edit).to_have_value("")
    expect(authorize).not_to_be_checked()
    clips.first.click()
    expect(authorize).not_to_be_checked()
    expect(edit).to_have_value(prompt)
    page.get_by_role("button", name="Modo avançado").click()
    page.get_by_role("button", name="Modo simples").click()
    expect(edit).to_have_value(prompt)
    page.reload()
    clips.first.click()
    expect(edit).to_have_value(prompt)
    expect(authorize).not_to_be_checked()
    page.get_by_role("button", name="Salvar vídeo", exact=True).click()
    expect(page.get_by_label("Tipo de produção", exact=True)).to_be_focused()
    assert not any("/codex/turns" in url or "/background-repairs" in url for url in writes)


def test_video_first_without_project_form(page, tmp_path):
    media = tmp_path / "ensaio.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=144x256:rate=25",
        "-frames:v", "27", "-c:v", "libx264", "-preset", "ultrafast", str(media),
    ], check=True, timeout=20)
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#biblioteca/continuar")
    page.get_by_label("Arquivos para começar").set_input_files(media)
    expect(page.get_by_label("Salvar em um novo projeto")).to_have_value("ensaio")
    page.get_by_role("button", name="Preparar continuação").click()
    expect(page.get_by_label("O que acontece a seguir?")).to_be_visible()
    expect(page.get_by_role("button", name="Vertical", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("button", name="Gerar vídeo", exact=True)).to_be_disabled()


def test_preview_tracks_follow_clock_and_stop_without_export(page, tmp_path):
    import wave

    audio = tmp_path / "verificacao.wav"
    with wave.open(str(audio), "wb") as stream:
        stream.setparams((1, 2, 44100, 0, "NONE", ""))
        stream.writeframes(bytes(44100 * 2 * 4))
    demo = Path(__file__).resolve().parents[1] / "apps/web/src/assets/demo"
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#flow")
    page.get_by_label("Arquivos para começar").set_input_files([demo / "atlas-boreal.webp", audio])
    page.get_by_role("button", name="Incluir na montagem").click()
    monitor = page.get_by_role("region", name="Monitor de sequência")
    audio_tag = monitor.locator("audio")
    expect(audio_tag).to_have_count(1)
    monitor.get_by_role("button", name="Reproduzir sequência").click()
    page.wait_for_function("() => document.querySelector('#film-preview audio')?.currentTime > 0.15")
    monitor.get_by_role("button", name="Pausar").click()
    page.wait_for_function("() => document.querySelector('#film-preview audio')?.paused")
    monitor.get_by_label("Posição no filme").fill("30")
    page.wait_for_function("() => Math.abs(document.querySelector('#film-preview audio').currentTime - 1.25) < 0.07")
    for frame in ("43", "14", "36", "12"):
        monitor.get_by_label("Posição no filme").fill(frame)
    page.wait_for_function("() => Math.abs(document.querySelector('#film-preview audio').currentTime - 0.5) < 0.03")
    expect(monitor.get_by_role("alert")).to_have_count(0)
    expect(page.get_by_role("link", name="Baixar MP4")).to_have_count(0)


def test_narration_samples_use_only_completed_preset_in_this_destination(page):
    collection = str(uuid4())
    page.route("**/v1/quick", lambda route: route.fulfill(json={"collectionId": collection}))
    page.route("**/v1/sonus", lambda r: r.fulfill(json={"narration": {
        "status": "available", "profile": {"id": "sonus_drama3_ptbr_v1", "maxTextCharacters": 600},
        "presets": [{"id": "narrador", "label": "Narrador"}, {"id": "grave", "label": "Voz grave"}],
    }}))
    job = {"projectId": collection, "status": "COMPLETED", "mediaType": "audio", "intent": "narration",
           "receipt": {"previewUrl": "/v1/assets/teste/preview", "audio": {"presetId": "grave"}}}
    page.route("**/v1/generations?*", lambda r: r.fulfill(json={"items": [
        {**job, "intent": "voice_clone", "receipt": {"audio": {"presetId": "narrador"}, "previewUrl": "/v1/assets/clone/preview"}},
        {**job, "projectId": str(uuid4()), "receipt": {"audio": {"presetId": "narrador"}, "previewUrl": "/v1/assets/outro/preview"}},
        job,
    ]}))
    page.goto(f"http://127.0.0.1:{WEB_PORT}/#sonus")
    sample = page.get_by_label("Ouvir amostra")
    expect(page.get_by_text("Sem amostra autorizada", exact=False)).to_be_visible()
    expect(sample).to_have_count(0)
    page.get_by_role("button", name="Voz grave").click()
    expect(sample).to_have_attribute("src", "/v1/assets/teste/preview")
    assert sample.evaluate("el => el.paused && el.preload === 'none'")
