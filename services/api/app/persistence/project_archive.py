from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path, PurePosixPath
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile

from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles

from .database import utc_now

CATALOG = "catalogo.json"
MANIFEST = "manifesto.json"
MAX_ARCHIVE_BYTES = 32 * 1024**3
MAX_METADATA_BYTES = 32 * 1024**2


def archive_volume_label(target: Path) -> str:
    """Deriva um rótulo legível do volume configurado para o arquivo morto."""
    return target.drive or target.name or str(target)


def _invalid_archive(target: Path | None = None) -> WorkspaceError:
    label = archive_volume_label(target) if target else "G:"
    return WorkspaceError(
        409,
        "PROJECT_ARCHIVE_INVALID",
        f"O pacote do projeto no {label} está ausente, incompleto ou com arquivos alterados.",
    )


def read_bounded_zip_entry(package: ZipFile, name: str, limit: int) -> bytes:
    info = package.getinfo(name)
    if info.file_size > limit:
        raise ValueError("Entrada ZIP excede o limite permitido.")
    chunks = bytearray()
    with package.open(info) as source:
        while chunk := source.read(min(1024 * 1024, limit + 1 - len(chunks))):
            chunks.extend(chunk)
            if len(chunks) > limit:
                raise ValueError("Descompressão ZIP excede o limite permitido.")
    return bytes(chunks)


def _pump(
    source: BinaryIO,
    target: BinaryIO | None = None,
    *,
    limit: int = MAX_ARCHIVE_BYTES,
) -> dict:
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(1024 * 1024):
        size += len(chunk)
        if size > limit:
            raise ValueError("Descompressão ZIP excede o limite esperado.")
        digest.update(chunk)
        if target is not None:
            target.write(chunk)
    return {"sha256": digest.hexdigest(), "bytes": size}


def _tree(files: DataFiles, relative: str):
    path = files.path(relative)
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return
    if stat.S_ISREG(mode):
        yield relative, path
    elif stat.S_ISDIR(mode):
        for child in sorted(path.iterdir()):
            yield from _tree(files, f"{relative}/{child.name}")
    else:
        raise DataFiles._invalid_path()


def _remove(files: DataFiles, relative: str) -> None:
    path = files.path(relative)
    # Verifica todos os componentes, inclusive links e junções no interior.
    for _ in _tree(files, relative):
        pass
    if path.is_dir():
        shutil.rmtree(files.path(relative))
    else:
        path.unlink(missing_ok=True)


