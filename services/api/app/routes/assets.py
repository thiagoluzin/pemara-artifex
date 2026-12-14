from __future__ import annotations

import asyncio
import hashlib
import os
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import UUID4, BaseModel, ConfigDict, Field

from app.persistence.asset_derivations import copy_from_gallery, extract_frame

from app.persistence.assets import MAX_UPLOAD_BYTES
from app.routes.local_access import WorkspaceJSONRoute, WorkspaceRoute
from app.workspace.contracts import (
    Asset,
    AssetDeletion,
    AssetDeletionReceipt,
    AssetKind,
    AssetPage,
    AssetPatch,
)
from app.workspace.errors import WorkspaceError
from app.workspace.media import upload_type

router = APIRouter(prefix="/assets", tags=["assets"], route_class=WorkspaceRoute)
MEDIA_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; sandbox",
}


@router.get("")
def list_assets(
    request: Request,
    projectId: UUID4 | None = None,
    kind: AssetKind | None = None,
    status: Literal["active", "archived", "all"] = "active",
    cursor: Annotated[str | None, Query(max_length=140)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AssetPage:
    from app.persistence.projects import QUICK_COLLECTION
    if str(projectId) == QUICK_COLLECTION:
        from app.persistence.projects import ensure_quick_collection
        ensure_quick_collection(request.app.state.generation.database)
    return request.app.state.assets.list(
        str(projectId) if projectId else None, kind, cursor, limit, status=status
    )


@router.post(
    "",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/octet-stream": {
                    "schema": {"type": "string", "format": "binary"},
                }
            },
        }
    },
)
async def upload_asset(
    request: Request,
    projectId: UUID4,
    requestId: UUID4,
    filename: Annotated[str, Query(min_length=1, max_length=160)],
) -> Asset:
    name, media = upload_type(filename, request.headers.get("content-type", ""))
    if request.headers.get("content-encoding") not in (None, "identity"):
        raise WorkspaceError(
            415, "TRANSFER_ENCODING_UNSUPPORTED", "Envie o arquivo no formato original."
        )
    try:
        size_header = request.headers.get("content-length")
        length = int(size_header) if size_header is not None else None
    except ValueError as exc:
        raise WorkspaceError(
            422,
            "TRANSFER_SIZE_INVALID",
            "O tamanho informado para este arquivo é inválido.",
        ) from exc
    if length is not None and (length < 1 or length > MAX_UPLOAD_BYTES):
        raise _upload_size_error(length)
    slots = request.app.state.upload_slots
    if slots.locked():
        raise WorkspaceError(
            429, "UPLOAD_BUSY", "Aguarde uma importação terminar e tente novamente."
        )
    async with slots:
        from app.persistence.projects import QUICK_COLLECTION, ensure_quick_collection
        if str(projectId) == QUICK_COLLECTION:
            await run_in_threadpool(ensure_quick_collection, request.app.state.generation.database)
        assets = request.app.state.assets
        stage = await run_in_threadpool(
            assets.stage, str(projectId), name, media, length
        )
        try:
            size = 0
            digest = hashlib.sha256()
            try:
                async with (
                    asyncio.timeout(120),
                    await anyio.open_file(stage.source, "xb") as output,
                ):
                    async for chunk in request.stream():
                        size += len(chunk)
                        if size > MAX_UPLOAD_BYTES:
                            raise _upload_size_error(size)
                        digest.update(chunk)
                        await output.write(chunk)
                    await output.flush()
                    await run_in_threadpool(os.fsync, output.wrapped.fileno())
            except TimeoutError as exc:
                raise WorkspaceError(
                    408,
                    "UPLOAD_TIMEOUT",
                    "O tempo de transferência expirou. Tente importar o arquivo novamente.",
                ) from exc
            if size == 0:
                raise _upload_size_error(size)
            return await run_in_threadpool(
                assets.register,
                str(projectId),
                str(requestId),
                stage,
                digest.hexdigest(),
                size,
            )
        finally:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(stage.cleanup)


derived = APIRouter(route_class=WorkspaceJSONRoute)


class CopyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projectId: UUID4
    requestId: UUID4


class FrameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requestId: UUID4
    frame: Annotated[int, Field(ge=0, le=10_000_000, strict=True)] | Literal["last"]


@derived.patch("/{asset_id}")
def patch_asset(request: Request, asset_id: UUID4, body: AssetPatch) -> Asset:
    return request.app.state.assets.patch(str(asset_id), body)


