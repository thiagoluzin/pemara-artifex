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
                    headers={
                        "Set-Cookie": "maestro_csrf=mock; Path=/; HttpOnly; SameSite=Strict; Secure",
                    },
                )
            if request.url.path == "/login":
                assert request.headers["origin"] == MAESTRO_ORIGIN
                assert request.headers["cookie"] == "maestro_csrf=mock"
                assert b"csrf_token=mock" in await request.aread()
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
        assert first.get("/login").text == "<form>Maestro</form>"
        signed = first.post(
            "/login",
            data={"csrf_token": "mock"},
            headers={"Origin": ORIGIN},
            follow_redirects=False,
        )
        assert signed.status_code == 303 and signed.headers["location"] == "/"
        assert first.get("/").text == "<h1>ARTIFEX</h1>"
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
