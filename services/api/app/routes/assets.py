from __future__ import annotations

import asyncio
import hashlib
import os
from typing import Annotated

import anyio
from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import UUID4

from app.persistence.assets import MAX_UPLOAD_BYTES
from app.routes.local_access import WorkspaceRoute
from app.workspace.contracts import Asset, AssetKind, AssetPage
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
    cursor: Annotated[str | None, Query(max_length=140)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AssetPage:
    return request.app.state.assets.list(
        str(projectId) if projectId else None, kind, cursor, limit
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
