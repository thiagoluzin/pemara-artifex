"""Jornada da Fase 06 no Edge, com App Server de teste e dados isolados."""

import os
from uuid import uuid4

import pytest
from playwright.sync_api import expect, sync_playwright

PORT = os.environ.get("ARTIFEX_PHASE06_UI_PORT")
pytestmark = pytest.mark.skipif(not PORT, reason="Use a sessão de testes da Fase 06.")


def test_draft_approval_and_pending_request_recovery_after_tab_reload():
    origin = f"http://127.0.0.1:{PORT}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 390, "height": 844})
        headers = {"Origin": origin}
        project = page.request.post(
            f"{origin}/v1/projects",
            headers=headers,
            data={
                "requestId": str(uuid4()),
                "name": "Farol da Fase 06",
                "kind": "film",
            },
        )
        assert project.status == 201, project.text()
        project_id = project.json()["id"]
        created = page.request.post(
            f"{origin}/v1/projects/{project_id}/scenes",
            headers=headers,
            data={
                "requestId": str(uuid4()),
                "expectedRevision": 1,
                "title": "Luz da maré",
            },
        )
        assert created.status == 201, created.text()
        path = f"{origin}/#projetos/{project_id}/timeline"
        page.goto(path)
        draft = page.get_by_text("Propor plano ou revisão", exact=True)
        draft.click()
        form = page.locator("details.workspace-panel")
        send = form.get_by_role("button", name="Enviar ao Codex", exact=True)
        field = form.get_by_label("Pedido de rascunho")
        field.fill("Proponha um plano para Luz da maré.")
        form.get_by_label("Cena do plano").select_option(label="Luz da maré")
        expect(send).to_be_disabled()
        approve = form.get_by_label("Autorizar um rascunho para a seleção")
        approve.check()
        expect(send).to_be_enabled()
        field.fill("Proponha um plano de abertura para Luz da maré.")
        expect(approve).not_to_be_checked()
        approve.check()

        # The accepted POST reaches the real API. Hide only its answer from the page.
        def lose_response(route):
            if route.request.method == "POST":
                result = route.fetch()
                assert result.status == 202
                route.abort()
            else:
                route.continue_()

        page.route("**/v1/codex/turns", lose_response)
        send.click()
        expect(form.get_by_role("button", name="Consultar pedido")).to_be_visible()
        page.reload()
        draft.click()
        form.get_by_role("button", name="Consultar pedido").click()
        expect(form.get_by_text("Rascunho salvo.", exact=True)).to_be_visible(
            timeout=12000
        )
        title = form.get_by_text("Plano do farol · Plano", exact=True)
        expect(title).to_have_count(1)
        title.click()
        expect(
            form.get_by_text("O farol acende sobre a maré.", exact=True)
        ).to_be_visible()
        assert page.evaluate(
            "document.documentElement.scrollWidth === document.documentElement.clientWidth"
        )
        page.reload()
        draft.click()
        expect(title).to_be_visible()
        browser.close()
