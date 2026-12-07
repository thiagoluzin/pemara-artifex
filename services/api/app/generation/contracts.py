from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    UUID4,
    UUID5,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.workspace.contracts import CameraPlan

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{1,99}$")]
BACKGROUND_ENGINE_ID = "artifex_cinema_compositor"
BACKGROUND_PROFILE_ID = "cinema_background_repair_v1"
AUTOMATIC_BACKGROUND_PROFILE_ID = "cinema_background_automatic_v1"
SONUS_ENGINE_ID = "drama3_local"
SONUS_PROFILE_ID = "sonus_drama3_ptbr_v1"
SONUS_TEXT_LIMIT = 600
SEEDVC_ENGINE_ID = "seed_vc_local"
SEEDVC_PROFILE_ID = "sonus_seed_vc_v1"
FOLEY_ENGINE_ID = "mmaudio_local"
FOLEY_PROFILE_ID = "sonus_foley_v1"
FOLEY_PROMPT_LIMIT = 600
SonusPreset = Literal["narrador", "locutor", "grave", "entusiasmado"]
AudioTitle = Annotated[str, StringConstraints(min_length=1, max_length=120)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def require_user_approval(value: object) -> Literal[True]:
    if value is not True:
        raise ValueError("Confirme a autorização do usuário.")
    return True


UserApproval = Annotated[Literal[True], BeforeValidator(require_user_approval)]


class AutoEngine(StrictModel):
    mode: Literal["auto"] = "auto"


class ManualEngine(StrictModel):
    mode: Literal["manual"]
    engineId: Identifier


EngineSelection = Annotated[AutoEngine | ManualEngine, Field(discriminator="mode")]


class LoraSelection(StrictModel):
    loraId: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    strength: Annotated[float, Field(strict=True, ge=-2, le=2, allow_inf_nan=False)]


Margin = Annotated[int, Field(strict=True, ge=0, le=2048)]


class Expansion(StrictModel):
    left: Margin
    top: Margin
    right: Margin
    bottom: Margin

    @model_validator(mode="after")
    def require_margin(self):
        if not any((self.left, self.top, self.right, self.bottom)):
            raise ValueError("Escolha pelo menos uma borda para expandir.")
        return self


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
    imageMode: Literal["text", "reference", "avatar", "person", "mask", "expand"] = "text"
    expansion: Expansion | None = None
    maskAssetId: UUID4 | None = None

    @model_validator(mode="after")
    def check_references(self):
        if (self.imageMode == "expand") != (self.expansion is not None):
            raise ValueError("Informe as margens somente ao expandir a tela.")
        if (self.imageMode == "mask") != (self.maskAssetId is not None):
            raise ValueError("Selecione a máscara salva para a edição regional.")
        if len(self.referenceAssetIds) != (0 if self.imageMode == "text" else 1):
            raise ValueError("Escolha uma imagem de referência para este modo.")
        return self


class AuthorizedImage(ImageConsent):
    userApproval: UserApproval


class GenerationRequest(ImageConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["image"] = "image"
    intent: Literal["text_to_image", "image_edit"] = "text_to_image"
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=24000)]
    qualityTier: Literal["draft", "high", "max"] = "high"

    @model_validator(mode="after")
    def check_image_intent(self):
        expected = "text_to_image" if self.imageMode == "text" else "image_edit"
        if self.intent != expected:
            raise ValueError("A intenção deve corresponder ao modo de imagem.")
        return self


class MotionTiming(StrictModel):
    action: Literal["travel", "lift"] = "travel"
    contact: Annotated[int, Field(strict=True, ge=1, le=121)]
    release: Annotated[int, Field(strict=True, ge=2, le=122)]
    propPoints: Annotated[list[tuple[Annotated[float, Field(ge=0,le=1)], Annotated[float, Field(ge=0,le=1)]]], Field(min_length=4,max_length=4)] | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.release <= self.contact:
            raise ValueError("A separação deve vir depois do contato.")
        return self


SAVED_CAMERA_ZOOM = 1.25


class SavedCameraPlanSource(StrictModel):
    sceneId: UUID4
    plan: CameraPlan

    @model_validator(mode="after")
    def check_zoom(self):
        opening, closing = self.plan.opening, self.plan.closing
        if (
            opening.lensMm * SAVED_CAMERA_ZOOM != closing.lensMm
            or opening.model_dump(exclude={"lensMm"}) != closing.model_dump(exclude={"lensMm"})
        ):
            raise ValueError("O zoom do plano exige lente final de 1,25× e posição de câmera fixa.")
        return self


