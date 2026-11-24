from __future__ import annotations

import hmac
import sqlite3
from collections import deque
from time import monotonic

from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.requests import ClientDisconnect

from app.config import settings
from app.workspace.errors import WorkspaceError


def is_from_host(request: Request) -> bool:
    host_origin = f"http://{request.headers.get('host', '')}"
    origin = request.headers.get("origin")
    token = request.headers.get("x-artifex-bridge-token", "")
    return (
        bool(settings.bridge_token)
        and hmac.compare_digest(settings.bridge_token.encode(), token.encode())
        and host_origin in settings.allowed_origins
        and request.headers.get("sec-fetch-site") in (None, "same-origin")
        and (
            origin == host_origin
            or (origin is None and request.method in ("GET", "HEAD"))
        )
    )


class WriteBudget:
    def __init__(self):
        self.recent: deque[float] = deque()

    def admit(self) -> None:
        now = monotonic()
        while self.recent and now - self.recent[0] >= 60:
            self.recent.popleft()
        if len(self.recent) >= 90:
            raise WorkspaceError(
                429,
                "WRITE_RATE_LIMIT",
                "Aguarde um minuto antes de salvar outra alteração.",
            )
        self.recent.append(now)


class WorkspaceRoute(APIRoute):
    json_body = False

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def guarded(request: Request):
            if not is_from_host(request):
                raise WorkspaceError(
                    403,
                    "LOCAL_SESSION_REQUIRED",
                    "Abra o ARTIFEX pela sessão autorizada deste computador.",
                )
            try:
                if request.method in ("POST", "PATCH"):
                    request.app.state.write_budget.admit()
                    if self.json_body:
                        request = await _limit_json(request)
                response = await handle(request)
            except (sqlite3.Error, OSError) as exc:
                raise WorkspaceError(
                    503,
                    "STORAGE_UNAVAILABLE",
                    "O armazenamento local está ocupado ou indisponível. Tente novamente.",
                ) from exc
            except ClientDisconnect as exc:
                raise WorkspaceError(
                    400,
                    "TRANSFER_INTERRUPTED",
                    "A transferência foi interrompida. Você pode tentar novamente.",
                ) from exc
            response.headers.setdefault("Cache-Control", "no-store")
            return response

        return guarded


class WorkspaceJSONRoute(WorkspaceRoute):
    json_body = True


async def _limit_json(request: Request) -> Request:
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        raise WorkspaceError(415, "JSON_REQUIRED", "Envie os dados em JSON.")
    maximum = 48 * 1024
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > maximum:
            raise WorkspaceError(
                413, "BODY_TOO_LARGE", "Os dados excedem o tamanho permitido."
            )
        body.extend(chunk)

    async def receive():
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    return Request(request.scope, receive)


async def workspace_error(_request: Request, error: WorkspaceError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        headers={"Cache-Control": "no-store"},
        content={
            "error": {
                "code": error.code,
                "message": error.message,
                "retryable": error.status in (429, 503),
                "details": error.details,
            }
        },
    )


async def validation_error(request: Request, error: RequestValidationError):
    if isinstance(request.scope.get("route"), WorkspaceRoute):
        return await workspace_error(
            request,
            WorkspaceError(
                422,
                "INVALID_WORKSPACE_INPUT",
                "Confira os campos e identificadores informados.",
            ),
        )
    return await request_validation_exception_handler(request, error)
