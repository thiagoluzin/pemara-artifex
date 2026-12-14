"""Jornada no Edge com uma sessão ARTIFEX inicializada em uma raiz de testes."""

import hashlib
import json
import os
import re
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import pytest
from playwright.sync_api import expect, sync_playwright

WEB_PORT = os.environ.get("ARTIFEX_WORKSPACE_TEST_PORT")
ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not WEB_PORT,
    reason="Defina ARTIFEX_WORKSPACE_TEST_PORT para uma sessão de testes isolada",
)


def _add(region, kind, title):
    region.get_by_role("button", name=f"Adicionar {kind}", exact=True).press("Enter")
    region.get_by_label(f"Título de {kind}", exact=True).fill(title)
    region.get_by_role("button", name=f"Criar {kind}", exact=True).press("Enter")
    expect(region.get_by_role("button", name=title, exact=True)).to_be_visible()


def _capture(page, screen):
    if os.environ.get("ARTIFEX_CAPTURE_WORKSPACE") == "1":
        width, height = page.viewport_size["width"], page.viewport_size["height"]
        page.screenshot(
            path=ROOT / "evidence" / f"fase_02_{screen}_{width}x{height}.png",
            animations="disabled",
        )


def _no_overflow(page):
    assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
        '.workspace, .outline-grid, .outline-column, .library-grid, .workspace-panel'
    )].every(element => element.scrollWidth <= element.clientWidth + 1)""")


def test_camera_plan_preview_save_and_reopen():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"http://127.0.0.1:{WEB_PORT}/#projetos")
        page.get_by_role("button", name="Novo projeto", exact=True).press("Enter")
        page.get_by_label("Nome do projeto", exact=True).fill("Estudo de enquadramento")
        page.locator('select[name="aspectRatio"]').select_option("9:16")
        page.get_by_role("button", name="Criar projeto", exact=True).press("Enter")
        page.get_by_text("Organizar projeto", exact=True).click()
        page.get_by_role("button", name="Estrutura", exact=True).click()
        _add(page.get_by_role("region", name="Cenas", exact=True), "cena", "Convés")

        stage = page.locator(".camera-stage")
        stage.locator("summary").press("Enter")
        canvas = stage.get_by_role("img", name="Prévia de enquadramento 3D")
        expect(canvas).to_be_visible()
        open_plan = stage.get_by_role("link", name="Abrir plano no Cinema")
        expect(open_plan).to_have_count(0)
        opening = canvas.evaluate("(canvas) => canvas.toDataURL()")
        stage.get_by_role("slider", name="Posição no plano").press("End")
        expect(stage.get_by_role("slider", name="Posição no plano")).to_have_value("100")
        assert canvas.evaluate("(canvas) => canvas.toDataURL()") != opening

        stage.get_by_role("button", name="Encerramento", exact=True).press("Enter")
        lens = stage.get_by_role("slider", name="Distância focal", exact=True)
        lens.press("ArrowRight")
        expect(lens).to_have_value("51")
        stage.get_by_role("button", name="Salvar plano de câmera").press("Enter")
        expect(stage.get_by_role("status")).to_have_text("Plano salvo na cena")
        page.get_by_role("link", name="Link desta cena", exact=True).press("Enter")
        page.reload()
        stage.locator("summary").press("Enter")
        stage.get_by_role("button", name="Encerramento", exact=True).press("Enter")
        expect(lens).to_have_value("51")
        expect(stage.get_by_role("button", name="Salvar plano de câmera")).to_be_disabled()
        page.set_viewport_size({"width": 390, "height": 844})
        _no_overflow(page)

        project_id = page.url.split("/")[-3]
        page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
            "workerReady": True,
            "engines": [{
                "profileId": "h3_base_native_v1", "engineId": "h3_base_native", "name": "MiniMax H3 Base",
                "fixedSteps": None, "modes": {"text": {"available": True, "reasons": []}},
            }],
            "tiers": {"production": {"width": 1088, "height": 608, "steps": 10}},
        }))
        page.route("**/v1/codex/turns", lambda route: route.fulfill(status=409, json={
            "error": {"code": "GENERATION_UNAVAILABLE", "message": "Execução isolada de teste."},
        }))
        open_plan.press("Enter")
        page.get_by_text(re.compile(r"^Opções de vídeo")).press("Enter")
        camera = page.get_by_role("combobox", name="Direção textual de câmera")
        saved = camera.get_by_role("option", name="Plano salvo na cena")
        expect(camera).to_have_value(re.compile(r"Abertura.*lente 35 mm.*Encerramento.*lente 51 mm"))
        expect(page.get_by_text("O plano acompanha o pedido como texto.", exact=False)).to_be_visible()
        expect(page.get_by_role("textbox", name="O que você quer pedir ao Codex?")).to_have_value("Convés")
        destination = page.get_by_role("combobox", name="Salvar em")
        expect(destination).to_have_value(project_id)
        expect(page.get_by_role("combobox", name="Orientação do vídeo")).to_have_value("portrait")
        direction = saved.get_attribute("value")
        camera.select_option("")
        camera.select_option(label="Plano salvo na cena")
        destination.select_option("")
        expect(saved).to_have_count(0)
        expect(camera).to_have_value("")
        destination.select_option(project_id)
        expect(camera).to_have_value(direction)
        page.get_by_role("combobox", name="Tipo de produção", exact=True).select_option("animation")
        with page.expect_request("**/v1/codex/turns") as sent:
            page.get_by_role("button", name="Gerar vídeo", exact=True).press("Enter")
        request = sent.value.post_data_json
        assert request["prompt"] == f"Convés\n{direction}"
        assert request["videoGeneration"]["projectId"] == project_id
        assert request["videoGeneration"]["orientation"] == "portrait"
        assert request["videoGeneration"]["contentKind"] == "animation"
        _no_overflow(page)
        page.get_by_role("link", name="Voltar à cena").press("Enter")
        expect(stage).to_be_visible()
        browser.close()


def test_cinema_uses_saved_zoom_only_for_its_project_and_qualified_format():
    origin = f"http://127.0.0.1:{WEB_PORT}"
    pose = {"azimuthDeg": 0, "elevationDeg": 0, "distanceM": 6, "lensMm": 40, "targetHeightM": 1.15}
    plan = {"schemaVersion": "1.0", "opening": pose, "closing": pose | {"lensMm": 50}}
    anchor = str(uuid4())
    zoom = {"available": True, "reasons": [], "savedPlan": {
        "videoTier": "draft", "orientation": "landscape", "contentKind": "animation", "targetScale": 1.25,
    }}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 390, "height": 844})
        headers = {"Origin": origin}
        project = page.request.post(origin + "/v1/projects", headers=headers, data={
            "requestId": str(uuid4()), "name": "Zoom guiado de teste", "kind": "film",
        })
        assert project.ok, project.text()
        project_id = project.json()["id"]
        project_url = f"{origin}/v1/projects/{project_id}"
        scene = page.request.post(project_url + "/scenes", headers=headers, data={
            "requestId": str(uuid4()), "expectedRevision": 1, "title": "Paisagem",
        })
        assert scene.ok, scene.text()
        scene_id = scene.json()["entityId"]
        saved = page.request.patch(f"{project_url}/scenes/{scene_id}", headers=headers, data={
            "requestId": str(uuid4()), "expectedRevision": 2, "cameraPlan": plan,
        })
        assert saved.ok, saved.text()

        page.route("**/v1/cinema/options", lambda route: route.fulfill(json={
            "workerReady": True, "engines": [{
                "profileId": "h3_base_native_v1", "engineId": "h3_base_native", "name": "MiniMax H3 Base",
                "fixedSteps": None, "modes": {mode: {"available": True, "reasons": []} for mode in ("text", "first")},
                "cameraProfiles": {"center_zoom_125": zoom},
            }], "tiers": {
                "draft": {"width": 1024, "height": 576, "steps": 6},
                "production": {"width": 1088, "height": 608, "steps": 10},
            },
        }))
        page.route(re.compile(r"/v1/assets\?[^\n]*kind=image"), lambda route: route.fulfill(
            json={"items": [{"id": anchor, "projectId": project_id, "kind": "image", "filename": "Vista.png"}]},
        ))
        page.route("**/v1/codex/turns", lambda route: route.fulfill(status=422, json={
            "error": {"code": "CODEX_INVALID_REQUEST", "message": "Resposta de teste."},
        }))
        page.goto(f"{origin}/#cinema/{project_id}/cena/{scene_id}")
        page.get_by_label("Modo de vídeo", exact=True).select_option("first")
        page.get_by_text(re.compile(r"^Opções de vídeo")).press("Enter")
        framing = page.get_by_label("Enquadramento final", exact=True)
        option = framing.locator('option[value="saved"]')
        expect(option).to_have_attribute("disabled", "")
        page.get_by_label("Tipo de produção", exact=True).select_option("animation")
        page.get_by_label("Perfil do vídeo", exact=True).select_option("draft")
        page.get_by_label("Âncora inicial", exact=True).select_option(anchor)
        framing.select_option("saved")
        expect(page.get_by_text("Guia final · 1,25×", exact=True)).to_be_visible()
        page.get_by_label("Orientação do vídeo", exact=True).select_option("portrait")
        expect(framing).to_have_value("")
        expect(option).to_have_attribute("disabled", "")
        page.get_by_label("Orientação do vídeo", exact=True).select_option("landscape")
        framing.select_option("saved")
        page.get_by_label("Salvar em", exact=True).select_option("")
        expect(option).to_have_count(0)
        expect(framing).to_have_value("")
        page.get_by_label("Salvar em", exact=True).select_option(project_id)
        page.get_by_label("Âncora inicial", exact=True).select_option(anchor)
        framing.select_option("saved")
        with page.expect_request("**/v1/codex/turns") as sent:
            page.get_by_role("button", name="Gerar vídeo", exact=True).press("Enter")
        request = sent.value.post_data_json
        assert request["prompt"] == "Paisagem"
        assert request["videoGeneration"]["cameraProfile"] == "center_zoom_125"
        assert request["videoGeneration"]["cameraPlanSource"] == {"sceneId": scene_id, "plan": plan}
        _no_overflow(page)
        browser.close()


def test_project_outline_import_history_backup_and_reload():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"http://127.0.0.1:{WEB_PORT}/")
        nav = page.get_by_role("navigation", name="Navegação principal")
        page.get_by_role("button", name="Conversar com o Codex", exact=True).click()
        original_draft = page.get_by_label("O que você quer pedir ao Codex?")
        original_draft.fill("Rascunho enquanto organizo o projeto.")
        nav.get_by_role("link", name="Projetos", exact=True).press("Enter")
        page.get_by_role("button", name="Novo projeto", exact=True).press("Enter")
        page.get_by_label("Nome do projeto", exact=True).fill("Atlas da Maré")
        page.get_by_label("Tipo de projeto").select_option("series")
        page.get_by_label("Resumo").fill(
            "Uma cartógrafa documenta os sinais de um farol antes da mudança da maré."
        )
        page.get_by_role("button", name="Criar projeto", exact=True).press("Enter")
        expect(
            page.get_by_role("heading", name="Atlas da Maré", exact=True)
        ).to_be_visible()
        project_url = page.url
        nav.get_by_role("link", name="Início", exact=True).press("Enter")
        expect(original_draft).to_have_value("Rascunho enquanto organizo o projeto.")
        page.get_by_role("link", name="Atlas da Maré", exact=False).first.press("Enter")
        expect(page).to_have_url(project_url)

        page.get_by_text("Organizar projeto", exact=True).click()
        page.get_by_role("button", name="Estrutura", exact=True).press("Enter")
        episodes = page.get_by_role("region", name="Episódios", exact=True)
        scenes = page.get_by_role("region", name="Cenas", exact=True)
        takes = page.get_by_role("region", name="Takes", exact=True)
        _add(episodes, "episódio", "A primeira noite")
        _add(scenes, "cena", "Travessia")
        _add(takes, "take", "Plano aberto")
        _add(takes, "take", "Vista do cais")
        takes.get_by_role("button", name="Mover Vista do cais para cima").press("Enter")
        expect(takes.locator(".outline-entry").first).to_have_text("Vista do cais")
        takes.get_by_role("button", name="Editar take").press("Enter")
        takes.get_by_label("Título de take").fill("Plano do cais")
        takes.get_by_role("button", name="Salvar take").press("Enter")
        expect(takes.locator(".outline-entry").first).to_have_text("Plano do cais")
        _add(scenes, "cena", "Sinais do farol")
        _add(takes, "take", "Feixe de luz")
        takes.get_by_role("button", name="Arquivar take").press("Enter")
        expect(
            takes.get_by_role("button", name="Feixe de luz", exact=True)
        ).to_have_count(0)
        page.get_by_label("Mostrar itens arquivados").check()
        expect(
            takes.get_by_role("button", name="Feixe de luz Arquivado")
        ).to_be_visible()
        takes.get_by_role("button", name="Restaurar take").press("Enter")
        expect(
            takes.get_by_role("button", name="Feixe de luz", exact=True)
        ).to_be_visible()

        scenes.get_by_role("button", name="Travessia", exact=True).press("Enter")
        takes.get_by_role("button", name="Plano do cais", exact=True).press("Enter")
        page.get_by_label("Mostrar itens arquivados").uncheck()
        _no_overflow(page)
        _capture(page, "projeto")

        catalog = re.compile(r"/v1/projects\?status=all&limit=100$")
        attempts = []

        def temporary_catalog_failure(route):
            attempts.append(route.request.url)
            if len(attempts) == 1:
                route.fulfill(
                    status=503,
                    json={"error": {"message": "Falha transitória de teste"}},
                )
            else:
                route.continue_()

        page.route(catalog, temporary_catalog_failure)
        page.get_by_role("link", name="Mídia do projeto").press("Enter")
        expect(
            page.get_by_role("heading", name="Minhas criações", exact=True)
        ).to_be_visible()
        import_button = page.get_by_role("button", name="Importar mídia", exact=True)
        expect(import_button).to_be_visible(timeout=24000)
        assert len(attempts) >= 2
        page.unroute(catalog, temporary_catalog_failure)
        import_button.press("Enter")
        source = ROOT / "apps/web/src/assets/demo/jardim-de-pedra.webp"
        page.get_by_label("Arquivo de mídia").set_input_files(
            {
                "name": "Farol de referência.webp",
                "mimeType": "image/webp",
                "buffer": source.read_bytes(),
            }
        )
        page.get_by_role("button", name="Registrar na biblioteca").press("Enter")
        preview = page.get_by_role("region", name="Arquivo selecionado")
        expect(
            preview.get_by_role("heading", name="Farol de referência.webp")
        ).to_be_visible()
        expect(preview.locator("code")).to_have_text(
            hashlib.sha256(source.read_bytes()).hexdigest()
        )
        expect(
            preview.get_by_role("img", name="Farol de referência.webp")
        ).to_be_visible()
        page.get_by_role("button", name="Fechar importação").press("Enter")
        _no_overflow(page)
        _capture(page, "biblioteca")
        page.set_viewport_size({"width": 390, "height": 844})
        _no_overflow(page)
        _capture(page, "biblioteca")

        reload_events = []

        def log_response(response):
            if "/v1/assets" in response.url or "/v1/projects" in response.url:
                reload_events.append((response.url, response.status))

        def log_failure(request):
            if "/v1/" in request.url:
                reload_events.append((request.url, request.failure))

        page.on("response", log_response)
        page.on("requestfailed", log_failure)
        library_url = page.url
        page.reload()
        expect(page).to_have_url(library_url)
        card = page.get_by_role("button", name="Farol de referência.webp", exact=False)
        try:
            expect(card).to_be_visible(timeout=24000)
        except AssertionError as exc:
            exc.add_note(f"Leituras após reabrir: {reload_events}")
            raise
        card.press("Enter")
        expect(
            preview.get_by_role("heading", name="Farol de referência.webp")
        ).to_be_visible()
        page.get_by_role("link", name="Voltar ao projeto").press("Enter")
        expect(page.get_by_role("region", name="Arquivos recentes").get_by_text("Farol de referência.webp")).to_be_visible()
        page.get_by_text("Organizar projeto", exact=True).click()
        page.get_by_role("button", name="Estrutura", exact=True).press("Enter")
        episodes.get_by_role("button", name="A primeira noite", exact=True).press(
            "Enter"
        )
        scenes.get_by_role("button", name="Travessia", exact=True).press("Enter")
        expect(takes.locator(".outline-entry").first).to_have_text("Plano do cais")
        page.evaluate("window.scrollTo(0, 0)")
        _no_overflow(page)
        _capture(page, "projeto")

        page.get_by_role("button", name="Histórico e backup", exact=True).press("Enter")
        expect(page.get_by_text("Vista do cais → Plano do cais")).to_be_visible()
        page.get_by_role("button", name="Criar backup local").press("Enter")
        with page.expect_download() as manifest:
            page.get_by_role("link", name="Baixar manifesto").press("Enter")
        saved = json.loads(manifest.value.path().read_text(encoding="utf-8"))
        assert (
            len(saved["workspace"]["scenes"]) == 2
            and len(saved["workspace"]["takes"]) == 3
        )
        assert (
            saved["files"][0]["sha256"]
            == hashlib.sha256(source.read_bytes()).hexdigest()
        )

        page.get_by_text("Gerenciar projeto", exact=True).click()
        page.get_by_role("button", name="Arquivar projeto", exact=True).press("Enter")
        expect(
            page.get_by_role("button", name="Restaurar projeto", exact=True)
        ).to_be_visible()
        page.get_by_role("link", name="Voltar aos projetos").press("Enter")
        page.get_by_role("button", name="Arquivados", exact=True).press("Enter")
        page.get_by_role("link", name="Atlas da Maré", exact=False).first.press("Enter")
        page.get_by_role("button", name="Restaurar projeto", exact=True).press("Enter")
        page.get_by_text("Organizar projeto", exact=True).click()
        expect(page.get_by_role("button", name="Estrutura", exact=True)).to_be_visible()
        page.get_by_text("Gerenciar projeto", exact=True).click()
        expect(
            page.get_by_role("button", name="Arquivar projeto", exact=True)
        ).to_be_visible()
        browser.close()


def test_archive_restore_and_delete_from_project_list():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        origin = f"http://127.0.0.1:{WEB_PORT}"
        headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
        name = "Teste de arquivamento " + uuid4().hex[:8]
        created = page.request.post(
            f"{origin}/v1/projects",
            headers=headers,
            data={
                "requestId": str(uuid4()),
                "name": name,
                "kind": "film",
            },
        )
        assert created.status == 201, created.text()
        project_id = created.json()["id"]
        filename = "atlas-boreal.webp"
        media = (
            ROOT / "apps" / "web" / "src" / "assets" / "demo" / filename
        ).read_bytes()
        origin_asset = page.request.post(
            f"{origin}/v1/assets",
            params={
                "projectId": project_id,
                "requestId": str(uuid4()),
                "filename": filename,
            },
            headers=headers | {"Content-Type": "image/webp"},
            data=media,
        )
        assert origin_asset.status == 201, origin_asset.text()
        preview_url = origin + origin_asset.json()["previewUrl"]
        archive_root = os.environ.get("ARTIFEX_WORKSPACE_ARCHIVE_TEST_ROOT")
        package = Path(archive_root) / f"{project_id}.zip" if archive_root else None

        page.goto(f"{origin}/#projetos")
        row = page.get_by_role("listitem").filter(has_text=name)
        row.get_by_text("Gerenciar projeto", exact=True).click()
        expect(row.get_by_role("button", name="Arquivar no G:")).to_be_visible()
        row.get_by_role("button", name="Arquivar no G:").click()
        expect(row).to_have_count(0)
        assert page.request.get(preview_url).status == 409
        if package:
            with ZipFile(package) as stored:
                manifest = json.loads(stored.read("manifesto.json"))
                original = next(
                    key for key in manifest["files"] if key.endswith("/source.webp")
                )
                assert stored.read(original) == media
        page.get_by_role("button", name="Arquivados", exact=True).click()
        expect(row.get_by_text("No G:", exact=True)).to_be_visible()
        row.get_by_role("button", name="Restaurar", exact=True).click()
        expect(row).to_have_count(0)
        assert page.request.get(preview_url).body() == media
        if package:
            assert not package.exists()

        page.get_by_role("button", name="Ativos", exact=True).click()
        row.get_by_text("Gerenciar projeto", exact=True).click()
        row.get_by_role("button", name="Arquivar no G:").click()
        expect(row).to_have_count(0)
        page.get_by_role("button", name="Arquivados", exact=True).click()
        page.set_viewport_size({"width": 390, "height": 844})
        row.get_by_role("button", name="Apagar", exact=True).click()
        dialog = page.get_by_role("dialog", name="Apagar projeto definitivamente")
        expect(dialog).to_be_visible()
        final = dialog.get_by_role("button", name="Apagar definitivamente")
        expect(final).to_be_disabled()
        dialog.get_by_label("Digite o nome do projeto").fill(name)
        expect(final).to_be_enabled()
        _no_overflow(page)
        final.click()
        expect(dialog).to_have_count(0)
        expect(row).to_have_count(0)
        assert page.request.get(f"{origin}/v1/projects/{project_id}").status == 404
        assert page.request.get(preview_url).status == 404
        if package:
            assert not package.exists()
        browser.close()

def test_scene_card_opens_cinema_with_saved_wardrobe_and_ordered_references():
    origin = f"http://127.0.0.1:{WEB_PORT}"
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page()

        def create(path, **payload):
            response = page.request.post(
                origin + path, headers=headers, data={"requestId": str(uuid4()), **payload}
            )
            assert response.ok, response.text()
            return response.json()

        project = create("/v1/projects", name="Teste do elenco por cena", kind="film")
        project_id = project["id"]
        url = "/v1/projects/" + project_id
        scene = create(url + "/scenes", expectedRevision=project["revision"], title="A chegada")
        refs = []
        for filename in ("atlas-boreal.webp", "jardim-de-pedra.webp"):
            asset = page.request.post(
                origin + "/v1/assets",
                params={"projectId": project_id, "requestId": str(uuid4()), "filename": filename},
                headers={**headers, "Content-Type": "image/webp"},
                data=(ROOT / "apps/web/src/assets/demo" / filename).read_bytes(),
            )
            assert asset.ok, asset.text()
            refs.append(asset.json()["id"])
        character = create(
            url + "/cinema/characters", name="Iara", appearance="Cabelo ruivo", referenceAssetIds=refs[:1]
        )
        page.goto(origin + "/#projetos/" + project_id)
        page.get_by_text("Organizar projeto", exact=True).click()
        page.get_by_role("button", name="Cinema", exact=True).click()
        page.get_by_role("button", name="Iara", exact=True).click()
        page.get_by_label("Figurino da cena").fill("Casaco de lã")
        page.get_by_role("button", name="Adicionar imagem da cena").click()
        page.get_by_label("Imagem da cena 2", exact=True).select_option(refs[1])
        page.get_by_role("button", name="Salvar ficha da cena").click()
        page.get_by_role("link", name="Abrir cena com Iara no Cinema").click()
        expect(page).to_have_url(
            f"{origin}/#cinema/{project_id}/elenco/{scene['entityId']}/{character['id']}"
        )
        page.reload()
        expect(page.get_by_label("Referência 1", exact=True)).to_have_value(refs[0])
        expect(page.get_by_label("Referência 2", exact=True)).to_have_value(refs[1])
        prompt = page.get_by_label("O que você quer pedir ao Codex?").input_value()
        assert all(value in prompt for value in ("A chegada", "Iara", "Cabelo ruivo", "Casaco de lã"))
        browser.close()


def test_home_project_actions_and_library_archive_delete():
    origin = f"http://127.0.0.1:{WEB_PORT}"
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        name = "Projeto Biblioteca " + uuid4().hex[:8]
        created = page.request.post(
            f"{origin}/v1/projects",
            headers=headers,
            data={"requestId": str(uuid4()), "name": name, "kind": "film"},
        )
        assert created.status == 201, created.text()
        project_id = created.json()["id"]

        filename = "atlas-boreal.webp"
        media = (ROOT / "apps" / "web" / "src" / "assets" / "demo" / filename).read_bytes()
        uploaded = page.request.post(
            f"{origin}/v1/assets",
            params={"projectId": project_id, "requestId": str(uuid4()), "filename": filename},
            headers=headers | {"Content-Type": "image/webp"},
            data=media,
        )
        assert uploaded.status == 201, uploaded.text()
        asset_id = uploaded.json()["id"]

        # Ações de armazenamento ficam recolhidas no cartão até abrir Gerenciar projeto.
        page.goto(f"{origin}/#inicio")
        home_tile = page.locator(".flow-project-tile").filter(has_text=name)
        expect(home_tile.get_by_role("button", name="Apagar", exact=True)).to_be_hidden()
        home_tile.get_by_text("Gerenciar projeto", exact=True).click()
        expect(home_tile.get_by_role("button", name="Arquivar no G:")).to_be_visible()
        expect(home_tile.get_by_role("button", name="Apagar", exact=True)).to_be_visible()
        _no_overflow(page)
        page.set_viewport_size({"width": 390, "height": 844})
        _no_overflow(page)

        # Em #biblioteca/<project_id>, arquivar, restaurar e apagar a mídia.
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(f"{origin}/#biblioteca/{project_id}")
        tile = page.locator(".asset-tile").filter(has_text=filename)
        expect(tile.get_by_role("button", name="Arquivar", exact=True)).to_be_visible()
        expect(tile.get_by_role("button", name="Apagar", exact=True)).to_be_visible()
        _no_overflow(page)

        tile.get_by_role("button", name="Arquivar", exact=True).click()
        expect(tile).to_have_count(0)

        page.get_by_role("button", name="Arquivados", exact=True).click()
        expect(tile).to_have_count(1)
        tile.get_by_role("button", name="Restaurar", exact=True).click()
        expect(tile).to_have_count(0)

        page.get_by_role("button", name="Ativos", exact=True).click()
        expect(tile).to_have_count(1)
        page.set_viewport_size({"width": 390, "height": 844})
        _no_overflow(page)
        tile.get_by_role("button", name="Apagar", exact=True).click()
        dialog = page.get_by_role("dialog", name="Apagar mídia definitivamente")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Apagar definitivamente").click()
        expect(dialog).to_have_count(0)
        expect(tile).to_have_count(0)
        assert page.request.get(f"{origin}/v1/assets/{asset_id}").status == 404
        browser.close()
