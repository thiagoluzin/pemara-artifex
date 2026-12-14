"""Authenticated web entry point for ARTIFEX on the Pemara domain."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import os
import re
from contextlib import asynccontextmanager
from http.cookiejar import CookieJar, DefaultCookiePolicy
from http.cookies import CookieError, Morsel, SimpleCookie
from pathlib import Path
from time import monotonic

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.background import BackgroundTask
from starlette.staticfiles import StaticFiles

from artifex_login import render_login

HOST = "artifex.pemaratech.com.br"
ORIGIN = f"https://{HOST}"
MAESTRO_HOST = "maestro.pemaratech.com.br"
MAESTRO = "http://127.0.0.1:9501"
MAESTRO_ORIGIN = f"https://{MAESTRO_HOST}"
BRIDGE = "http://127.0.0.1:5180"
LOGIN_STYLE = "/assets/artifex-login.css"
LOGIN_CSP = (
    "default-src 'none'; style-src 'self'; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'none'"
)
AUTH_COOKIE_VALUE = re.compile(r"[A-Za-z0-9_.~+/=-]{1,2048}\Z")
SESSION = re.compile(r"[A-Za-z0-9_-]{43}\Z")
SESSION_CACHE_MAX = 256
API = re.compile(
    r"/v1/(?:health|capabilities|sonus(?:/.*)?|music|quick|cinema/options|"
    r"(?:codex/(?:turns|projects/[0-9a-f-]+/drafts)|projects|assets|engines|profiles|loras|generations)(?:/.*)?)\Z"
)
METHODS = ["GET", "HEAD", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"]
SECURITY = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000",
}
STUDIO_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; media-src 'self' blob:; "
    "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
)
CLIENT_HEADERS = ("content-type", "content-length", "range", "if-range")
RESPONSE_HEADERS = (
    "content-type",
    "content-length",
    "content-range",
    "accept-ranges",
    "content-encoding",
    "content-disposition",
    "retry-after",
    "www-authenticate",
    "content-security-policy",
)


class _NoStoredCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status
    )


def _login_headers(request: Request) -> dict:
    headers = {"Host": MAESTRO_HOST, "X-Forwarded-Proto": "https"}
    if request.method == "POST":
        headers.update({"Origin": MAESTRO_ORIGIN, "Sec-Fetch-Site": "same-origin"})
    cookies = []
    for name in ("maestro_session", "maestro_csrf"):
        value = request.cookies.get(name, "")
        if AUTH_COOKIE_VALUE.fullmatch(value):
            cookies.append(f"{name}={value}")
    if cookies:
        headers["Cookie"] = "; ".join(cookies)
    ray = request.headers.get("cf-ray", "")
    if re.fullmatch(r"[0-9a-fA-F]{8,40}-[A-Z0-9]{3,5}", ray):
        try:
            headers["CF-Connecting-IP"] = str(
                ipaddress.ip_address(request.headers.get("cf-connecting-ip", ""))
            )
            headers["CF-Ray"] = ray
        except ValueError:
            pass
    return headers


async def _check_maestro_session(token: str, client: httpx.AsyncClient) -> bool:
    # An unknown tool has no effect. The Maestro authenticates before returning this exact result.
    response = await client.get(
        MAESTRO + "/api/maestro/tool-link?tool=artifex-session-check",
        headers={"Host": MAESTRO_HOST, "Cookie": f"maestro_session={token}"},
        timeout=4,
    )
    if response.status_code == 401:
        return False
    if response.status_code != 404 or response.json() != {
        "ok": False,
        "erro": "Ferramenta desconhecida",
    }:
        raise ValueError("Contrato de sessão do Maestro indisponível.")
    return True


def _session_key(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


async def _valid_session(request: Request, client: httpx.AsyncClient) -> bool:
    token = request.cookies.get("maestro_session", "")
    if not SESSION.fullmatch(token):
        return False
    key = _session_key(token)
    cache: dict[str, float] = request.app.state.session_cache
    ttl: float = request.app.state.session_cache_ttl
    if ttl > 0 and request.method in ("GET", "HEAD") and cache.get(key, 0.0) > monotonic():
        return True
    inflight: dict[str, asyncio.Task[bool]] = request.app.state.session_checks
    task = inflight.get(key)
    if task is None:
        task = asyncio.create_task(_check_maestro_session(token, client))
        inflight[key] = task
        task.add_done_callback(lambda _: inflight.pop(key, None))
    valid = await asyncio.shield(task)
    if valid:
        if ttl > 0:
            now = monotonic()
            if len(cache) >= SESSION_CACHE_MAX:
                expired = [entry for entry, exp in cache.items() if exp <= now]
                for entry in expired:
                    cache.pop(entry, None)
                if len(cache) >= SESSION_CACHE_MAX:
                    oldest = min(cache, key=cache.__getitem__)
                    cache.pop(oldest, None)
            cache[key] = now + ttl
    else:
        cache.pop(key, None)
    return valid


def _auth_cookies(response: httpx.Response) -> list[tuple[str, Morsel]]:
    cookies = []
    for header in response.headers.get_list("set-cookie"):
        name = header.partition("=")[0]
        if name not in {"maestro_session", "maestro_csrf"}:
            continue
        try:
            parsed = SimpleCookie(header)
        except CookieError:
            continue
        if set(parsed) == {name} and not parsed[name]["domain"]:
            cookies.append((header, parsed[name]))
    return cookies


async def _login(request: Request, client: httpx.AsyncClient) -> Response:
    path = request.url.path
    if path == "/logout":
        token = request.cookies.get("maestro_session", "")
        if SESSION.fullmatch(token):
            request.app.state.session_cache.pop(_session_key(token), None)
    body = None
    headers = _login_headers(request)
    if request.method == "POST":
        if (
            path == "/login"
            and request.headers.get("content-type", "").partition(";")[0]
            != "application/x-www-form-urlencoded"
        ):
            return _error(
                415, "MAESTRO_FORM_REQUIRED", "Use a página de login do ARTIFEX."
            )
        body = bytearray()
        async for part in request.stream():
            body.extend(part)
            if len(body) > 16384:
                return _error(
                    413, "MAESTRO_FORM_TOO_LARGE", "Requisição de login inválida."
                )
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    response = await client.request(
        request.method,
        MAESTRO + path,
        headers=headers,
        content=bytes(body) if body is not None else None,
    )
    cookies = _auth_cookies(response)
    if response.is_redirect:
        result = RedirectResponse(
            "/login" if path == "/logout" else "/", status_code=303
        )
    elif path == "/login":
        csrf = next(
            (
                cookie.value
                for _, cookie in cookies
                if cookie.key == "maestro_csrf"
                and cookie["path"] == "/"
                and AUTH_COOKIE_VALUE.fullmatch(cookie.value)
            ),
            "",
        )
        status = response.status_code if csrf else 503
        result = Response(
            render_login(csrf, status),
            status_code=status,
            media_type="text/html",
            headers={"Content-Security-Policy": LOGIN_CSP},
        )
        if "retry-after" in response.headers:
            result.headers["Retry-After"] = response.headers["retry-after"]
    else:
        result = _error(
            503, "ARTIFEX_SERVICE_UNAVAILABLE", "O serviço local está indisponível."
        )
    for header, _ in cookies:
        result.headers.append("Set-Cookie", header)
    return result


async def _proxy(
    request: Request,
    client: httpx.AsyncClient,
    upstream: str,
    bridge_origin: str,
    bridge_token: str,
) -> Response:
    if not API.fullmatch(request.url.path):
        return _error(404, "ARTIFEX_ROUTE_UNKNOWN", "Rota do ARTIFEX indisponível.")
    headers = {
        key: request.headers[key] for key in CLIENT_HEADERS if key in request.headers
    }
    if bridge_token:
        parsed_origin = httpx.URL(bridge_origin)
        headers["Host"] = parsed_origin.netloc.decode("ascii")
        headers["X-Artifex-Bridge-Token"] = bridge_token
    if request.method not in ("GET", "HEAD"):
        headers.update({"Origin": bridge_origin, "Sec-Fetch-Site": "same-origin"})
    target = httpx.URL(upstream).copy_with(
        path=request.url.path,
        query=request.scope["query_string"],
    )
    outgoing = client.build_request(
        request.method,
        target,
        headers=headers,
        content=request.stream() if request.method not in ("GET", "HEAD") else None,
    )
    received = await client.send(outgoing, stream=True)
    try:
        response_headers = {
            key: received.headers[key]
            for key in RESPONSE_HEADERS
            if key in received.headers
        }

        async def stream():
            try:
                if received.is_stream_consumed:
                    yield received.content
                else:
                    async for chunk in received.aiter_raw():
                        yield chunk
            finally:
                await received.aclose()

        return StreamingResponse(
            stream(),
            status_code=received.status_code,
            headers=response_headers,
            background=BackgroundTask(received.aclose),
        )
    except BaseException:
        await received.aclose()
        raise


def create_web(
    directory: Path,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    upstream_url: str | None = None,
    bridge_origin: str | None = None,
    bridge_token: str | None = None,
    session_cache_ttl: float | None = None,
) -> FastAPI:
    resolved_upstream = upstream_url or os.environ.get("ARTIFEX_UPSTREAM_URL") or BRIDGE
    resolved_token = (
        bridge_token
        if bridge_token is not None
        else os.environ.get("ARTIFEX_BRIDGE_TOKEN", "")
    )
    resolved_origin = (
        bridge_origin
        or os.environ.get("ARTIFEX_BRIDGE_ORIGIN")
        or resolved_upstream
    )
    raw_ttl = (
        session_cache_ttl
        if session_cache_ttl is not None
        else float(os.environ.get("ARTIFEX_SESSION_CACHE_TTL", "0") or 0)
    )
    resolved_ttl = max(0.0, float(raw_ttl))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.session_checks = {}
        app.state.session_cache = {}
        app.state.session_cache_ttl = resolved_ttl
        async with httpx.AsyncClient(
            transport=transport,
            trust_env=False,
            follow_redirects=False,
            cookies=CookieJar(policy=_NoStoredCookies()),
            timeout=httpx.Timeout(90, connect=4, pool=4),
            limits=httpx.Limits(max_connections=64, max_keepalive_connections=16),
        ) as client:
            app.state.http = client
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        headers = request.headers
        if (
            request.client is None
            or request.client.host != "127.0.0.1"
            or headers.get("host") != HOST
        ):
            return _error(421, "ARTIFEX_HOST_REQUIRED", "Endereço do ARTIFEX inválido.")
        if headers.get("x-forwarded-proto") != "https":
            return RedirectResponse(ORIGIN + "/", status_code=308)
        if request.method not in ("GET", "HEAD") and (
            headers.get("origin") != ORIGIN
            or headers.get("sec-fetch-site") not in (None, "same-origin")
        ):
            return _error(
                403,
                "ARTIFEX_ORIGIN_REQUIRED",
                "A solicitação precisa partir do ARTIFEX.",
            )
        path = request.url.path
        if "\\" in path or any(segment in (".", "..") for segment in path.split("/")):
            return _error(404, "ARTIFEX_ROUTE_UNKNOWN", "Rota do ARTIFEX indisponível.")
        client = request.app.state.http
        try:
            if path == LOGIN_STYLE and request.method in ("GET", "HEAD"):
                result = FileResponse(
                    Path(__file__).with_name("artifex_login.css"), media_type="text/css"
                )
            elif path in ("/login", "/logout"):
                supported = (
                    path == "/login"
                    and request.method in ("GET", "POST")
                    or (path == "/logout" and request.method == "POST")
                )
                result = (
                    await _login(request, client)
                    if supported
                    else _error(405, "ARTIFEX_METHOD", "Método indisponível.")
                )
            elif path.startswith("/v1/") and not API.fullmatch(path):
                result = _error(
                    404, "ARTIFEX_ROUTE_UNKNOWN", "Rota do ARTIFEX indisponível."
                )
            elif not await _valid_session(request, client):
                result = (
                    _error(
                        401, "MAESTRO_LOGIN_REQUIRED", "Entre com sua conta do Maestro."
                    )
                    if path.startswith("/v1/")
                    else RedirectResponse("/login", status_code=303)
                )
            elif path == "/draft-scope" and request.method == "GET":
                # Separate browser drafts by validated Maestro session.
                scope = hashlib.sha256(
                    b"artifex/drafts/v1/" + request.cookies["maestro_session"].encode("ascii")
                ).hexdigest()
                result = JSONResponse({"scope": scope})
            else:
                result = (
                    await _proxy(
                        request,
                        client,
                        resolved_upstream,
                        resolved_origin,
                        resolved_token,
                    )
                    if path.startswith("/v1/")
                    else await call_next(request)
                )
                result.headers.setdefault("Content-Security-Policy", STUDIO_CSP)
        except (httpx.HTTPError, ValueError):
            result = _error(
                503, "ARTIFEX_SERVICE_UNAVAILABLE", "O serviço local está indisponível."
            )
        for name, value in SECURITY.items():
            result.headers[name] = value
        if path in ("/login", "/sair") and result.headers.get(
            "content-type", ""
        ).startswith("text/html"):
            # Form navigation needs the exact origin in the POST header.
            result.headers["Referrer-Policy"] = "same-origin"
        return result

    @app.get("/sair", include_in_schema=False)
    async def sign_out():
        return Response(
            '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Sair do ARTIFEX</title>'
            '<link rel="stylesheet" href="/assets/artifex-login.css"></head><body>'
            '<main class="card" aria-labelledby="logout-heading">'
            '<div class="brand"><span class="mark" aria-hidden="true">A</span>'
            '<span>ARTIFEX</span><span class="studio-pill">Estúdio</span></div>'
            '<h1 id="logout-heading">Sair do ARTIFEX</h1>'
            '<p>Encerre sua sessão web neste navegador mantendo os trabalhos na GPU local.</p>'
            '<form method="post" action="/logout"><button type="submit">Sair</button></form>'
            '<a class="secondary-link" href="/">Voltar ao estúdio</a>'
            '<p class="meta-note">Sessão protegida pelo Maestro · GPU local</p>'
            '</main></body></html>',
            media_type="text/html",
        )

    app.mount("/", StaticFiles(directory=directory, html=True), name="studio")
    return app


if __name__ == "__main__":
    studio = Path(__file__).resolve().parents[2] / "apps" / "web" / "dist"
    uvicorn.run(
        create_web(studio),
        host="127.0.0.1",
        port=int(os.environ.get("ARTIFEX_WEB_GATEWAY_PORT", "5190")),
        proxy_headers=False,
        server_header=False,
        access_log=False,
    )
