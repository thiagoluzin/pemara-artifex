import json

import httpx
from fastapi.testclient import TestClient

from artifex_web import (
    BRIDGE,
    MAESTRO,
    MAESTRO_HOST,
    MAESTRO_ORIGIN,
    ORIGIN,
    create_web,
)


class Body(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"media"


def test_web_reuses_maestro_auth_and_protects_assets_and_request_origin(tmp_path):
    (tmp_path / "index.html").write_text("<h1>ARTIFEX</h1>", encoding="utf-8")
    token = "a" * 43
    seen = []
    active = True

    async def upstream(request: httpx.Request) -> httpx.Response:
        nonlocal active
        seen.append(request)
        if request.url.host == httpx.URL(MAESTRO).host and request.url.port == 9501:
            assert request.headers["host"] == MAESTRO_HOST
            if request.url.path == "/login" and request.method == "GET":
                assert "maestro_session=" not in request.headers.get("cookie", "")
                return httpx.Response(
                    200,
                    text="<form>Maestro</form>",
                    headers=[
                        ("Set-Cookie", "maestro_csrf=; Max-Age=0; Path=/login; Secure"),
                        (
                            "Set-Cookie",
                            "maestro_csrf=mock; Path=/; HttpOnly; SameSite=Strict; Secure",
                        ),
                    ],
                )
            if request.url.path == "/login":
                assert request.headers["origin"] == MAESTRO_ORIGIN
                assert request.headers["cookie"] == "maestro_csrf=mock"
                body = await request.aread()
                assert b"csrf_token=mock" in body
                if b"usuario=fixture-retry" in body:
                    return httpx.Response(
                        429,
                        text="<form>Maestro</form>",
                        headers={
                            "Retry-After": "60",
                            "Set-Cookie": "maestro_csrf=mock; Path=/; Secure",
                        },
                    )
                return httpx.Response(
                    302,
                    headers={
                        "Location": "/?maestro",
                        "Set-Cookie": f"maestro_session={token}; Path=/; HttpOnly; SameSite=Strict; Secure",
                    },
                )
            if request.url.path == "/logout":
                active = False
                return httpx.Response(
                    302,
                    headers={
                        "Location": "/login",
                        "Set-Cookie": "maestro_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict; Secure",
                    },
                )
            assert request.url.path == "/api/maestro/tool-link"
            if active and request.headers.get("cookie") == f"maestro_session={token}":
                return httpx.Response(
                    404, json={"ok": False, "erro": "Ferramenta desconhecida"}
                )
            return httpx.Response(401)
        assert request.url.port == 5180
        assert (
            "cookie" not in request.headers
            and "x-artifex-bridge-token" not in request.headers
        )
        if request.method == "POST":
            assert request.headers["origin"] == BRIDGE
            assert json.loads(await request.aread()) == {"title": "Projeto"}
            return httpx.Response(201, stream=Body())
        assert request.headers["range"] == "bytes=0-4"
        return httpx.Response(
            206, stream=Body(), headers={"Content-Range": "bytes 0-4/15"}
        )

    app = create_web(tmp_path, transport=httpx.MockTransport(upstream))
    with TestClient(
        app,
        base_url=ORIGIN,
        headers={"X-Forwarded-Proto": "https"},
        client=("127.0.0.1", 41000),
    ) as first:
        assert first.get("/v1/projects").status_code == 401 and not seen
        assert first.get("/v1/internal/artifex-mcp").status_code == 404
        assert (
            first.get("/", headers={"Host": "not-artifex.example"}).status_code == 421
        )
        assert first.get("/draft-scope", follow_redirects=False).status_code == 303
        login = first.get("/login")
        assert login.status_code == 200
        assert (
            "Entrar no ARTIFEX" in login.text
            and "<form>Maestro</form>" not in login.text
        )
        assert 'name="csrf_token" value="mock"' in login.text
        assert login.headers["referrer-policy"] == "same-origin"
        assert "form-action 'self'" in login.headers["content-security-policy"]
        style = first.get("/assets/artifex-login.css")
        assert style.status_code == 200 and style.headers["content-type"].startswith(
            "text/css"
        )
        assert first.get("/assets/auth.css", follow_redirects=False).status_code == 303
        rejected = first.post(
            "/login", data={"csrf_token": "mock"}, headers={"Origin": "null"}
        )
        assert rejected.status_code == 403 and seen[-1].method == "GET"
        limited = first.post(
            "/login",
            data={"csrf_token": "mock", "usuario": "fixture-retry"},
            headers={"Origin": ORIGIN},
        )
        assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
        assert "Muitas tentativas" in limited.text
        signed = first.post(
            "/login",
            data={"csrf_token": "mock"},
            headers={"Origin": ORIGIN},
            follow_redirects=False,
        )
        assert signed.status_code == 303 and signed.headers["location"] == "/"
        assert first.get("/").text == "<h1>ARTIFEX</h1>"
        scope = first.get("/draft-scope")
        assert scope.status_code == 200
        assert len(scope.json()["scope"]) == 64 and token not in scope.text
        assert scope.json() == first.get("/draft-scope").json()
        assert "no-store" in scope.headers["cache-control"]
        assert first.get("/sair").headers["referrer-policy"] == "same-origin"
        assert (
            first.post(
                "/v1/projects",
                json={"title": "Projeto"},
                headers={"Origin": "https://example.test"},
            ).status_code
            == 403
        )
        reply = first.post(
            "/v1/projects",
            json={"title": "Projeto"},
            headers={
                "Origin": ORIGIN,
                "X-Artifex-Bridge-Token": "ignored",
            },
        )
        assert reply.status_code == 201
        partial = first.get("/v1/assets/abc/preview", headers={"Range": "bytes=0-4"})
        assert (
            partial.status_code == 206
            and partial.headers["content-range"] == "bytes 0-4/15"
        )
        assert partial.headers["cache-control"] == "private, no-store"
        first.cookies.clear()
        assert first.get("/login").status_code == 200
        assert first.get("/v1/projects").status_code == 401
        # Stop the Maestro session from another page and verify the next API read.
        active = False
        assert (
            first.get(
                "/v1/projects", headers={"Cookie": f"maestro_session={token}"}
            ).status_code
            == 401
        )


def test_web_direct_api_token_injection_and_singleflight_session_check(tmp_path):
    import asyncio
    import zipfile
    import pytest
    from app.persistence.project_archive import read_bounded_zip_entry

    (tmp_path / "index.html").write_text("<h1>ARTIFEX</h1>", encoding="utf-8")
    token = "b" * 43
    maestro_calls = 0
    api_requests = []
    gate = asyncio.Event()

    async def upstream(request: httpx.Request) -> httpx.Response:
        nonlocal maestro_calls
        if request.url.port == 9501:
            maestro_calls += 1
            await gate.wait()
            return httpx.Response(
                404, json={"ok": False, "erro": "Ferramenta desconhecida"}
            )
        api_requests.append(request)
        return httpx.Response(200, json={"items": []})

    app = create_web(
        tmp_path,
        transport=httpx.MockTransport(upstream),
        upstream_url="http://127.0.0.1:8016",
        bridge_origin="http://127.0.0.1:5178",
        bridge_token="secret-bridge-token",
    )

    async def exercise():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 41001)),
                base_url=ORIGIN,
                headers={
                    "X-Forwarded-Proto": "https",
                    "Cookie": f"maestro_session={token}",
                },
            ) as client:
                tasks = [
                    asyncio.create_task(client.get("/v1/projects")) for _ in range(8)
                ]
                await asyncio.sleep(0.02)
                gate.set()
                responses = await asyncio.gather(*tasks)
                assert all(r.status_code == 200 for r in responses)
                assert maestro_calls == 1
                assert len(api_requests) == 8
                assert api_requests[0].url.port == 8016
                assert (
                    api_requests[0].headers["x-artifex-bridge-token"]
                    == "secret-bridge-token"
                )
                assert api_requests[0].headers["host"] == "127.0.0.1:5178"

    asyncio.run(exercise())

    # Verify Zip Bomb bounded reader rejects oversized streams and _pump enforces byte limits
    import io
    from app.persistence.project_archive import _pump

    bomb = tmp_path / "bomb.zip"
    with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("catalogo.json", b"0" * (256 * 1024))
    with zipfile.ZipFile(bomb, "r") as zf:
        with pytest.raises(ValueError, match="limite"):
            read_bounded_zip_entry(zf, "catalogo.json", 64 * 1024)
    with pytest.raises(ValueError, match="limite"):
        _pump(io.BytesIO(b"x" * (128 * 1024)), limit=32 * 1024)


