from __future__ import annotations

import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import UUID4, ValidationError

from app.generation.cinema_profile import (
    ENGINE_ID as VIDEO_ENGINE,
    PROFILE as VIDEO_PROFILE,
)
from app.generation.contracts import SONUS_ENGINE_ID
from app.generation.mcp_stdio import TOOLS, EmptyInput, ToolCall
from app.generation.registry import ENGINE_ID, PROFILES, QWEN
from app.generation.sonus_profile import PROFILE as SONUS_PROFILE
from app.routes.local_access import WorkspaceRoute
from app.timeline.assistant import TIMELINE_TOOLS
from app.workspace.errors import WorkspaceError

router = APIRouter(route_class=WorkspaceRoute, tags=["generation"])
internal = APIRouter(include_in_schema=False)


@router.get("/engines")
def list_engines(
    request: Request, mediaType: Literal["image", "video", "audio"] | None = None
) -> dict:
    service = request.app.state.generation
    items = []
    if mediaType in (None, "image"):
        items.extend((service.registry.check(), service.qwen.check()))
    if mediaType in (None, "video"):
        items.append(service.cinema.check())
    if mediaType in (None, "audio"):
        items.append(service.sonus.check())
    return {"items": items}


@router.get("/engines/{engine_id}")
def get_engine(request: Request, engine_id: str) -> dict:
    if engine_id == SONUS_ENGINE_ID:
        return request.app.state.generation.sonus.check()
    if engine_id == VIDEO_ENGINE:
        return request.app.state.generation.cinema.check()
    if engine_id == QWEN:
        return request.app.state.generation.qwen.check()
    if engine_id != ENGINE_ID:
        raise WorkspaceError(
            404, "ENGINE_NOT_FOUND", "Motor indisponível no catálogo do ARTIFEX."
        )
    return request.app.state.generation.registry.check()


@router.get("/profiles")
def list_profiles(request: Request, engineId: str | None = None) -> dict:
    service = request.app.state.generation
    items = (
        [p for p in PROFILES.values() if engineId in (None, p["engineId"])]
        if service.registry.client
        else []
    )
    if engineId in (None, VIDEO_ENGINE) and service.cinema.client:
        items.append(VIDEO_PROFILE)
    if (
        engineId in (None, SONUS_ENGINE_ID)
        and service.sonus.check()["status"] == "available"
    ):
        items.append(SONUS_PROFILE)
    return {"items": items}


@router.get("/loras")
def list_loras(request: Request, engineId: str | None = None) -> dict:
    return {
        "items": request.app.state.generation.loras.list()
        if engineId in (None, ENGINE_ID)
        else []
    }


@router.get("/generations")
def list_jobs(
    request: Request,
    projectId: UUID4,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    mediaType: Literal["image", "video", "audio"] | None = None,
) -> dict:
    return {
        "items": request.app.state.generation.jobs.list(
            str(projectId), limit, mediaType
        )
    }


@router.get("/generations/{job_id}")
def get_job(request: Request, job_id: UUID4) -> dict:
    return request.app.state.generation.jobs.get(str(job_id))


@router.post("/generations/{job_id}/cancel")
def cancel_job(request: Request, job_id: UUID4) -> dict:
    return request.app.state.generation.jobs.cancel(str(job_id))


@internal.post("/internal/artifex-mcp")
async def mcp_call(request: Request) -> dict:
    service = request.app.state.generation
    timeline_agent = request.app.state.codex.timeline_agent
    token = request.headers.get("x-artifex-mcp-token", "")
    if not (service.mcp_enabled or timeline_agent) or not hmac.compare_digest(
        token.encode(), service.mcp_token.encode()
    ):
        raise WorkspaceError(
            403, "MCP_SESSION_REQUIRED", "Sessão MCP local do ARTIFEX indisponível."
        )
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16 * 1024:
            raise WorkspaceError(
                413,
                "TOOL_INPUT_INVALID",
                "Os dados da ferramenta excedem o limite permitido.",
            )
        body.extend(chunk)
    try:
        tool = ToolCall.model_validate_json(body)
        schema, _ = TOOLS[tool.name]
        arguments = schema.model_validate(tool.arguments)
    except (ValidationError, KeyError) as exc:
        raise WorkspaceError(
            422, "TOOL_INPUT_INVALID", "Confira os parâmetros da ferramenta."
        ) from exc
    if tool.name in TIMELINE_TOOLS:
        if not timeline_agent:
            raise WorkspaceError(
                409,
                "TIMELINE_EDIT_UNAVAILABLE",
                "A montagem do ARTIFEX está indisponível.",
            )
        return await run_in_threadpool(timeline_agent.tool, tool.name, arguments)
    return await run_in_threadpool(
        service.tool,
        tool.name,
        None if isinstance(arguments, EmptyInput) else arguments,
    )
