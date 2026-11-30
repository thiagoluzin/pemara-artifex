from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import UUID4

from app.routes.local_access import WorkspaceJSONRoute
from app.timeline.contracts import Command, ExportTimeline
from app.timeline.film import EditFilm

router = APIRouter(
    prefix="/projects/{project_id}/film",
    tags=["cinema"],
    route_class=WorkspaceJSONRoute,
)


@router.get("")
def film(request: Request, project_id: UUID4):
    return request.app.state.films.get(str(project_id))


@router.patch("")
def edit(request: Request, project_id: UUID4, payload: EditFilm):
    return request.app.state.films.edit(str(project_id), payload)


@router.post("/exports", status_code=202)
def export(request: Request, project_id: UUID4, payload: ExportTimeline):
    return request.app.state.films.queue(str(project_id), payload)


@router.post("/exports/{identifier}/{action}")
def control(
    request: Request,
    project_id: UUID4,
    identifier: UUID4,
    action: Literal["pause", "resume"],
    payload: Command,
):
    return request.app.state.films.control(
        str(project_id), str(identifier), action, payload
    )


@router.get("/exports/{identifier}/media", response_class=FileResponse)
def media(
    request: Request, project_id: UUID4, identifier: UUID4, download: bool = False
):
    path = request.app.state.films.path(str(project_id), str(identifier))
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"ARTIFEX-filme-{identifier}.mp4" if download else None,
    )
