"""Exercita a Home no Vite com a API de desenvolvimento ativa."""

import os
import re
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


def open_home(page):
    response = page.goto(f"http://127.0.0.1:{WEB_PORT}/")
    assert response.ok
    expect(page.get_by_role("heading", name="O que vamos criar?")).to_be_visible()


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 720), (390, 844)])
def test_layout_and_real_capability_response(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    with page.expect_response("**/v1/capabilities") as capability:
        open_home(page)
    assert (
        capability.value.json()["assistant"]["reason"] == "CODEX_BRIDGE_NOT_CONFIGURED"
    )
    expect(page.get_by_role("status")).to_have_text(
        re.compile("conversa com o Codex ainda está indisponível")
    )
    expect(page.get_by_role("button", name="Enviar ao Codex")).to_be_disabled()
    assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
        '.content, .panel, .modules, .projects'
    )].every(element => element.scrollWidth <= element.clientWidth)""")

    if os.environ.get("ARTIFEX_CAPTURE_HOME") == "1" and width in (1440, 390):
        evidence = Path(__file__).resolve().parents[1] / "evidence"
        page.screenshot(
            path=evidence / f"fase_00_home_{width}x{height}.png", animations="disabled"
        )


def test_context_changes_by_keyboard_and_preserves_each_draft(page):
    writes = []
    page.on(
        "request",
        lambda request: (
            writes.append(request.method) if request.method != "GET" else None
        ),
    )
    open_home(page)
    draft = page.get_by_label("O que você quer pedir ao Codex?")
    draft.fill("Crie uma cena de um farol.")
    draft.press("Enter")

    page.get_by_role("button", name=re.compile(r"^Imago")).press("Enter")
    expect(page.get_by_role("heading", name="Nova criação")).to_be_focused()
    expect(page.get_by_role("button", name="Imagem", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(draft).to_have_value("")
    expect(draft).to_have_attribute("placeholder", re.compile(r"^Quero uma imagem"))
    draft.fill("Fotografe o farol ao amanhecer.")

    page.get_by_role("button", name="Áudio", exact=True).press("Enter")
    expect(draft).to_have_attribute("placeholder", re.compile(r"^Crie uma trilha"))
    expect(draft).to_have_value("")
    page.get_by_role("button", name="Vídeo", exact=True).press("Space")
    expect(draft).to_have_value("Crie uma cena de um farol.\n")
    page.get_by_role("button", name="Imagem", exact=True).press("Enter")
    expect(draft).to_have_value("Fotografe o farol ao amanhecer.")

    advanced = page.locator(".advanced")
    expect(advanced).not_to_have_attribute("open", "")
    advanced.locator("summary").press("Enter")
    expect(advanced).to_have_attribute("open", "")
    assert writes == []


def test_search_focus_filter_and_demo_details(page):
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
    expect(nav.get_by_role("button", name="Biblioteca (indisponível)")).to_be_disabled()
    nav.get_by_role("link", name="Projetos").press("Enter")
    expect(page.get_by_role("region", name="Projetos recentes")).to_be_focused()
    expect(nav).to_be_hidden()


def test_api_error_can_retry_without_enabling_send(page):
    route_pattern = "**/v1/capabilities"
    page.route(route_pattern, lambda route: route.fulfill(status=503))
    open_home(page)
    expect(page.get_by_role("status")).to_have_text(
        "Não foi possível consultar a API local do ARTIFEX."
    )
    expect(page.get_by_role("button", name="Enviar ao Codex")).to_be_disabled()
    page.unroute(route_pattern)
    page.get_by_role("button", name="Tentar novamente").press("Enter")
    expect(page.get_by_role("status")).to_have_text(
        re.compile("conversa com o Codex ainda está indisponível")
    )