@derived.post("/{asset_id}/delete")
async def delete_asset(
    request: Request, asset_id: UUID4, body: AssetDeletion
) -> AssetDeletionReceipt:
    slot: asyncio.Semaphore = request.app.state.backup_slot
    if slot.locked():
        raise WorkspaceError(
            429,
            "PROJECT_STORAGE_BUSY",
            "Aguarde a cópia ou a operação de armazenamento em andamento.",
        )
    async with slot:
        return await run_in_threadpool(
            request.app.state.assets.delete, str(asset_id), body
        )


@derived.post("/{asset_id}/copy-to-project", status_code=201)
def copy_asset(request: Request, asset_id: UUID4, body: CopyRequest) -> Asset:
    return copy_from_gallery(request.app.state.assets, str(asset_id), str(body.projectId), str(body.requestId))


@derived.post("/{asset_id}/frames", status_code=201)
def save_frame(request: Request, asset_id: UUID4, body: FrameRequest) -> Asset:
    return extract_frame(request.app.state.assets, str(asset_id), body.frame, str(body.requestId))


@derived.post("/{asset_id}/motion-review")
async def motion_review(request: Request, asset_id: UUID4):
    from app.generation.motion_review import review

    slots = request.app.state.analysis_slots
    if slots.locked():
        raise WorkspaceError(
            429,
            "UPLOAD_BUSY",
            "Aguarde a análise de movimento em andamento terminar.",
        )
    async with slots:
        return await run_in_threadpool(review, request.app.state.assets, str(asset_id))


@router.get("/{asset_id}/masks")
def list_masks(request: Request, asset_id: UUID4) -> list[Asset]:
    from app.generation.image_masks import masks_for
    return masks_for(request.app.state.assets, str(asset_id))


@router.get("/{asset_id}/masks/{mask_id}", response_class=FileResponse)
def mask_preview(request: Request, asset_id: UUID4, mask_id: UUID4) -> FileResponse:
    from app.generation.image_masks import resolve
    assets = request.app.state.assets
    project_id = assets.get(str(asset_id))["projectId"]
    resolve(assets, project_id, str(asset_id), str(mask_id))
    path, mime = assets.preview(str(mask_id))
    return FileResponse(path, media_type=mime, headers=MEDIA_HEADERS)


@router.post("/{asset_id}/masks", status_code=201)
async def upload_mask(request: Request, asset_id: UUID4, requestId: UUID4) -> Asset:
    from app.generation.image_masks import save_mask
    if request.headers.get("content-type", "").partition(";")[0] != "image/png":
        raise WorkspaceError(415, "MASK_INVALID", "Envie a seleção em PNG.")
    slots = request.app.state.upload_slots
    if slots.locked():
        raise WorkspaceError(429, "UPLOAD_BUSY", "Aguarde a importação atual.")
    async with slots:
        data = bytearray()
        try:
            async with asyncio.timeout(120):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > 48 * 1024**2:
                        raise WorkspaceError(413, "MASK_TOO_LARGE", "A máscara supera o limite de 48 MiB.")
                    data.extend(chunk)
        except TimeoutError as exc:
            raise WorkspaceError(408, "TRANSFER_TIMEOUT", "O envio da máscara expirou.") from exc
        return await run_in_threadpool(save_mask, request.app.state.assets, str(asset_id), str(requestId), data)


router.include_router(derived)


@router.get("/{asset_id}")
def get_asset(request: Request, asset_id: UUID4) -> Asset:
    return request.app.state.assets.get(str(asset_id))


@router.get("/{asset_id}/preview", response_class=FileResponse)
@router.head("/{asset_id}/preview", response_class=FileResponse)
def preview_asset(request: Request, asset_id: UUID4) -> FileResponse:
    path, mime = request.app.state.assets.preview(str(asset_id))
    return FileResponse(path, media_type=mime, headers=MEDIA_HEADERS)


@router.get("/{asset_id}/thumbnail", response_class=FileResponse)
@router.head("/{asset_id}/thumbnail", response_class=FileResponse)
def thumbnail_asset(request: Request, asset_id: UUID4) -> FileResponse:
    path, mime = request.app.state.assets.preview(str(asset_id), thumbnail=True)
    return FileResponse(path, media_type=mime, headers=MEDIA_HEADERS)


def _upload_size_error(size: int) -> WorkspaceError:
    if size > MAX_UPLOAD_BYTES:
        return WorkspaceError(
            413,
            "ASSET_TOO_LARGE",
            "O arquivo supera o limite de 256 MiB por importação.",
            maxBytes=MAX_UPLOAD_BYTES,
        )
    return WorkspaceError(
        422, "ASSET_EMPTY", "Selecione um arquivo com conteúdo para importar."
    )
