from __future__ import annotations

from typing import Annotated, Literal

from pydantic import UUID4, BaseModel, ConfigDict, Field, StringConstraints

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{1,99}$")]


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


class AuthorizationInput(StrictModel):
    authorizationId: UUID4


class JobInput(AuthorizationInput):
    jobId: UUID4
