"""Exercise the normal browser form through the ARTIFEX gateway."""

import os
from urllib.parse import parse_qs

import pytest
from playwright.sync_api import expect, sync_playwright

pytestmark = pytest.mark.skipif(
    not os.environ.get("ARTIFEX_WORKSPACE_TEST_PORT"),
    reason="Execute a jornada Windows para validar o formulário do gateway no Edge.",
)


def test_browser_submits_artifex_login_with_its_own_origin(tmp_path, monkeypatch):
    import httpx
    from fastapi.testclient import TestClient

    import artifex_web

    (tmp_path / "index.html").write_text("<h1>Estúdio ARTIFEX</h1>", encoding="utf-8")
    submitted = []
    origin = "https://artifex.test"
    monkeypatch.setattr(artifex_web, "ORIGIN", origin)
    monkeypatch.setattr(artifex_web, "HOST", "artifex.test")

    async def maestro(request):
        assert request.url.path == "/login"
        if request.method == "POST":
            assert request.headers["origin"] == artifex_web.MAESTRO_ORIGIN
            assert request.headers["cookie"] == "maestro_csrf=browser-fixture"
            submitted.append(parse_qs((await request.aread()).decode()))
        return httpx.Response(
            401 if request.method == "POST" else 200,
            headers={
                "Set-Cookie": "maestro_csrf=browser-fixture; Path=/; SameSite=Strict; Secure; HttpOnly"
            },
        )

    gateway = artifex_web.create_web(tmp_path, transport=httpx.MockTransport(maestro))
    with (
        TestClient(gateway, base_url=origin, client=("127.0.0.1", 41000)) as local,
        sync_playwright() as playwright,
    ):
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 390, "height": 844})
        origins = []

        def relay(route):
            request = route.request
            headers = request.all_headers()
            if request.method == "POST":
                origins.append(headers.get("origin"))
            # Let the browser's cookie jar alone supply cookies to the gateway.
            local.cookies.clear()
            response = local.request(
                request.method,
                request.url,
                content=request.post_data_buffer,
                headers={**headers, "X-Forwarded-Proto": "https"},
                follow_redirects=False,
            )
            route.fulfill(
                status=response.status_code,
                headers=dict(response.headers),
                body=response.content,
            )

        page.route(f"{origin}/**", relay)
        page.goto(f"{origin}/login")
        expect(page.get_by_role("heading", name="Entre no estúdio")).to_be_visible()
        assert page.locator(".card").evaluate(
            "card => card.scrollWidth <= card.clientWidth"
        )
        page.get_by_label("Usuário").fill("browser-test")
        page.get_by_label("Senha").fill("browser-fixture-password")
        page.get_by_role("button", name="Entrar no ARTIFEX").click()
        expect(page.get_by_role("alert")).to_have_text("Usuário ou senha inválidos.")
        assert origins == [origin]
        assert submitted == [
            {
                "usuario": ["browser-test"],
                "senha": ["browser-fixture-password"],
                "csrf_token": ["browser-fixture"],
            }
        ]
        browser.close()
