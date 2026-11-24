from __future__ import annotations

import secrets
from threading import Lock

from app.persistence.database import Database
from app.persistence.workspace_queries import (
    fingerprint,
    require_active,
    require_project,
)
from app.workspace.errors import WorkspaceError

from .contracts import AuthorizationInput, GenerationRequest, JobInput
from .jobs import Jobs
from .registry import PROFILE, EngineRegistry, LoraIndex


class GenerationService:
    def __init__(self, database: Database, registry: EngineRegistry):
        self.database = database
        self.jobs = Jobs(database)
        self.registry = registry
        self.enabled = registry.client is not None
        self.loras = LoraIndex(registry.client.root if registry.client else None)
        self.mcp_token = secrets.token_urlsafe(32)
        self._lock = Lock()
        self._approval: GenerationRequest | None = None

    def availability(self) -> dict:
        manifest = self.registry.check()
        if manifest["status"] != "available":
            return {"status": "unavailable", "reason": manifest["reasons"][0]}
        if not self.jobs.worker_ready():
            return {"status": "unavailable", "reason": "GENERATION_WORKER_UNAVAILABLE"}
        return {
            "status": "available",
            "reason": "LOCAL_IMAGE_READY",
            "profile": PROFILE,
        }

    def prepare(self, request: GenerationRequest) -> None:
        self.registry.select(request)
        if not self.jobs.worker_ready():
            raise WorkspaceError(
                409,
                "GENERATION_WORKER_UNAVAILABLE",
                "O worker local de geração está indisponível.",
            )
        with self.database.transaction() as conn:
            require_active(require_project(conn, str(request.projectId)))

    def activate(self, request: GenerationRequest) -> None:
        with self._lock:
            self._approval = request

    def close(self, request_id: str) -> None:
        with self._lock:
            if self._approval and str(self._approval.requestId) == request_id:
                self._approval = None

    def job_id_for(self, request: GenerationRequest) -> str | None:
        import json

        digest = fingerprint(
            "generation", str(request.projectId), request.model_dump(mode="json")
        )
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT id,request_json FROM jobs WHERE request_id=?",
                (str(request.requestId),),
            ).fetchone()
            return (
                row["id"]
                if row and json.loads(row["request_json"]).get("fingerprint") == digest
                else None
            )

    def tool(self, name: str, arguments: AuthorizationInput | JobInput | None) -> dict:
        if name == "artifex_list_engines":
            return {"items": [self.registry.check()]}
        if name == "artifex_list_profiles":
            return {"items": [PROFILE] if self.enabled else []}
        with self._lock:
            request = self._approval
            if (
                arguments is None
                or request is None
                or arguments.authorizationId != request.requestId
            ):
                raise WorkspaceError(
                    403,
                    "GENERATION_APPROVAL_REQUIRED",
                    "Aguardando autorização explícita do usuário no ARTIFEX.",
                )
            if name == "artifex_get_project":
                with self.database.transaction() as conn:
                    project = require_project(conn, str(request.projectId))
                    return {
                        "projectId": project["id"],
                        "name": project["name"],
                        "archived": bool(project["archived_at"]),
                    }
            if name == "artifex_create_generation_request":
                existing = self.job_id_for(request)
                return (
                    self.jobs.get(existing)
                    if existing
                    else self.jobs.submit(request, self.registry.select(request))
                )
            if name == "artifex_get_job_status" and isinstance(arguments, JobInput):
                job = self.jobs.for_request(str(request.requestId))
                if (
                    job
                    and job["jobId"] == str(arguments.jobId)
                    and job["projectId"] == str(request.projectId)
                ):
                    return job
                raise WorkspaceError(
                    404,
                    "JOB_NOT_FOUND",
                    "A geração consultada não pertence a esta autorização.",
                )
        raise WorkspaceError(404, "TOOL_UNKNOWN", "Ferramenta indisponível nesta fase.")