def test_web_session_cache_coalesces_reads_invalidates_logout_and_bypasses_writes(tmp_path):
    (tmp_path / "index.html").write_text("<h1>ARTIFEX</h1>", encoding="utf-8")
    token = "c" * 43
    active = True
    maestro_calls = 0

    async def upstream(request: httpx.Request) -> httpx.Response:
        nonlocal active, maestro_calls
        if request.url.port == 9501:
            maestro_calls += 1
            if request.url.path == "/logout":
                active = False
                return httpx.Response(
                    302,
                    headers={
                        "Location": "/login",
                        "Set-Cookie": "maestro_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict; Secure",
                    },
                )
            assert request.url.path == "/api/maestro/tool-link"
            if active and request.headers.get("cookie") == f"maestro_session={token}":
                return httpx.Response(404, json={"ok": False, "erro": "Ferramenta desconhecida"})
            return httpx.Response(401)
        return httpx.Response(200, json={"ok": True})

    app = create_web(
        tmp_path,
        transport=httpx.MockTransport(upstream),
        session_cache_ttl=5.0,
    )
    with TestClient(
        app,
        base_url=ORIGIN,
        headers={"X-Forwarded-Proto": "https", "Cookie": f"maestro_session={token}"},
        client=("127.0.0.1", 41002),
    ) as client:
        for _ in range(4):
            assert client.get("/v1/projects").status_code == 200
        assert maestro_calls == 1

        # Writes bypass the read cache and always verify with Maestro.
        assert client.post("/v1/projects", json={}, headers={"Origin": ORIGIN}).status_code == 200
        assert maestro_calls == 2

        # Logout clears cached token immediately even before Maestro TTL expires.
        out = client.post("/logout", headers={"Origin": ORIGIN}, follow_redirects=False)
        assert out.status_code == 303
        assert client.get("/v1/projects", headers={"Cookie": f"maestro_session={token}"}).status_code == 401

        # Reset active session, prime cache, revoke upstream, then confirm write failure evicts cache.
        active = True
        calls_before = maestro_calls
        assert client.get("/v1/projects", headers={"Cookie": f"maestro_session={token}"}).status_code == 200
        assert maestro_calls == calls_before + 1
        active = False
        assert client.post("/v1/projects", json={}, headers={"Origin": ORIGIN, "Cookie": f"maestro_session={token}"}).status_code == 401
        assert client.get("/v1/projects", headers={"Cookie": f"maestro_session={token}"}).status_code == 401
