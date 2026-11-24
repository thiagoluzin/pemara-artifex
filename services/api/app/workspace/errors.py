from __future__ import annotations

from typing import Any


class WorkspaceError(Exception):
    def __init__(self, status: int, code: str, message: str, **details: Any):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
