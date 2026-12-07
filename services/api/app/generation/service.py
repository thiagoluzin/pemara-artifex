from __future__ import annotations

import secrets
import shutil
from threading import Lock

from app.persistence.assets import Assets
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    audit,
    fingerprint,
    require_active,
    require_project,
)
from app.timeline.contracts import QueueBackgroundRepair
from app.timeline.store import (
    _clip,
    require_timeline,
    require_timeline_revision,
    snapshot,
)
from app.workspace.errors import WorkspaceError

from . import lighting_project
from .cinema_inputs import resolve_assets
from .cinema_profile import (
    GUIDED_PROFILE,
    GUIDED_SELECTION,
    PROFILE as CINEMA_PROFILE,
    SELECTION as CINEMA_SELECTION,
    CinemaRegistry,
)
from .contracts import (
    BACKGROUND_ENGINE_ID,
    BACKGROUND_PROFILE_ID,
    AuthorizationInput,
    BackgroundRepair,
    CinemaRequest,
    ConversionRequest,
    FoleyRequest,
    JobInput,
    LocalGeneration,
    MusicRequest,
    TextVideoRequest,
    NarrationRequest,
    generation_payload,
)
from .jobs import Jobs, require_camera_plan_source
from . import image_expansion, image_masks, quick_video, visual_refs
from app.persistence.projects import QUICK_COLLECTION, ensure_quick_collection
from .owner_retirement import require_allowed
from .registry import FIX, PROFILE, PROFILES, QWEN, EngineRegistry, LoraIndex
from .music import MusicRegistry, ACE, ACE_PROFILE, PROFILE as MUSIC_PROFILE
from .sonus_foley import PROFILE as FOLEY_PROFILE, FoleyRegistry, foley_video_source
from .sonus_profile import PROFILE as SONUS_PROFILE, SonusRegistry
from .sonus_references import require_voice_reference
from .sonus_seedvc import PROFILE as SEEDVC_PROFILE, SeedVCRegistry, conversion_source


