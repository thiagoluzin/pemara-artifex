from __future__ import annotations

import stat
from pathlib import Path

from .errors import WorkspaceError


class DataFiles:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def path(self, relative: str) -> Path:
        parts = relative.split("/")
        if any(
            part in ("", ".", "..") or "\\" in part or ":" in part for part in parts
        ):
            raise self._invalid_path()
        current = self.root
        for part in parts:
            current = current / part
            try:
                details = current.lstat()
            except FileNotFoundError:
                continue
            if (
                stat.S_ISLNK(details.st_mode)
                or getattr(details, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                raise self._invalid_path()
        if not current.resolve().is_relative_to(self.root):
            raise self._invalid_path()
        return current

    @staticmethod
    def _invalid_path() -> WorkspaceError:
        return WorkspaceError(
            409,
            "STORAGE_PATH_INVALID",
            "O diretório de dados contém um caminho incompatível com o ARTIFEX.",
        )
