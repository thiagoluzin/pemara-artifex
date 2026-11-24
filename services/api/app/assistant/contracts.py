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
    AuthorizedImage,
    AuthorizedNarration,
    CinemaRequest,
    GenerationRequest,
    LocalGeneration,
    NarrationRequest,
)
from app.timeline.contracts import TimelineApproval

Module = Literal["cinema", "imago", "sonus"]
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
    videoGeneration: AuthorizedCinema | None = None
    audioGeneration: AuthorizedNarration | None = None
    timelineEdit: TimelineApproval | None = None

    @model_validator(mode="after")
    def check_context(self) -> TurnRequest:
        if self.timelineEdit and (
            self.module != "cinema" or self.generation or self.videoGeneration
        ):
            raise ValueError("Um pedido de edição trata de uma revisão da montagem.")
        if self.module == "imago" and self.preferences.durationSeconds is not None:
            raise ValueError("Imago aceita preferências de imagem")
        if self.module == "sonus" and self.preferences.format is not None:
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
            or self.videoGeneration.firstFrameAssetId
            == self.videoGeneration.lastFrameAssetId
        ):
            raise ValueError(
                "O Cinema precisa de dois quadros distintos do mesmo plano fixo"
            )
        if self.audioGeneration and (
            self.module != "sonus" or self.preferences.durationSeconds is not None
        ):
            raise ValueError("O perfil de narração usa a duração natural do texto")
        return self

    def generation_request(self) -> LocalGeneration | None:
        if self.audioGeneration is not None:
            return NarrationRequest(
                requestId=self.requestId,
                **self.audioGeneration.model_dump(exclude={"userApproval"}),
            )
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


class AssistantError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code
