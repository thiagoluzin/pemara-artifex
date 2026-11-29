from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi import Response
from pydantic import UUID4

from app.routes.local_access import WorkspaceJSONRoute
from app.workspace.errors import WorkspaceError
from app.timeline.contracts import (
    Command,
    CutPair,
    CutPreview,
    CreateTakeVersion,
    CreateTimeline,
    EditTimeline,
    ExportTimeline,
    PutCharacter,
    QueueAutomaticBackground,
    QueueBackgroundRepair,
    RestoreTimeline,
    ReviewTakeVersion,
    TakeMarker,
)

router = APIRouter(
    prefix="/projects/{project_id}", tags=["cinema"], route_class=WorkspaceJSONRoute
)


async def _cut_pair(request: Request, project_id: UUID4, payload: CutPair):
    from app.timeline.cut_pair import analyze_pair

    slots = request.app.state.analysis_slots
    if slots.locked():
        raise WorkspaceError(429, "ANALYSIS_BUSY", "A análise local está ocupada. Tente novamente.")
    async with slots:
        return await run_in_threadpool(analyze_pair, request.app.state.assets, str(project_id), payload)


@router.post("/timeline/cut-suggestion")
async def suggest_cut(request: Request, project_id: UUID4, payload: CutPair) -> dict:
    return await _cut_pair(request, project_id, payload)


@router.post("/timeline/cut-preview", response_class=Response)
async def preview_cut(request: Request, project_id: UUID4, payload: CutPreview) -> Response:
    return Response(await _cut_pair(request, project_id, payload), media_type="video/mp4")


@router.get("/timeline")
def get_timeline(
    request: Request,
    project_id: UUID4,
    revision: Annotated[int, Query(ge=1)] | None = None,
) -> dict:
    return request.app.state.timelines.get(str(project_id), revision)


@router.post("/timeline", status_code=201)
def create_timeline(
    request: Request, project_id: UUID4, payload: CreateTimeline
) -> dict:
    return request.app.state.timelines.create(str(project_id), payload)


@router.patch("/timeline")
def edit_timeline(request: Request, project_id: UUID4, payload: EditTimeline) -> dict:
    return request.app.state.timelines.change(str(project_id), payload)


@router.post("/timeline/restore")
def restore_timeline(
    request: Request, project_id: UUID4, payload: RestoreTimeline
) -> dict:
    return request.app.state.timelines.change(str(project_id), payload)


@router.get("/timeline/background-repairs")
def background_repair(
    request: Request, project_id: UUID4, clipId: UUID4, assetId: UUID4
) -> dict:
    service = request.app.state.generation
    return {
        "ready": service.background_ready(),
        "job": service.jobs.background_for_clip(
            str(project_id), str(clipId), str(assetId)
        ),
    }


@router.post("/timeline/background-repairs", status_code=202)
def queue_background_repair(
    request: Request, project_id: UUID4, payload: QueueBackgroundRepair
) -> dict:
    return request.app.state.generation.queue_background_repair(
        str(project_id), payload
    )


@router.post("/timeline/background-repairs/automatic", status_code=202)
def queue_automatic_background(
    request: Request, project_id: UUID4, payload: QueueAutomaticBackground
) -> dict:
    return request.app.state.timelines.queue_automatic_background(
        str(project_id), payload.expectedRevision
    )


@router.get("/cinema")
def get_board(request: Request, project_id: UUID4) -> dict:
    return request.app.state.cinema_board.get(str(project_id))


@router.get("/cinema/scenes/{scene_id}/characters/{character_id}")
def scene_character(request: Request, project_id: UUID4, scene_id: UUID4, character_id: UUID4) -> dict:
    return request.app.state.cinema_board.scene_brief(str(project_id), str(scene_id), str(character_id))


@router.post("/cinema/characters", status_code=201)
def create_character(
    request: Request, project_id: UUID4, payload: PutCharacter
) -> dict:
    return request.app.state.cinema_board.character(str(project_id), payload)


@router.patch("/cinema/characters/{character_id}")
def edit_character(
    request: Request, project_id: UUID4, character_id: UUID4, payload: PutCharacter
) -> dict:
    return request.app.state.cinema_board.character(
        str(project_id), payload, str(character_id)
    )


@router.post("/cinema/takes/{take_id}/versions", status_code=201)
def add_version(
    request: Request, project_id: UUID4, take_id: UUID4, payload: CreateTakeVersion
) -> dict:
    return request.app.state.cinema_board.add_version(
        str(project_id), str(take_id), payload
    )


@router.post("/cinema/takes/{take_id}/versions/{version_id}/review")
def review_version(
    request: Request,
    project_id: UUID4,
    take_id: UUID4,
    version_id: UUID4,
    payload: ReviewTakeVersion,
) -> dict:
    return request.app.state.cinema_board.review(
        str(project_id), str(take_id), str(version_id), payload
    )


@router.post("/cinema/takes/{take_id}/versions/{version_id}/markers", status_code=201)
def mark_frame(
    request: Request,
    project_id: UUID4,
    take_id: UUID4,
    version_id: UUID4,
    payload: TakeMarker,
) -> dict:
    return request.app.state.cinema_board.review(
        str(project_id), str(take_id), str(version_id), payload
    )


@router.get("/timeline/exports")
def list_exports(request: Request, project_id: UUID4) -> dict:
    return request.app.state.exports.list(str(project_id))


@router.get("/timeline/interchange", response_class=FileResponse)
async def interchange(
    request: Request, project_id: UUID4, revision: Annotated[int, Query(ge=1)]
):
    from app.timeline.interchange import bundle

    slot = request.app.state.backup_slot
    if slot.locked():
        raise WorkspaceError(
            429,
            "PROJECT_STORAGE_BUSY",
            "Aguarde a operação de empacotamento em andamento.",
        )
    async with slot:
        state = (
            await run_in_threadpool(
                request.app.state.timelines.get, str(project_id), revision
            )
        )["timeline"]
        return await run_in_threadpool(bundle, state, request.app.state.assets)


@router.post("/timeline/exports", status_code=202)
def queue_export(request: Request, project_id: UUID4, payload: ExportTimeline) -> dict:
    return request.app.state.exports.queue(str(project_id), payload)


@router.post("/timeline/exports/{export_id}/cancel")
def cancel_export(
    request: Request, project_id: UUID4, export_id: UUID4, _payload: Command
) -> dict:
    return request.app.state.exports.cancel(str(project_id), str(export_id))


@router.get("/timeline/exports/{export_id}/media", response_class=FileResponse)
def export_media(
    request: Request, project_id: UUID4, export_id: UUID4, download: bool = False
) -> FileResponse:
    path = request.app.state.exports.path(str(project_id), str(export_id))
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"ARTIFEX-{export_id}.mp4" if download else None,
    )