class GenerationService:
    def __init__(
        self,
        database: Database,
        registry: EngineRegistry,
        cinema: CinemaRegistry | None = None,
        *,
        sonus: SonusRegistry | None = None,
        seedvc: SeedVCRegistry | None = None,
        foley: FoleyRegistry | None = None,
    ):
        self.database = database
        self.jobs = Jobs(database)
        self.registry = registry
        self.music = MusicRegistry(registry.client)
        self.qwen = EngineRegistry(registry.client, QWEN)
        self.image_registries = {registry.engine: registry, QWEN: self.qwen, **{e: EngineRegistry(registry.client, e) for e in (FIX,)}}
        self.cinema = cinema or CinemaRegistry(None)
        self.enabled = registry.client is not None or self.cinema.client is not None
        self.sonus = sonus or SonusRegistry()
        self.seedvc = seedvc or SeedVCRegistry()
        self.foley = foley or FoleyRegistry()
        self.mcp_enabled = self.enabled or self.sonus.configured or self.seedvc.configured or self.foley.configured
        self.loras = LoraIndex(registry.client.root if registry.client else None)
        self.mcp_token = secrets.token_urlsafe(32)
        self._lock = Lock()
        self._approval: LocalGeneration | None = None

    def availability(self) -> dict:
        engines = [registry.check() for registry in self.image_registries.values()]
        ready = self.jobs.worker_ready()
        profiles = [
            p
            for p in PROFILES.values()
            if ready
            and any(
                e["id"] == p["engineId"] and e["status"] == "available" for e in engines
            )
        ]
        default = next(
            (p for p in profiles if p["id"] == PROFILE["id"]),
            next(iter(profiles), None),
        )
        return {
            "status": "available" if default else "unavailable",
            "reason": "LOCAL_IMAGE_READY"
            if default
            else (
                "GENERATION_WORKER_UNAVAILABLE"
                if not ready
                else engines[0]["reasons"][0]
            ),
            "profiles": profiles,
            "imageEngines": [
                {
                    "id": e["id"],
                    "name": e["displayName"], "maxReferences": e["capabilities"]["maxReferences"], "reasons": e["reasons"],
                    "supportsExpansion": e["capabilities"]["supportsExpansion"],
                    "available": ready and e["status"] == "available",
                }
                for e in engines
            ],
            **({"profile": default} if default else {}),
        }

    def quick_video_status(self) -> tuple[str, list[str]]:
        return "removed", ["MODEL_REMOVED_BY_OWNER"]

    def cinema_availability(self) -> dict:
        manifest = self.cinema.check()
        configured = self.cinema.client is not None and self.jobs.worker_ready()
        available = configured and manifest["status"] == "available"
        return {
            "configured": configured,
            "status": "available" if available else "unavailable",
            "reason": (
                "LOCAL_VIDEO_READY"
                if available
                else manifest["reasons"][0]
                if manifest["reasons"]
                else "GENERATION_WORKER_UNAVAILABLE"
            ),
            **({"profile": CINEMA_PROFILE} if configured else {}),
            **(
                {"guideReady": self.cinema.check(guided=True)["status"] == "available"}
                if configured
                else {}
            ),
        }

    def _select(self, request: LocalGeneration) -> dict:
        if isinstance(request, TextVideoRequest):
            require_allowed(profile=request.profileId)
            visual_refs.resolve(Assets(self.database), request.projectId, request.referenceAssetIds)
            if request.blockingGuideAssetId:
                visual_refs.motion_guide(Assets(self.database), request.projectId, request.blockingGuideAssetId, request.orientation)
            status, reasons = self.cinema.native_status(
                request.profileId, request.clipMode, request.cameraProfile,
                reference_count=len(request.referenceAssetIds),
            )
            if "VIDEO_REFERENCE_COUNT_UNAVAILABLE" in reasons:
                raise WorkspaceError(409, "VIDEO_REFERENCE_COUNT_UNAVAILABLE",
                                     "Esta quantidade de referências está indisponível no motor selecionado.")
            if status != "available":
                raise WorkspaceError(409, "VIDEO_ENGINE_UNAVAILABLE", "O motor ou modo selecionado está indisponível.")
            return {**lighting_project.snapshot(Assets(self.database), request.projectId, request.model_dump(mode="json")), "profileId": request.profileId, "engineId": quick_video.VARIANTS[request.profileId][0], "selectionReason":"Motor e perfil selecionados no Cinema."}
        if isinstance(request, MusicRequest):
            return self.music.select(request)
        if isinstance(request, ConversionRequest):
            return self.seedvc.select(request)
        if isinstance(request, FoleyRequest):
            return self.foley.select(request)
        if isinstance(request, NarrationRequest):
            return self.sonus.select(request)
        if not isinstance(request, CinemaRequest):
            require_allowed(profile=request.profileId, engine=getattr(request.engineSelection, "engineId", ""))
            engine = PROFILES.get(request.profileId, {}).get("engineId")
            visual_refs.resolve(Assets(self.database), request.projectId, request.referenceAssetIds)
            if request.maskAssetId:
                image_masks.resolve(Assets(self.database), request.projectId, request.referenceAssetIds[0], request.maskAssetId)
            if request.expansion:
                image_expansion.source_for(Assets(self.database), request.projectId, request.referenceAssetIds[0], request.expansion.model_dump())
            return self.image_registries.get(engine, self.registry).select(request)
        if self.cinema.client is None:
            raise WorkspaceError(
                409,
                "VIDEO_RUNTIME_NOT_CONFIGURED",
                "Configure a fila local de vídeo do ARTIFEX.",
            )
        resolve_assets(Assets(self.database), request)
        return {**(GUIDED_SELECTION if request.guide else CINEMA_SELECTION), **lighting_project.snapshot(Assets(self.database), request.projectId, request.model_dump(mode="json"))}

    def prepare(self, request: LocalGeneration) -> None:
        self._select(request)
        if str(request.projectId) == QUICK_COLLECTION:
            ensure_quick_collection(self.database)
        if not self.jobs.worker_ready():
            raise WorkspaceError(
                409,
                "GENERATION_WORKER_UNAVAILABLE",
                "O worker local de geração está indisponível.",
            )
        with self.database.transaction() as conn:
            require_active(require_project(conn, str(request.projectId)))
            require_camera_plan_source(conn, request)
            self._check_voice_scope(conn, request)
            if isinstance(request, ConversionRequest):
                source = conversion_source(conn, Assets(self.database), str(request.projectId), str(request.sourceAssetId))
                if request.audioTrack not in {track["index"] for track in source.media["tracks"]}:
                    raise WorkspaceError(422, "VOICE_TRACK_INVALID", "Escolha uma faixa de áudio desta mídia.")
            elif isinstance(request, FoleyRequest) and request.sourceAssetId:
                foley_video_source(conn, Assets(self.database), str(request.projectId), str(request.sourceAssetId))

    def _check_voice_scope(self, conn, request: LocalGeneration) -> None:
        if isinstance(request, (NarrationRequest, ConversionRequest)) and request.voiceProfileId:
            require_voice_reference(conn, Assets(self.database), str(request.projectId), str(request.voiceProfileId), conversion=isinstance(request, ConversionRequest))

    def background_ready(self) -> bool:
        return bool(
            shutil.which("ffmpeg")
            and shutil.which("ffprobe")
            and self.jobs.worker_ready()
        )

    def queue_background_repair(
        self, project_id: str, payload: QueueBackgroundRepair
    ) -> dict:
        with self.database.transaction() as conn:
            timeline = require_timeline(conn, project_id)
            require_timeline_revision(timeline, payload.expectedRevision)
            state = snapshot(conn, timeline)
            source = _clip(
                {clip["id"]: clip for clip in state["clips"]}, str(payload.clipId)
            )
        request = CinemaRequest(
            requestId=payload.requestId,
            projectId=project_id,
            firstFrameAssetId=payload.firstFrameAssetId,
            lastFrameAssetId=payload.lastFrameAssetId,
            candidateAssetId=source["assetId"],
            contentKind=payload.contentKind,
            automaticRetakes=0,
            pacing="preserve_holds",
            prompt="Correção de luz do fundo na área marcada pelo usuário.",
            backgroundRepair=BackgroundRepair(
                timelineId=timeline["id"], clipId=payload.clipId, area=payload.area
            ),
        )
        if existing := self.job_id_for(request):
            return self.jobs.get(existing)
        if not self.background_ready():
            raise WorkspaceError(
                503,
                "BACKGROUND_WORKER_UNAVAILABLE",
                "Aguarde o worker local de correção e as ferramentas de vídeo.",
            )
        resolve_assets(Assets(self.database), request)
        return self.jobs.submit(
            request,
            {
                "engineId": BACKGROUND_ENGINE_ID,
                "profileId": BACKGROUND_PROFILE_ID,
                "selectionReason": "Composição localizada sobre o clipe existente.",
            },
        )

    def activate(self, request: LocalGeneration) -> None:
        with self._lock:
            self._approval = request

    def close(self, request_id: str) -> None:
        with self._lock:
            if self._approval and str(self._approval.requestId) == request_id:
                self._approval = None

    def job_id_for(self, request: LocalGeneration) -> str | None:
        import json

        digest = fingerprint(
            "generation", str(request.projectId), generation_payload(request)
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
            return {
                "items": [
                    *(registry.check() for registry in self.image_registries.values()),
                    self.cinema.check(),
                    *(quick_video.manifest(self.cinema, profile) for profile in quick_video.ACTIVE_VARIANTS),
                    self.sonus.check(),
                    self.seedvc.check(),
                    self.foley.check(),
                    self.music.check(),
                    self.music.check(ACE),
                ]
            }
        if name == "artifex_list_profiles":
            profiles = list(PROFILES.values()) if self.registry.client else []
            if self.cinema.client:
                profiles.append(CINEMA_PROFILE)
                profiles.extend(quick_video.descriptions())
                if self.cinema.check(guided=True)["status"] == "available":
                    profiles.append(GUIDED_PROFILE)
            if self.sonus.check()["status"] == "available":
                profiles.append(SONUS_PROFILE)
            if self.seedvc.check()["status"] == "available":
                profiles.append(SEEDVC_PROFILE)
            if self.foley.check()["status"] == "available":
                profiles.append(FOLEY_PROFILE)
            if self.music.check()["status"] == "available":
                profiles.append(MUSIC_PROFILE)
            if self.music.check(ACE)["status"] == "available":
                profiles.append(ACE_PROFILE)
            return {"items": profiles}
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
            if name == "artifex_create_generation_request":
                existing = self.job_id_for(request)
                if existing:
                    return self.jobs.get(existing)
                selection = self._select(request)
                with self.database.transaction(write=True) as conn:
                    self._check_voice_scope(conn, request)
                    job = self.jobs.submit_locked(conn, request, selection)
                    audit(conn, str(request.projectId), "codex.generation_requested", None, job["jobId"],
                          {"tool": name, "authorizationId": str(request.requestId)}, utc_now())
                    return job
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
