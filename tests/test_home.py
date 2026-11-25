"""Exercita a Home no Vite com a API de desenvolvimento ativa."""

import os
import re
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
    page.get_by_role("combobox", name="Modo de vídeo").select_option("reference")
    expect(page.get_by_text("Este modo aceita 1 a 2 referências.")).to_be_visible()
    add = page.get_by_role("button", name="Adicionar referência", exact=True)
    add.click()
    expect(add).to_have_count(0)
    page.get_by_role("button", name="Remover última referência").click()
    expect(add).to_be_visible()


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
    page.get_by_role("button", name=re.compile(r"^Imago")).press("Enter")
    expect(page.get_by_role("heading", name="Imago", exact=True)).to_be_focused()
    expect(page.get_by_role("button", name="Gerar imagem", exact=True)).to_be_visible()
    expect(page.get_by_label("Projeto da imagem")).to_have_count(0)
    page.get_by_role("button", name="Conversar ou usar um projeto").press("Enter")
    expect(draft).to_have_value("")
    draft.fill("Fotografe o farol ao amanhecer.")
    page.get_by_role("link", name="Voltar ao início").click()
    page.get_by_role("button", name=re.compile(r"^Cinema")).click()
    expect(draft).to_have_value("Crie uma cena de um farol.\n")
    page.get_by_role("link", name="Voltar ao início").click()
    page.get_by_role("button", name=re.compile(r"^Imago")).click()
    expect(draft).to_have_value("Fotografe o farol ao amanhecer.")
    page.get_by_role("button", name="Conversar ou usar um projeto").click()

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
    expect(nav).to_be_visible()
    expect(nav.get_by_role("link", name="Biblioteca")).to_be_visible()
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
        page.locator(".module-card").filter(has_text="Musica").click()
    expect(page.get_by_label("Salvar em")).to_have_value("")
    page.get_by_role("button", name="Death Metal").click()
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
    page.get_by_role("button", name=re.compile(r"^Imago")).press("Enter")
    page.get_by_role("button", name="Conversar ou usar um projeto").click()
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
    page.get_by_role("button", name=re.compile(r"^Imago")).click()
    expect(draft).to_have_value("")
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
