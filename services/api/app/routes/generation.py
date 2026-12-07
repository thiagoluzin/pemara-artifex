from __future__ import annotations

import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import UUID4, ValidationError

from app.assistant.project_tools import PROJECT_TOOLS
from app.generation.cinema_profile import (
    ENGINE_ID as VIDEO_ENGINE,
    PROFILE as VIDEO_PROFILE,
)
from app.generation.contracts import FOLEY_ENGINE_ID, SEEDVC_ENGINE_ID, SONUS_ENGINE_ID
from app.generation.mcp_stdio import TOOLS, EmptyInput, ToolCall
from app.generation.owner_retirement import require_allowed
from app.generation import model_licenses, quick_video
from app.generation.music import ACE, ACE_PROFILE, GENRES, ENGINE as MUSIC_ENGINE, PROFILE as MUSIC_PROFILE
from app.generation.registry import ENGINE_ID, PROFILES
from app.generation.sonus_foley import PROFILE as FOLEY_PROFILE
from app.generation.sonus_profile import PROFILE as SONUS_PROFILE
from app.generation.sonus_seedvc import PROFILE as SEEDVC_PROFILE
from app.persistence.projects import QUICK_COLLECTION
from app.routes.local_access import WorkspaceRoute
from app.timeline.assistant import TIMELINE_TOOLS
from app.workspace.errors import WorkspaceError

router = APIRouter(route_class=WorkspaceRoute, tags=["generation"])
internal = APIRouter(include_in_schema=False)


@router.get("/quick")
def quick_options(request: Request) -> dict:
    service = request.app.state.generation
    status, reasons = service.quick_video_status()
    return {"collectionId": QUICK_COLLECTION, "videoReady": status == "available" and service.jobs.worker_ready(),
            "reasons": reasons, "videoProfileId": None, "requiresEngineSelection": True}


@router.get("/cinema/options")
def cinema_options(request: Request) -> dict:
    service = request.app.state.generation
    return {"engines": quick_video.choices(service.cinema), "workerReady": service.jobs.worker_ready(),
            "tiers": {key: {"width": w, "height": h, "steps": steps} for key, (w,h,steps) in quick_video.TIERS.items()}}


@router.get("/music")
def music_options(request: Request) -> dict:
    service = request.app.state.generation
    worker = service.jobs.worker_ready()
    engines = []
    for profile in (MUSIC_PROFILE, ACE_PROFILE):
        manifest = service.music.check(profile["engineId"])
        engines.append({**profile, "available": worker and manifest["status"] == "available",
                        "reasons": manifest["reasons"] if worker else ["GENERATION_WORKER_UNAVAILABLE"]})
    return {"collectionId": QUICK_COLLECTION, "engines": engines,
            "genres": [{"id": key, "name": value} for key, value in GENRES.items()]}


@router.get("/engines")
def list_engines(
    request: Request, mediaType: Literal["image", "video", "audio"] | None = None
) -> dict:
    service = request.app.state.generation
    items = []
    if mediaType in (None, "image"):
        items.extend(registry.check() for registry in service.image_registries.values())
    if mediaType in (None, "video"):
        items.append(service.cinema.check())
        items.extend(quick_video.manifest(service.cinema, profile) for profile in quick_video.ACTIVE_VARIANTS)
    if mediaType in (None, "audio"):
        items.extend((service.sonus.check(), service.seedvc.check(), service.foley.check(), service.music.check(), service.music.check(ACE)))
    return {"items": items, "licenseInventory": model_licenses.inventory()}


@router.get("/engines/{engine_id}")
def get_engine(request: Request, engine_id: str) -> dict:
    require_allowed(engine=engine_id)
    if engine_id == ACE:
        return request.app.state.generation.music.check(ACE)
    if engine_id == MUSIC_ENGINE:
        return request.app.state.generation.music.check()
    if engine_id == SONUS_ENGINE_ID:
        return request.app.state.generation.sonus.check()
    if engine_id == SEEDVC_ENGINE_ID:
        return request.app.state.generation.seedvc.check()
    if engine_id == FOLEY_ENGINE_ID:
        return request.app.state.generation.foley.check()
    for profile, (engine, _, _) in quick_video.VARIANTS.items():
        if engine_id == engine:
            return quick_video.manifest(request.app.state.generation.cinema, profile)
    if engine_id == VIDEO_ENGINE:
        return request.app.state.generation.cinema.check()
    if engine_id in request.app.state.generation.image_registries:
        return request.app.state.generation.image_registries[engine_id].check()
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
    if service.cinema.client:
        items.extend(p for p in quick_video.descriptions() if engineId in (None, p["engineId"]))
        if engineId in (None, VIDEO_ENGINE) and service.cinema.check(guided=True)["status"] == "available":
            from app.generation.cinema_profile import GUIDED_PROFILE
            items.append(GUIDED_PROFILE)
    if (
        engineId in (None, SONUS_ENGINE_ID)
        and service.sonus.check()["status"] == "available"
    ):
        items.append(SONUS_PROFILE)
    if engineId in (None, SEEDVC_ENGINE_ID) and service.seedvc.check()["status"] == "available":
        items.append(SEEDVC_PROFILE)
    if engineId in (None, FOLEY_ENGINE_ID) and service.foley.check()["status"] == "available":
        items.append(FOLEY_PROFILE)
    if engineId in (None, MUSIC_ENGINE) and service.music.check()["status"] == "available":
        items.append(MUSIC_PROFILE)
    if engineId in (None, ACE) and service.music.check(ACE)["status"] == "available":
        items.append(ACE_PROFILE)
    return {"items": items}


@router.get("/loras")
def list_loras(request: Request, engineId: str | None = None, profileId: str | None = None, clipMode: str | None = None) -> dict:
    if profileId is not None or clipMode is not None:
        from app.generation.cinema_loras import binding

        require_allowed(profile=profileId, engine=engineId)
        variant = quick_video.ACTIVE_VARIANTS.get(profileId)
        if not variant or clipMode not in variant[2] or engineId not in (None, variant[0]):
            raise WorkspaceError(422, "LORA_PROFILE_INVALID", "Escolha um perfil e um modo do Cinema.")
        required = next((name for folder, name, *_ in quick_video.files_for(profileId, clipMode) if folder == "loras"), None)
        return {"items": [model_licenses.describe_lora({**item, "compatibility": binding(item, required)})
                          for item in request.app.state.generation.cinema.loras.list()]}
    return {
        "items": [model_licenses.describe_lora(item) for item in request.app.state.generation.loras.list()]
        if engineId in (None, ENGINE_ID)
        else []
    }


@router.get("/generations")
def list_jobs(
    request: Request,
    projectId: UUID4,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    mediaType: Literal["image", "video", "audio"] | None = None,
    intent: Literal["music"] | None = None,
) -> dict:
    return {
        "items": request.app.state.generation.jobs.list(
            str(projectId), limit, mediaType, intent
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
    bridge = request.app.state.codex
    timeline_agent = bridge.timeline_agent
    token = request.headers.get("x-artifex-mcp-token", "")
    if (
        not bridge.enabled or not bridge.mcp or request.client is None
        or request.client.host not in {"127.0.0.1", "::1"}
        or not hmac.compare_digest(token.encode(), service.mcp_token.encode())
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
    request.app.state.mcp_budget.admit()
    if tool.name in PROJECT_TOOLS:
        return await run_in_threadpool(bridge.project_tools.tool, tool.name, arguments)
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
