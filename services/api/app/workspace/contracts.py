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

ProjectKind = Literal["film", "series", "commercial", "audio", "photo", "mixed"]
AssetKind = Literal["image", "video", "audio", "reference", "document"]
Name = Annotated[str, StringConstraints(min_length=1, max_length=160)]
Description = Annotated[str, StringConstraints(max_length=4000)]
AspectRatio = Annotated[
    str,
    StringConstraints(
        pattern=r"^[1-9]\d{0,3}(?:\.\d{1,3})?:[1-9]\d{0,3}(?:\.\d{1,3})?$"
    ),
]
Position = Annotated[int, Field(strict=True, ge=0)]
Number = Annotated[int, Field(strict=True, ge=1, le=1_000_000)]
Duration = Annotated[float, Field(strict=True, ge=0, le=86400, allow_inf_nan=False)]
Revision = Annotated[int, Field(strict=True, ge=1)]


class Mutation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    requestId: UUID4


class VersionedMutation(Mutation):
    expectedRevision: Revision


class Patch(VersionedMutation):
    @model_validator(mode="after")
    def require_changes(self) -> Patch:
        if not self.model_dump(
            exclude={"requestId", "expectedRevision"}, exclude_none=True
        ):
            raise ValueError("Informe pelo menos um campo para alterar.")
        return self


class ProjectCreate(Mutation):
    name: Name
    kind: ProjectKind
    aspectRatio: AspectRatio = "16:9"
    summary: Description = ""


class ProjectPatch(Patch):
    name: Name | None = None
    kind: ProjectKind | None = None
    aspectRatio: AspectRatio | None = None
    summary: Description | None = None
    archived: Annotated[bool, Field(strict=True)] | None = None


class ProjectDeletion(VersionedMutation):
    confirmName: Name


class ProjectDeletionReceipt(BaseModel):
    projectId: UUID4
    deleted: Literal[True]


class EpisodeCreate(VersionedMutation):
    title: Name
    number: Number | None = None


class SceneCreate(VersionedMutation):
    title: Name
    episodeId: UUID4 | None = None
    direction: Description = ""
    durationSeconds: Duration = 0


class TakeCreate(VersionedMutation):
    title: Name
    direction: Description = ""


class ChildPatch(Patch):
    title: Name | None = None
    position: Position | None = None
    archived: Annotated[bool, Field(strict=True)] | None = None


class CameraPose(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    azimuthDeg: Annotated[float, Field(ge=-180, le=180)]
    elevationDeg: Annotated[float, Field(ge=-20, le=70)]
    distanceM: Annotated[float, Field(ge=2, le=25)]
    lensMm: Annotated[float, Field(ge=18, le=85)]
    targetHeightM: Annotated[float, Field(ge=0.5, le=2)]


class CameraPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schemaVersion: Literal["1.0"]
    opening: CameraPose
    closing: CameraPose


class ScenePatch(ChildPatch):
    direction: Description | None = None
    durationSeconds: Duration | None = None
    cameraPlan: CameraPlan | None = None


class TakePatch(ChildPatch):
    direction: Description | None = None


class Project(BaseModel):
    schemaVersion: Literal["1.0"] = "1.0"
    id: UUID4
    name: str
    kind: ProjectKind
    aspectRatio: str
    summary: str
    defaultStyleProfileId: str | None
    revision: int
    createdAt: str
    updatedAt: str
    archivedAt: str | None
    archivedOnDisk: bool = False
    storageOperation: Literal["archive", "restore", "delete"] | None = None
    humanApprovalRequired: Literal[True] = True


class Episode(BaseModel):
    id: UUID4
    projectId: UUID4
    title: str
    number: int
    position: int
    createdAt: str
    archivedAt: str | None


class Scene(BaseModel):
    id: UUID4
    projectId: UUID4
    episodeId: UUID4 | None
    title: str
    direction: str
    position: int
    durationSeconds: float
    createdAt: str
    archivedAt: str | None
    cameraPlan: CameraPlan | None = None


class Take(BaseModel):
    id: UUID4
    sceneId: UUID4
    title: str
    direction: str
    position: int
    revision: int
    createdAt: str
    archivedAt: str | None


class ProjectDetail(BaseModel):
    project: Project
    episodes: list[Episode]
    scenes: list[Scene]
    takes: list[Take]


class ProjectCard(BaseModel):
    project: Project
    sceneCount: int
    coverUrl: str | None = None


class ProjectPage(BaseModel):
    items: list[ProjectCard]
    nextCursor: str | None


class ChangeReceipt(BaseModel):
    projectId: UUID4
    entityId: UUID4
    projectRevision: int


class HistoryEntry(BaseModel):
    revision: int
    action: str
    entityId: UUID4
    changes: dict
    createdAt: str


class HistoryPage(BaseModel):
    items: list[HistoryEntry]
    nextBeforeRevision: int | None


class Asset(BaseModel):
    id: UUID4
    projectId: UUID4 | None
    kind: AssetKind
    filename: str
    sha256: str
    sizeBytes: int
    mime: str
    width: int | None
    height: int | None
    durationSeconds: float | None
    previewUrl: str | None
    thumbnailUrl: str | None
    createdAt: str
    archivedAt: str | None = None


class AssetPatch(Mutation):
    archived: Annotated[bool, Field(strict=True)]


class AssetDeletion(Mutation):
    pass


class AssetDeletionReceipt(BaseModel):
    assetId: UUID4
    projectId: UUID4 | None
    deleted: Literal[True]


class AssetPage(BaseModel):
    items: list[Asset]
    nextCursor: str | None


class BackupReceipt(BaseModel):
    backupId: UUID4
    projectId: UUID4
    projectRevision: int
    assetCount: int
    manifestUrl: str
