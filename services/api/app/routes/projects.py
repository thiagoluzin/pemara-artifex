from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import UUID4

from app.routes.local_access import WorkspaceJSONRoute
from app.workspace.contracts import (
    BackupReceipt,
    ChangeReceipt,
    ChildPatch,
    EpisodeCreate,
    HistoryPage,
    Project,
    ProjectCreate,
    ProjectDeletion,
    ProjectDeletionReceipt,
    ProjectDetail,
    ProjectPage,
    ProjectPatch,
    SceneCreate,
    ScenePatch,
    TakeCreate,
    TakePatch,
    VersionedMutation,
)
from app.workspace.errors import WorkspaceError

router = APIRouter(
    prefix="/projects", tags=["projects"], route_class=WorkspaceJSONRoute
)


@router.get("")
def list_projects(
    request: Request,
    search: Annotated[str, Query(max_length=160)] = "",
    status: Literal["active", "archived", "all"] = "active",
    cursor: Annotated[str | None, Query(max_length=140)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ProjectPage:
    return request.app.state.projects.list(search, status, cursor, limit)


@router.post("", status_code=201)
def create_project(request: Request, payload: ProjectCreate) -> Project:
    return request.app.state.projects.create(payload)


@router.get("/{project_id}")
def get_project(request: Request, project_id: UUID4) -> ProjectDetail:
    return request.app.state.projects.get(str(project_id))


@router.patch("/{project_id}")
async def patch_project(
    request: Request, project_id: UUID4, payload: ProjectPatch
) -> ChangeReceipt:
    if payload.archived is None:
        return await run_in_threadpool(request.app.state.projects.patch, str(project_id), payload)
    return await _storage_operation(request, request.app.state.project_storage.patch, project_id, payload)


@router.post("/{project_id}/delete")
async def delete_project(
    request: Request, project_id: UUID4, payload: ProjectDeletion
) -> ProjectDeletionReceipt:
    return await _storage_operation(request, request.app.state.project_storage.delete, project_id, payload)


async def _storage_operation(request: Request, operation, project_id: UUID4, payload):
    # Backups e arquivamentos usam os mesmos originais. A cópia libera a API para leituras.
    slot: asyncio.Semaphore = request.app.state.backup_slot
    if slot.locked():
        raise WorkspaceError(429, "PROJECT_STORAGE_BUSY", "Aguarde a cópia ou a operação de armazenamento em andamento.")
    async with slot:
        return await run_in_threadpool(operation, str(project_id), payload)


@router.get("/{project_id}/scene-lighting")
def scene_lighting(request: Request, project_id: UUID4):
    from app.generation import lighting_project
    request.app.state.projects.get(str(project_id))
    return {"profile": lighting_project.light.read_profile(lighting_project.folder(request.app.state.assets, project_id))}


@router.post("/{project_id}/scene-lighting")
def choose_scene_lighting(request: Request, project_id: UUID4, payload: dict):
    from app.generation import lighting_project
    from app.persistence.workspace_queries import require_active, require_project
    assets = request.app.state.assets
    with assets.database.transaction() as conn:
        require_active(require_project(conn, str(project_id)))
    if not isinstance(payload.get("assetId"), str):
        raise WorkspaceError(422, "LIGHTING_MASTER_INVALID", "Escolha uma imagem da biblioteca.")
    try:
        return lighting_project.save(assets, project_id, payload)
    except ValueError as exc:
        raise WorkspaceError(422, "LIGHTING_MASTER_INVALID", str(exc)) from exc


@router.get("/{project_id}/history")
def project_history(
    request: Request,
    project_id: UUID4,
    beforeRevision: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> HistoryPage:
    return request.app.state.projects.history(str(project_id), beforeRevision, limit)


@router.post("/{project_id}/episodes", status_code=201)
def create_episode(
    request: Request, project_id: UUID4, payload: EpisodeCreate
) -> ChangeReceipt:
    return request.app.state.projects.add_episode(str(project_id), payload)


@router.patch("/{project_id}/episodes/{episode_id}")
def patch_episode(
    request: Request, project_id: UUID4, episode_id: UUID4, payload: ChildPatch
) -> ChangeReceipt:
    return request.app.state.projects.patch_child(
        str(project_id), "episodes", str(episode_id), payload
    )


@router.post("/{project_id}/scenes", status_code=201)
def create_scene(
    request: Request, project_id: UUID4, payload: SceneCreate
) -> ChangeReceipt:
    return request.app.state.projects.add_scene(str(project_id), payload)


@router.patch("/{project_id}/scenes/{scene_id}")
def patch_scene(
    request: Request, project_id: UUID4, scene_id: UUID4, payload: ScenePatch
) -> ChangeReceipt:
    return request.app.state.projects.patch_child(
        str(project_id), "scenes", str(scene_id), payload
    )


@router.post("/{project_id}/scenes/{scene_id}/takes", status_code=201)
def create_take(
    request: Request, project_id: UUID4, scene_id: UUID4, payload: TakeCreate
) -> ChangeReceipt:
    return request.app.state.projects.add_take(str(project_id), str(scene_id), payload)


@router.patch("/{project_id}/takes/{take_id}")
def patch_take(
    request: Request, project_id: UUID4, take_id: UUID4, payload: TakePatch
) -> ChangeReceipt:
    return request.app.state.projects.patch_child(
        str(project_id), "takes", str(take_id), payload
    )


@router.post("/{project_id}/backups", status_code=201)
async def create_backup(
    request: Request, project_id: UUID4, payload: VersionedMutation
) -> BackupReceipt:
    slot: asyncio.Semaphore = request.app.state.backup_slot
    if slot.locked():
        raise WorkspaceError(
            429,
            "BACKUP_BUSY",
            "Aguarde a cópia em andamento terminar e tente novamente.",
        )
    async with slot:
        return await run_in_threadpool(
            request.app.state.backups.create, str(project_id), payload
        )


@router.get("/{project_id}/backups/{backup_id}/manifest", response_class=FileResponse)
def get_backup_manifest(
    request: Request, project_id: UUID4, backup_id: UUID4
) -> FileResponse:
    path = request.app.state.backups.manifest(str(project_id), str(backup_id))
    return FileResponse(
        path,
        media_type="application/json",
        filename="manifest.json",
        headers={"X-Content-Type-Options": "nosniff"},
    )