class ProjectArchive:
    def __init__(self, workspace: DataFiles, target: Path, engine: Path | None):
        self.target = target
        self.volumes = {"workspace": workspace}
        if engine is not None:
            self.volumes["engine"] = DataFiles(engine)

    def location(self, project_id: str, *, create: bool = False) -> Path:
        label = archive_volume_label(self.target)
        if not self.target.is_absolute() or self.target == Path(self.target.anchor):
            raise WorkspaceError(
                503, "PROJECT_ARCHIVE_OFFLINE", f"O disco {label} não está acessível."
            )
        drive = Path(self.target.anchor)
        if not drive.is_dir():
            raise WorkspaceError(
                503, "PROJECT_ARCHIVE_OFFLINE", f"O disco {label} não está acessível."
            )
        path = DataFiles(drive).path(
            "/".join((*self.target.parts[1:], f"{project_id}.zip"))
        )
        if any(
            path.is_relative_to(files.root) or files.root.is_relative_to(path.parent)
            for files in self.volumes.values()
        ):
            raise WorkspaceError(
                409,
                "PROJECT_ARCHIVE_LOCATION_INVALID",
                "A pasta de arquivamento precisa ficar fora dos dados ativos.",
            )
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def files(self, roots: dict[str, set[str]]) -> dict[str, Path]:
        return {
            f"{scope}/{relative}": path
            for scope, files in self.volumes.items()
            for root in sorted(roots[scope])
            for relative, path in _tree(files, root)
        }

    def remove_live(self, roots: dict[str, set[str]]) -> None:
        for scope, files in self.volumes.items():
            for relative in sorted(roots[scope]):
                _remove(files, relative)

    def create(
        self,
        destination: Path,
        project_id: str,
        archive_id: str,
        revision: int,
        records: dict,
        roots: dict[str, set[str]],
        expected_assets: dict[str, dict],
    ) -> None:
        source = self.files(roots)
        if not expected_assets.keys() <= source.keys():
            raise WorkspaceError(
                409,
                "PROJECT_ARCHIVE_SOURCE_MISSING",
                "Falta uma mídia registrada do projeto. O arquivamento foi interrompido.",
            )
        catalog = json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
        required = sum(item.stat().st_size for item in source.values()) + len(catalog)
        if shutil.disk_usage(destination.parent).free < required + 1024 * (
            len(source) + 16
        ):
            raise WorkspaceError(
                507,
                "PROJECT_ARCHIVE_SPACE_LOW",
                f"Não há espaço no {archive_volume_label(self.target)} para arquivar este projeto.",
            )
        partial = DataFiles(destination.parent).path(f".{project_id}.{archive_id}.part")
        partial.unlink(missing_ok=True)
        try:
            members = {}
            with ZipFile(partial, "x") as package:
                for name, path in source.items():
                    before = path.stat()
                    with (
                        path.open("rb") as original,
                        package.open(name, "w", force_zip64=True) as copy,
                    ):
                        members[name] = _pump(original, copy)
                    after = path.stat()
                    if (before.st_size, before.st_mtime_ns) != (
                        after.st_size,
                        after.st_mtime_ns,
                    ):
                        raise WorkspaceError(
                            409,
                            "PROJECT_ARCHIVE_SOURCE_CHANGED",
                            "Um arquivo mudou durante a cópia do projeto.",
                        )
                    members[name]["modifiedAtNs"] = before.st_mtime_ns
                if any(
                    _contents(members[name]) != expected
                    for name, expected in expected_assets.items()
                ):
                    raise WorkspaceError(
                        409,
                        "PROJECT_ARCHIVE_SOURCE_CHANGED",
                        "O conteúdo de uma mídia diverge do registro do projeto.",
                    )
                package.writestr(CATALOG, catalog)
                package.writestr(
                    MANIFEST,
                    json.dumps(
                        {
                            "schemaVersion": 1,
                            "projectId": project_id,
                            "archiveId": archive_id,
                            "revision": revision,
                            "createdAt": utc_now(),
                            "catalogSha256": hashlib.sha256(catalog).hexdigest(),
                            "files": members,
                        },
                        ensure_ascii=False,
                    ),
                )
            with partial.open("rb+") as stream:
                os.fsync(stream.fileno())
            self.verify(
                partial, project_id, archive_id, revision, roots, expected_assets
            )
            os.rename(partial, destination)
        finally:
            partial.unlink(missing_ok=True)

    def verify(
        self,
        path: Path,
        project_id: str,
        archive_id: str,
        revision: int | None,
        roots: dict[str, set[str]],
        expected_assets: dict[str, dict],
    ) -> dict[str, dict]:
        try:
            with ZipFile(path) as package:
                manifest = json.loads(
                    read_bounded_zip_entry(package, MANIFEST, MAX_METADATA_BYTES)
                )
                if not (
                    manifest["schemaVersion"] == 1
                    and manifest["projectId"] == project_id
                    and manifest["archiveId"] == archive_id
                    and (revision is None or manifest["revision"] == revision)
                ):
                    raise _invalid_archive(self.target)
                members = manifest["files"]
                names = {MANIFEST, CATALOG, *members}
                if names != set(package.namelist()) or len(names) != len(
                    package.infolist()
                ):
                    raise _invalid_archive(self.target)
                if any(
                    _contents(members.get(name, {})) != expected
                    for name, expected in expected_assets.items()
                ):
                    raise _invalid_archive(self.target)
                with package.open(CATALOG) as catalog:
                    if (
                        _pump(catalog, limit=MAX_METADATA_BYTES)["sha256"]
                        != manifest["catalogSha256"]
                    ):
                        raise _invalid_archive(self.target)
                total_bytes = 0
                for name, expected in members.items():
                    expected_bytes = expected.get("bytes")
                    if (
                        type(expected_bytes) is not int
                        or expected_bytes < 0
                        or total_bytes + expected_bytes > MAX_ARCHIVE_BYTES
                    ):
                        raise _invalid_archive(self.target)
                    total_bytes += expected_bytes
                    self.destination(name, roots)
                    with package.open(name) as source:
                        if type(expected["modifiedAtNs"]) is not int or _pump(
                            source, limit=expected_bytes
                        ) != _contents(expected):
                            raise _invalid_archive(self.target)
                return members
        except (
            BadZipFile,
            FileNotFoundError,
            KeyError,
            TypeError,
            AttributeError,
            ValueError,
        ) as exc:
            raise _invalid_archive(self.target) from exc

    def destination(self, name: str, roots: dict[str, set[str]]) -> Path:
        scope, _, relative = name.partition("/")
        allowed = roots.get(scope, set())
        if relative not in allowed and not any(
            str(parent) in allowed for parent in PurePosixPath(relative).parents
        ):
            raise _invalid_archive(self.target)
        if scope not in self.volumes:
            raise WorkspaceError(
                503,
                "PROJECT_ARCHIVE_RUNTIME_OFFLINE",
                "O armazenamento do motor usado por este projeto está indisponível.",
            )
        return self.volumes[scope].path(relative)

    def restore(
        self,
        path: Path,
        archive_id: str,
        roots: dict[str, set[str]],
        members: dict[str, dict],
    ) -> None:
        with ZipFile(path) as package:
            for name, expected in members.items():
                destination = self.destination(name, roots)
                if destination.exists():
                    with destination.open("rb") as stream:
                        if _pump(stream) == _contents(expected):
                            continue
                    raise WorkspaceError(
                        409,
                        "PROJECT_RESTORE_CONFLICT",
                        "Um arquivo ativo ocupa o destino da restauração.",
                    )
                scope, _, relative = name.partition("/")
                staged = self.volumes[scope].path(
                    f"staging/project-restore/{archive_id}/{relative}"
                )
                staged.parent.mkdir(parents=True, exist_ok=True)
                with package.open(name) as source, staged.open("wb") as copy:
                    if _pump(source, copy, limit=expected["bytes"]) != _contents(
                        expected
                    ):
                        raise _invalid_archive(self.target)
                    copy.flush()
                    os.fsync(copy.fileno())
                os.utime(
                    staged, ns=(expected["modifiedAtNs"], expected["modifiedAtNs"])
                )
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.rename(staged, destination)

    def clear_restore_staging(self, archive_id: str) -> None:
        for files in self.volumes.values():
            _remove(files, f"staging/project-restore/{archive_id}")


def _contents(member: dict) -> dict:
    return {key: member.get(key) for key in ("bytes", "sha256")}
