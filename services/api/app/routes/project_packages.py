from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import anyio
from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import UUID4
from starlette.background import BackgroundTask

from app.persistence.project_packages import MAX_PACKAGE
from app.routes.local_access import WorkspaceRoute
from app.workspace.errors import WorkspaceError

router = APIRouter(prefix="/projects", tags=["projects"], route_class=WorkspaceRoute)


def _staging(request: Request) -> TemporaryDirectory:
    store = request.app.state.project_packages.files.path("staging/project-packages")
    store.mkdir(parents=True, exist_ok=True)
    return TemporaryDirectory(dir=store)


def _slot(request: Request):
    slot = request.app.state.backup_slot
    if slot.locked():
        raise WorkspaceError(
            429,
            "PROJECT_STORAGE_BUSY",
            "Aguarde a operação de armazenamento em andamento.",
        )
    return slot


@router.get("/{project_id}/package", response_class=FileResponse)
async def download(request: Request, project_id: UUID4) -> FileResponse:
    async with _slot(request):
        stage = _staging(request)
        path = Path(stage.name) / "projeto.zip"
        try:
            await run_in_threadpool(
                request.app.state.project_packages.build, str(project_id), path
            )
        except BaseException:
            stage.cleanup()
            raise
    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"ARTIFEX-{project_id}.zip",
        background=BackgroundTask(stage.cleanup),
    )


@router.post("/package/restore", status_code=201)
async def restore(request: Request) -> dict:
    if request.headers.get("content-type") != "application/zip":
        raise WorkspaceError(
            415, "PROJECT_PACKAGE_REQUIRED", "Selecione um ZIP de projeto do ARTIFEX."
        )
    declared = request.headers.get("content-length")
    if declared is not None and (
        len(declared) > 20 or not declared.isascii() or not declared.isdecimal()
    ):
        raise WorkspaceError(
            422, "TRANSFER_SIZE_INVALID", "O tamanho informado para o ZIP é inválido."
        )
    length = int(declared) if declared is not None else None
    if length == 0:
        raise WorkspaceError(422, "TRANSFER_SIZE_INVALID", "O ZIP está vazio.")
    if length is not None and length > MAX_PACKAGE:
        raise WorkspaceError(413, "PROJECT_PACKAGE_TOO_LARGE", "O ZIP excede 32 GiB.")
    async with _slot(request):
        with _staging(request) as directory:
            folder = Path(directory)
            original = folder / "upload.zip"
            size = 0
            if (
                length is not None
                and (await run_in_threadpool(shutil.disk_usage, folder)).free < length
            ):
                raise WorkspaceError(
                    507,
                    "STORAGE_SPACE_LOW",
                    "Libere espaço na unidade de dados e tente novamente.",
                )
            try:
                async with (
                    asyncio.timeout(120),
                    await anyio.open_file(original, "wb") as output,
                ):
                    async for chunk in request.stream():
                        size += len(chunk)
                        if size > MAX_PACKAGE:
                            raise WorkspaceError(
                                413, "PROJECT_PACKAGE_TOO_LARGE", "O ZIP excede 32 GiB."
                            )
                        await output.write(chunk)
            except TimeoutError as exc:
                raise WorkspaceError(
                    408, "UPLOAD_TIMEOUT", "O tempo de transferência do ZIP expirou."
                ) from exc
            return await run_in_threadpool(
                request.app.state.project_packages.restore, original, folder
            )