class TextVideoConsent(StrictModel):
    seed: Annotated[int, Field(strict=True, ge=0, le=2**48-1)] | None = None
    fifteenSeconds: StrictBool = False
    spectrum: StrictBool = True
    realismStrength: Annotated[float, Field(strict=True, gt=0, le=1.5)] | None = None
    timedAnchorsOnly: StrictBool = False
    blockingGuideAssetId: UUID4 | None = None
    projectId: UUID4
    profileId: Literal["fasth3_text_video_v1", "h3_base_native_v1", "h3_omni_native_v1", "h3_omni_willian_v1", "h3_singularity_v2", "h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4", "h3_pika_native_v1", "h3_choreography_v1"]
    clipMode: Literal["text", "first", "pair", "reference"] = "text"
    videoTier: Literal["draft", "production", "hero", "master"] = "production"
    orientation: Literal["landscape", "portrait"] = "landscape"
    referenceAssetIds: list[UUID4] = Field(default_factory=list, max_length=9)
    lightingAnchorAssetIds: list[UUID4] = Field(default_factory=list, max_length=3)
    motion: MotionTiming | None = None
    cameraProfile: Literal["center_zoom_125"] | None = None
    cameraPlanSource: SavedCameraPlanSource | None = None

    @model_validator(mode="after")
    def check_mode(self):
        if self.blockingGuideAssetId and (self.profileId != "h3_singularity_abiray_turbo4" or not self.fifteenSeconds or self.videoTier != "draft"):
            raise ValueError("O guia integral de movimento exige Singularity Turbo 15 s no tamanho nativo de ensaio.")
        if self.realismStrength is not None and self.profileId not in ("h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4"):
            raise ValueError("O ajuste de realismo exige um perfil Abiray com a LoRA instalada.")
        if self.timedAnchorsOnly and (self.profileId != "h3_singularity_abiray_turbo4" or not self.lightingAnchorAssetIds or not set(self.referenceAssetIds).difference(self.lightingAnchorAssetIds)):
            raise ValueError("As âncoras temporais exclusivas exigem Turbo Ref2V, âncoras e uma referência visual independente.")
        if (self.fifteenSeconds or not self.spectrum) and self.profileId not in ("h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4"):
            raise ValueError("Esta configuração de duração ou Spectrum exige o perfil Abiray INT8.")
        if self.cameraProfile and (self.profileId != "h3_base_native_v1" or self.clipMode != "first"):
            raise ValueError("O zoom guiado requer o H3 Base com uma âncora inicial.")
        if self.cameraPlanSource and (
            not self.cameraProfile or self.orientation != "landscape"
            or self.videoTier != "draft" or self.contentKind != "animation"
        ):
            raise ValueError("O zoom do plano salvo exige animação H3 Base Draft horizontal com uma âncora inicial.")
        if self.profileId == "fasth3_text_video_v1" and self.clipMode != "text":
            raise ValueError("FastH3 V2 aceita texto.")
        if self.profileId in ("h3_omni_native_v1", "h3_omni_willian_v1", "h3_singularity_v2", "h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4") and self.clipMode != "reference":
            raise ValueError("Este perfil exige referência de imagem.")
        count = len(self.referenceAssetIds)
        expected = {"text": (0,), "first": (1,), "pair": (2,), "reference": (1, 2, 3)}
        if self.lightingAnchorAssetIds and (self.clipMode != "reference" or not set(self.lightingAnchorAssetIds) <= set(self.referenceAssetIds)):
            raise ValueError("Selecione as âncoras entre as referências enviadas ao modelo.")
        if self.profileId in ("h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4"):
            expected["reference"] = tuple(range(1, 10))
        if self.profileId == "h3_choreography_v1":
            if self.clipMode != "reference" or not self.motion:
                raise ValueError("A coreografia requer quatro guias e tempos de contato e separação.")
            expected["reference"] = (4,)
        elif self.motion is not None:
            raise ValueError("Use o perfil de coreografia para dirigir o movimento.")
        if count not in expected[self.clipMode] or len(set(self.referenceAssetIds)) != count:
            raise ValueError("Selecione as referências distintas do modo de vídeo.")
        return self

    contentKind: Literal["live_action", "mixed", "animation"]


class AuthorizedTextVideo(TextVideoConsent):
    userApproval: UserApproval


class TextVideoRequest(TextVideoConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["video"] = "video"
    intent: Literal["text_to_video", "image_to_video", "first_last_frame", "reference_to_video"] = "text_to_video"
    automaticRetakes: Literal[0] = 0
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=24000)]

    @model_validator(mode="after")
    def check_video_intent(self):
        expected = {"text": "text_to_video", "first": "image_to_video", "pair": "first_last_frame", "reference": "reference_to_video"}
        if self.intent != expected[self.clipMode]:
            raise ValueError("A intenção deve corresponder ao modo de vídeo.")
        return self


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
    userApproval: UserApproval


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
    profileId: Literal["sonus_drama3_ptbr_v1"] = SONUS_PROFILE_ID
    presetId: SonusPreset = "narrador"
    voiceProfileId: UUID4 | None = None
    title: AudioTitle = "Nova narração"
    text: Annotated[str, StringConstraints(min_length=1, max_length=SONUS_TEXT_LIMIT)]


class AudioApproval(StrictModel):
    userApproval: UserApproval

    @field_validator("userApproval", mode="before")
    @classmethod
    def confirm_approval(cls, value: object) -> object:
        if value is not True:
            raise ValueError("A narração exige autorização explícita do usuário.")
        return value


class AuthorizedNarration(NarrationConsent, AudioApproval):
    pass


