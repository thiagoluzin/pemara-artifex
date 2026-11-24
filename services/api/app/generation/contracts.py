from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    UUID4,
    UUID5,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{1,99}$")]
BACKGROUND_ENGINE_ID = "artifex_cinema_compositor"
BACKGROUND_PROFILE_ID = "cinema_background_repair_v1"
AUTOMATIC_BACKGROUND_PROFILE_ID = "cinema_background_automatic_v1"
SONUS_ENGINE_ID = "windows_speech"
SONUS_PROFILE_ID = "sonus_narration_ptbr_v1"
SONUS_TEXT_LIMIT = 600


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AutoEngine(StrictModel):
    mode: Literal["auto"] = "auto"


class ManualEngine(StrictModel):
    mode: Literal["manual"]
    engineId: Identifier


EngineSelection = Annotated[AutoEngine | ManualEngine, Field(discriminator="mode")]


class LoraSelection(StrictModel):
    loraId: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    strength: Annotated[float, Field(strict=True, ge=-2, le=2, allow_inf_nan=False)]


class ImageConsent(StrictModel):
    projectId: UUID4
    profileId: Identifier
    engineSelection: EngineSelection = Field(default_factory=AutoEngine)
    aspectRatio: Literal["16:9", "9:16", "1:1", "4:5", "3:2", "2:3"] = "16:9"
    referenceAssetIds: Annotated[list[UUID4], Field(max_length=12)] = Field(
        default_factory=list
    )
    loraSelections: Annotated[list[LoraSelection], Field(max_length=8)] = Field(
        default_factory=list
    )


class AuthorizedImage(ImageConsent):
    userApproval: Literal[True]


class GenerationRequest(ImageConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["image"] = "image"
    intent: Literal["text_to_image"] = "text_to_image"
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=24000)]
    qualityTier: Literal["draft", "high", "max"] = "high"


class CinemaGuide(StrictModel):
    assetId: UUID4
    frame: Annotated[int, Field(strict=True, ge=1, le=122)]


class CinemaConsent(StrictModel):
    projectId: UUID4
    firstFrameAssetId: UUID4
    lastFrameAssetId: UUID4
    candidateAssetId: UUID4 | None = None
    retakeRequested: StrictBool = False
    contentKind: Literal["live_action", "mixed", "animation"]
    automaticRetakes: Literal[0, 1] = 1
    pacing: Literal["continuous", "preserve_holds"] = "continuous"
    guide: CinemaGuide | None = None

    @model_validator(mode="after")
    def check_retake(self) -> CinemaConsent:
        if self.retakeRequested and (
            not self.candidateAssetId or self.automaticRetakes
        ):
            raise ValueError(
                "Refazer um take exige a mídia original e uma única geração."
            )
        return self


class AuthorizedCinema(CinemaConsent):
    userApproval: Literal[True]


Point = Annotated[int, Field(strict=True, ge=0, le=1000)]


class BackgroundArea(StrictModel):
    left: Point
    top: Point
    right: Point
    bottom: Point

    @model_validator(mode="after")
    def check_area(self) -> BackgroundArea:
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("Marque uma área de fundo no clipe.")
        return self


class BackgroundRepair(StrictModel):
    clipId: UUID4
    timelineId: UUID4
    area: BackgroundArea


class CinemaRequest(CinemaConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["video"] = "video"
    intent: Literal["first_last_frame"] = "first_last_frame"
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=24000)]
    backgroundRepair: BackgroundRepair | None = None

    @model_validator(mode="after")
    def check_background_repair(self) -> CinemaRequest:
        if self.backgroundRepair and (
            not self.candidateAssetId
            or self.automaticRetakes
            or self.retakeRequested
            or self.guide
        ):
            raise ValueError("A correção de fundo usa um único take existente.")
        return self


class AutomaticBackgroundScope(StrictModel):
    timelineId: UUID4
    clipId: UUID4
    automatic: Literal[True] = True


class AutomaticBackgroundRequest(StrictModel):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID5
    projectId: UUID4
    mediaType: Literal["video"] = "video"
    intent: Literal["background_repair"] = "background_repair"
    candidateAssetId: UUID4
    backgroundRepair: AutomaticBackgroundScope
    automaticRetakes: Literal[0] = 0


class NarrationConsent(StrictModel):
    projectId: UUID4
    profileId: Literal["sonus_narration_ptbr_v1"] = SONUS_PROFILE_ID
    voiceId: Literal["daniel", "maria"]
    text: Annotated[str, StringConstraints(min_length=1, max_length=SONUS_TEXT_LIMIT)]
    rate: Annotated[float, Field(strict=True, ge=0.75, le=1.25)] = 1.0


class AuthorizedNarration(NarrationConsent):
    userApproval: Literal[True]

    @field_validator("userApproval", mode="before")
    @classmethod
    def confirm_approval(cls, value: object) -> object:
        if value is not True:
            raise ValueError("A narração exige autorização explícita do usuário.")
        return value


class NarrationRequest(NarrationConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["audio"] = "audio"
    intent: Literal["narration"] = "narration"


LocalGeneration = (
    GenerationRequest | CinemaRequest | AutomaticBackgroundRequest | NarrationRequest
)


def generation_payload(request: LocalGeneration) -> dict:
    payload = request.model_dump(mode="json")
    # Keep the fingerprint of requests saved before the pacing option existed.
    if isinstance(request, CinemaRequest):
        if request.pacing == "continuous":
            payload.pop("pacing")
        if request.guide is None:
            payload.pop("guide")
        if not request.retakeRequested:
            payload.pop("retakeRequested")
        if request.backgroundRepair is None:
            payload.pop("backgroundRepair")
    return payload


class AuthorizationInput(StrictModel):
    authorizationId: UUID4


class JobInput(AuthorizationInput):
    jobId: UUID4
