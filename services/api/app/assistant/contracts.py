from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    UUID4,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.generation.contracts import (
    AuthorizedCinema,
    AuthorizedTextVideo,
    TextVideoRequest,
    AuthorizedConversion,
    AuthorizedFoley,
    AuthorizedImage,
    AuthorizedMusic,
    MusicRequest,
    AuthorizedNarration,
    CinemaRequest,
    ConversionRequest,
    FoleyRequest,
    GenerationRequest,
    LocalGeneration,
    NarrationRequest,
)
from app.timeline.contracts import TimelineApproval
from .project_tools import DraftApproval

Module = Literal["cinema", "imago", "sonus", "music"]
TurnStatus = Literal[
    "pending", "running", "cancelling", "completed", "canceled", "failed"
]


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    durationSeconds: Annotated[int, Field(strict=True, ge=1, le=600)] | None = None
    format: Literal["16:9", "9:16", "1:1", "4:3"] | None = None
    style: Annotated[str, StringConstraints(min_length=1, max_length=120)] | None = None


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    conversationId: UUID4
    requestId: UUID4
    previousRequestId: UUID4 | None = None
    module: Module
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=24000)]
    preferences: Preferences = Field(default_factory=Preferences)
    generation: AuthorizedImage | None = None
    videoGeneration: AuthorizedCinema | AuthorizedTextVideo | None = None
    audioGeneration: AuthorizedNarration | AuthorizedConversion | AuthorizedFoley | AuthorizedMusic | None = None
    timelineEdit: TimelineApproval | None = None
    draftProposal: DraftApproval | None = None

    @property
    def project_id(self) -> UUID4 | None:
        scope = self.timelineEdit or self.draftProposal or self.generation or self.videoGeneration or self.audioGeneration
        return scope.projectId if scope else None

    def fingerprint_json(self) -> str:
        if isinstance(self.videoGeneration, AuthorizedTextVideo) and self.videoGeneration.cameraPlanSource is None:
            return self.model_dump_json(exclude={"videoGeneration": {"cameraPlanSource"}})
        return self.model_dump_json()

    @model_validator(mode="after")
    def check_context(self) -> TurnRequest:
        if self.draftProposal and (
            self.module != "cinema" or self.timelineEdit or self.generation or self.videoGeneration or self.audioGeneration
        ):
            raise ValueError("Um pedido de rascunho vale apenas para a proposta no Cinema.")
        if self.timelineEdit and (
            self.module != "cinema" or self.generation or self.videoGeneration
        ):
            raise ValueError("Um pedido de edição trata de uma revisão da montagem.")
        if self.module == "imago" and self.preferences.durationSeconds is not None:
            raise ValueError("Imago aceita preferências de imagem")
        if self.module in ("sonus", "music") and self.preferences.format is not None:
            raise ValueError("Sonus aceita preferências de áudio")
        if self.generation and (
            self.module != "imago"
            or self.preferences.format not in (None, self.generation.aspectRatio)
        ):
            raise ValueError(
                "A autorização de imagem precisa corresponder ao contexto Imago"
            )
        if self.videoGeneration and (
            self.module != "cinema"
            or self.preferences.format not in (None, "16:9")
            or (isinstance(self.videoGeneration, AuthorizedCinema) and self.videoGeneration.firstFrameAssetId
            == self.videoGeneration.lastFrameAssetId)
        ):
            raise ValueError(
                "O Cinema precisa de dois quadros distintos do mesmo plano fixo"
            )
        if self.audioGeneration and (
            self.module != ("music" if isinstance(self.audioGeneration, AuthorizedMusic) else "sonus") or self.preferences.durationSeconds is not None
        ):
            raise ValueError("A autorização de áudio deve corresponder ao módulo e ao seu perfil de duração.")
        return self

    def generation_request(self) -> LocalGeneration | None:
        if isinstance(self.audioGeneration, AuthorizedMusic):
            return MusicRequest(requestId=self.requestId, **self.audioGeneration.model_dump(exclude={"userApproval"}))
        if isinstance(self.audioGeneration, AuthorizedConversion):
            return ConversionRequest(
                requestId=self.requestId,
                **self.audioGeneration.model_dump(exclude={"userApproval"}),
            )
        if isinstance(self.audioGeneration, AuthorizedFoley):
            return FoleyRequest(
                requestId=self.requestId,
                intent="video_foley" if self.audioGeneration.sourceAssetId else "sfx",
                **self.audioGeneration.model_dump(exclude={"userApproval"}),
            )
        if self.audioGeneration is not None:
            return NarrationRequest(
                requestId=self.requestId,
                intent="voice_clone" if self.audioGeneration.voiceProfileId else "narration",
                **self.audioGeneration.model_dump(exclude={"userApproval"}),
            )
        if isinstance(self.videoGeneration, AuthorizedTextVideo):
            return TextVideoRequest(requestId=self.requestId, prompt=self.prompt, intent={"text":"text_to_video","first":"image_to_video","pair":"first_last_frame","reference":"reference_to_video"}[self.videoGeneration.clipMode], **self.videoGeneration.model_dump(exclude={"userApproval"}))
        if self.videoGeneration is not None:
            return CinemaRequest(
                requestId=self.requestId,
                prompt=self.prompt,
                **self.videoGeneration.model_dump(exclude={"userApproval"}),
            )
        if self.generation is None:
            return None
        return GenerationRequest(
            requestId=self.requestId,
            prompt=self.prompt,
            intent="text_to_image" if self.generation.imageMode == "text" else "image_edit",
            **self.generation.model_dump(exclude={"userApproval"}),
        )


class TurnSnapshot(BaseModel):
    requestId: UUID4
    status: TurnStatus
    text: str
    error: str | None = None
    contextReset: bool = False
    jobId: UUID4 | None = None
    timelineResult: dict | None = None
    draftResult: dict | None = None


class AssistantError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code