class NarrationRequest(NarrationConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["audio"] = "audio"
    intent: Literal["narration", "voice_clone"] = "narration"

    @model_validator(mode="after")
    def check_reference_scope(self) -> NarrationRequest:
        if (self.voiceProfileId is not None) != (self.intent == "voice_clone"):
            raise ValueError("A clonagem exige um perfil de voz autorizado.")
        return self


class MusicConsent(StrictModel):
    projectId: UUID4
    profileId: Literal["music_yue2_v1", "music_ace_turbo_v1"]
    genre: Literal["heavy_metal", "thrash_metal", "punk_rock", "death_metal", "from_prompt"]
    reviewApproval: Literal[True]
    title: AudioTitle
    style: Annotated[str, StringConstraints(max_length=1500)] = ""
    durationSeconds: Annotated[int, Field(strict=True, ge=6, le=120)]
    instrumental: StrictBool
    lyrics: Annotated[str, StringConstraints(max_length=4096)] = ""

    @field_validator("reviewApproval", mode="before")
    @classmethod
    def confirm_review(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Confirme a consulta textual ao Decision.")
        return value

    @model_validator(mode="after")
    def check_lyrics(self) -> MusicConsent:
        if self.genre == "from_prompt" and len(self.style) < 8:
            raise ValueError("Descreva o estilo ou escolha um perfil.")
        if self.profileId == "music_ace_turbo_v1" and self.durationSeconds < 10:
            raise ValueError("O ACE-Step precisa de pelo menos dez segundos.")
        if self.instrumental and self.lyrics:
            raise ValueError("Use letra somente no modo cantado e preencha a letra nesse modo.")
        return self


class AuthorizedMusic(MusicConsent, AudioApproval):
    pass


class MusicRequest(MusicConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["audio"] = "audio"
    intent: Literal["music"] = "music"


class ConversionConsent(StrictModel):
    projectId: UUID4
    profileId: Literal["sonus_seed_vc_v1"] = SEEDVC_PROFILE_ID
    voiceProfileId: UUID4
    sourceAssetId: UUID4
    audioTrack: Annotated[int, Field(strict=True, ge=0, le=255)]
    preserveBackground: StrictBool = True
    title: AudioTitle = "Troca de voz"


class AuthorizedConversion(ConversionConsent, AudioApproval):
    pass


class ConversionRequest(ConversionConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["audio"] = "audio"
    intent: Literal["voice_conversion"] = "voice_conversion"


class FoleyConsent(StrictModel):
    projectId: UUID4
    profileId: Literal["sonus_foley_v1"] = FOLEY_PROFILE_ID
    sourceAssetId: UUID4 | None = None
    durationSeconds: Annotated[int, Field(strict=True, ge=1, le=15)] = 8
    title: AudioTitle = "Efeito sonoro"
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=FOLEY_PROMPT_LIMIT)]
    negativePrompt: Annotated[str, StringConstraints(max_length=300)] = ""


class AuthorizedFoley(FoleyConsent, AudioApproval):
    pass


class FoleyRequest(FoleyConsent):
    schemaVersion: Literal["1.0"] = "1.0"
    requestId: UUID4
    mediaType: Literal["audio"] = "audio"
    intent: Literal["sfx", "video_foley"] = "sfx"

    @model_validator(mode="after")
    def check_source(self) -> FoleyRequest:
        if (self.sourceAssetId is not None) != (self.intent == "video_foley"):
            raise ValueError("O modo Foley de vídeo exige selecionar um vídeo do projeto.")
        return self


LocalGeneration = (
    GenerationRequest | TextVideoRequest | CinemaRequest | AutomaticBackgroundRequest | NarrationRequest | ConversionRequest | FoleyRequest | MusicRequest
)


def generation_payload(request: LocalGeneration) -> dict:
    payload = request.model_dump(mode="json")
    if isinstance(request, GenerationRequest) and request.expansion is None:
        payload.pop("expansion")
    if isinstance(request, GenerationRequest) and request.maskAssetId is None:
        payload.pop("maskAssetId")
    if isinstance(request, GenerationRequest) and request.imageMode == "text":
        payload.pop("imageMode")
    if isinstance(request, TextVideoRequest):
        if request.realismStrength is None:
            payload.pop("realismStrength")
        if not request.timedAnchorsOnly:
            payload.pop("timedAnchorsOnly")
        if request.blockingGuideAssetId is None:
            payload.pop("blockingGuideAssetId")
        if not request.lightingAnchorAssetIds:
            payload.pop("lightingAnchorAssetIds")
        if request.seed is None:
            payload.pop("seed")
        if not request.fifteenSeconds:
            payload.pop("fifteenSeconds")
        if request.spectrum and request.profileId != "h3_singularity_abiray_int8":
            payload.pop("spectrum")
        if request.cameraProfile is None:
            payload.pop("cameraProfile")
        if request.cameraPlanSource is None:
            payload.pop("cameraPlanSource")
        if request.motion is None:
            payload.pop("motion")
        for key, default in (("clipMode", "text"), ("orientation", "landscape"), ("videoTier", "production"), ("referenceAssetIds", [])):
            if payload[key] == default:
                payload.pop(key)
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
