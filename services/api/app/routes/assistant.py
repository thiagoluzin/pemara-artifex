from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import UUID4, ValidationError

from app.assistant.bridge import CodexBridge
from app.assistant.contracts import AssistantError, TurnRequest, TurnSnapshot
from app.routes.local_access import is_from_host

router = APIRouter(prefix="/codex", tags=["codex"])
MAX_REQUEST_BYTES = 256 * 1024

PUBLIC_ERRORS = {
    "CODEX_BRIDGE_NOT_CONFIGURED": "A ponte do Codex está desativada no host.",
    "CODEX_FORBIDDEN": "A conversa exige uma sessão local autorizada do ARTIFEX.",
    "CODEX_INVALID_REQUEST": "Confira o pedido e as preferências selecionadas.",
    "CODEX_REQUEST_TOO_LARGE": "O pedido excede o tamanho permitido.",
    "CODEX_REQUEST_CONFLICT": "Este identificador já pertence a outro pedido ou contexto.",
    "CODEX_REQUEST_UNKNOWN": "O estado deste pedido não está disponível nesta sessão.",
    "CODEX_BUSY": "Já existe um pedido em andamento na ponte do Codex.",
    "CODEX_RATE_LIMIT": "Aguarde um minuto para enviar outro pedido.",
    "GENERATION_UNAVAILABLE": "A geração local está indisponível nesta sessão.",
    "TIMELINE_EDIT_UNAVAILABLE": "A edição da montagem pelo Codex está indisponível nesta sessão.",
    "DRAFT_UNAVAILABLE": "As propostas de Cinema estão indisponíveis nesta sessão.",
}


def authorized_bridge(request: Request, response: Response) -> CodexBridge:
    if not is_from_host(request):
        raise AssistantError(403, "CODEX_FORBIDDEN")
    response.headers["Cache-Control"] = "no-store"
    return request.app.state.codex


async def assistant_error(_request: Request, error: AssistantError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        headers={"Cache-Control": "no-store"},
        content={
            "error": {
                "code": error.code,
                "message": PUBLIC_ERRORS[error.code],
                "retryable": error.code in ("CODEX_BUSY", "CODEX_RATE_LIMIT"),
            }
        },
    )


@router.post(
    "/turns",
    status_code=202,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": TurnRequest.model_json_schema()
                    | {"$id": "urn:pemara:artifex:codex:turn:v1"}
                }
            },
        }
    },
)
async def submit_turn(request: Request, response: Response) -> TurnSnapshot:
    bridge = authorized_bridge(request, response)
    if (
        request.headers.get("content-type", "").partition(";")[0].strip()
        != "application/json"
    ):
        raise AssistantError(422, "CODEX_INVALID_REQUEST")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BYTES:
            raise AssistantError(413, "CODEX_REQUEST_TOO_LARGE")
        body.extend(chunk)
    try:
        payload = TurnRequest.model_validate_json(body)
    except ValidationError as exc:
        raise AssistantError(422, "CODEX_INVALID_REQUEST") from exc
    if previous := await run_in_threadpool(bridge.existing, payload):
        return previous
    if payload.timelineEdit:
        if not bridge.mcp or not bridge.timeline_agent:
            raise AssistantError(409, "TIMELINE_EDIT_UNAVAILABLE")
        await run_in_threadpool(bridge.timeline_agent.prepare, payload.timelineEdit)
    if payload.draftProposal:
        if not bridge.project_tools:
            raise AssistantError(409, "DRAFT_UNAVAILABLE")
        await run_in_threadpool(bridge.project_tools.prepare, payload.draftProposal)
    if generation := payload.generation_request():
        if not bridge.mcp or not bridge.generation:
            raise AssistantError(409, "GENERATION_UNAVAILABLE")
        await run_in_threadpool(bridge.generation.prepare, generation)
    return bridge.submit(payload)


@router.get("/turns/{conversation_id}/{request_id}")
async def get_turn(
    request: Request, response: Response, conversation_id: UUID4, request_id: UUID4
) -> TurnSnapshot:
    bridge = authorized_bridge(request, response)
    return await run_in_threadpool(bridge.snapshot, conversation_id, request_id)


@router.post("/turns/{conversation_id}/{request_id}/cancel")
async def cancel_turn(
    request: Request, response: Response, conversation_id: UUID4, request_id: UUID4
) -> TurnSnapshot:
    return authorized_bridge(request, response).cancel(conversation_id, request_id)


@router.get("/projects/{project_id}/drafts")
def project_drafts(request: Request, response: Response, project_id: UUID4) -> dict:
    bridge = authorized_bridge(request, response)
    if not bridge.project_tools:
        raise AssistantError(409, "DRAFT_UNAVAILABLE")
    return bridge.project_tools.list_drafts(project_id)
