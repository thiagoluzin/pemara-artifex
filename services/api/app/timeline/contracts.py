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

from app.generation.contracts import BackgroundArea, UserApproval

FPS = 24
MAX_FRAMES = FPS * 600
MAX_CLIPS = 40
Frame = Annotated[int, Field(strict=True, ge=0, le=MAX_FRAMES)]
Revision = Annotated[int, Field(strict=True, ge=1)]
Dimension = Annotated[int, Field(strict=True, ge=2, le=3840, multiple_of=2)]
Note = Annotated[str, StringConstraints(max_length=2000)]
Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
ContentKind = Literal["live_action", "animation", "mixed"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Command(StrictModel):
    requestId: UUID4


class CreateTimeline(Command):
    width: Dimension = 1920
    height: Dimension = 1080


class AddClip(StrictModel):
    op: Literal["add"]
    trackId: UUID4
    assetId: UUID4
    takeVersionId: UUID4 | None = None
    startFrame: Frame
    sourceInFrame: Frame = 0
    sourceOutFrame: Frame


class TrimClip(StrictModel):
    op: Literal["trim"]
    clipId: UUID4
    sourceInFrame: Frame
    sourceOutFrame: Frame


class MoveClip(StrictModel):
    op: Literal["move"]
    clipId: UUID4
    startFrame: Frame
    trackId: UUID4 | None = None


class SetVolume(StrictModel):
    op: Literal["volume"]
    clipId: UUID4
    volume: Annotated[float, Field(strict=True, ge=0, le=4, allow_inf_nan=False)]


class RemoveClip(StrictModel):
    op: Literal["remove"]
    clipId: UUID4


class CutOpeningStill(StrictModel):
    op: Literal["cut_opening_still"]
    clipId: UUID4


class ReplaceTake(StrictModel):
    op: Literal["replace_take"]
    clipId: UUID4
    takeVersionId: UUID4


class ApplyBackgroundRepair(StrictModel):
    op: Literal["apply_background_repair"]
    clipId: UUID4
    jobId: UUID4
    sha256: Digest


Operation = Annotated[
    AddClip
    | TrimClip
    | MoveClip
    | SetVolume
    | RemoveClip
    | CutOpeningStill
    | ReplaceTake
    | ApplyBackgroundRepair,
    Field(discriminator="op"),
]
CodexOperation = Annotated[
    TrimClip | MoveClip | SetVolume | CutOpeningStill, Field(discriminator="op")
]


class EditTimeline(Command):
    expectedRevision: Revision
    operations: Annotated[list[Operation], Field(min_length=1, max_length=20)]


class QueueBackgroundRepair(Command):
    expectedRevision: Revision
    clipId: UUID4
    firstFrameAssetId: UUID4
    lastFrameAssetId: UUID4
    area: BackgroundArea
    contentKind: ContentKind


class QueueAutomaticBackground(StrictModel):
    expectedRevision: Revision


class RestoreTimeline(Command):
    expectedRevision: Revision
    sourceRevision: Revision


class CutPair(Command):
    expectedRevision: Revision
    leftClipId: UUID4
    rightClipId: UUID4


class CutPreview(CutPair):
    leftOutFrame: Frame
    rightInFrame: Frame


class TimelineApproval(StrictModel):
    projectId: UUID4
    timelineId: UUID4
    expectedRevision: Revision
    clipId: UUID4
    userApproval: UserApproval


class TimelineContextInput(StrictModel):
    authorizationId: UUID4


class TimelineProposalInput(TimelineContextInput):
    operations: Annotated[list[CodexOperation], Field(min_length=1, max_length=6)]


class TimelineApplyInput(TimelineContextInput):
    proposalId: UUID4
    expectedRevision: Revision


class SceneLook(StrictModel):
    sceneId: UUID4
    wardrobe: Note
    referenceAssetIds: Annotated[list[UUID4], Field(min_length=1, max_length=3)]

    @model_validator(mode="after")
    def distinct_images(self):
        if len(set(self.referenceAssetIds)) != len(self.referenceAssetIds):
            raise ValueError("Escolha referências distintas para a cena.")
        return self


class PutCharacter(Command):
    name: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    appearance: Note = ""
    referenceAssetIds: Annotated[list[UUID4], Field(max_length=8)] = Field(
        default_factory=list
    )
    expectedRevision: Revision | None = None
    sceneLook: SceneLook | None = None

    @model_validator(mode="after")
    def unique_references(self) -> PutCharacter:
        if len(set(self.referenceAssetIds)) != len(self.referenceAssetIds):
            raise ValueError("Selecione referências distintas.")
        return self


class CreateTakeVersion(Command):
    assetId: UUID4
    parentVersionId: UUID4 | None = None
    jobId: UUID4 | None = None
    style: Annotated[str, StringConstraints(max_length=120)] = ""


class ReviewTakeVersion(Command):
    sha256: Digest
    status: Literal["APPROVED", "REJECTED"]
    note: Note = ""

    @model_validator(mode="after")
    def require_reason(self) -> ReviewTakeVersion:
        if self.status == "REJECTED" and not self.note:
            raise ValueError("Informe o motivo da rejeição.")
        return self


class TakeMarker(Command):
    sha256: Digest
    frame: Annotated[int, Field(strict=True, ge=0, le=864000)]
    note: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class ExportTimeline(Command):
    revision: Revision
    contentKind: ContentKind
