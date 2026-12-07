import type { CameraPlan } from './types'

export interface CameraPlanSource {
  sceneId: string
  plan: CameraPlan
}

export interface ImageProfile {
  id: string
  engineId: string
  name: string
  width: number
  height: number
  aspectRatio: '16:9' | '9:16'
}

export interface ImageOutput extends ImageProfile {
  tier: string
  nativeWidth: number
  nativeHeight: number
  resize: 'none' | 'lanczos'
}

export type ImageMode = "text" | "reference" | "avatar" | "person" | "mask" | "expand"
export type Margins = Record<'left' | 'top' | 'right' | 'bottom', number>
export interface ImageEngine { maxReferences?: number; supportsExpansion?: boolean; reasons?: string[]; id: string; name: string; available: boolean }

export interface ImageGenerationConsent {
  expansion?: Margins
  maskAssetId?: string
  imageMode?: ImageMode
  referenceAssetIds?: string[]
  projectId: string
  profileId: string
  aspectRatio: '16:9' | '9:16'
  engineSelection: { mode: 'manual'; engineId: string }
  userApproval: true
}

export interface CinemaProfile extends ImageProfile {
  fps: number
  frames: number
  automaticRetakes: 1
}

export interface MotionTiming {
  action: 'travel' | 'lift'
  contact: number
  release: number
  propPoints?: [number, number][]
}
export const defaultMotion: MotionTiming = {action:'travel', contact:32, release:38}
export interface TextVideoConsent {
  cameraProfile?: 'center_zoom_125'
  cameraPlanSource?: CameraPlanSource
  projectId: string
  profileId: 'fasth3_text_video_v1' | 'h3_base_native_v1' | 'h3_pika_native_v1' | 'h3_omni_native_v1' | 'h3_omni_willian_v1' | 'h3_singularity_v2' | 'h3_singularity_abiray_int8' | 'h3_singularity_abiray_turbo4' | 'h3_choreography_v1'
  motion?: MotionTiming
  clipMode?: 'text' | 'first' | 'pair' | 'reference'
  referenceAssetIds?: string[]
  lightingAnchorAssetIds?: string[]
  fifteenSeconds?: boolean
  spectrum?: boolean
  realismStrength?: number
  timedAnchorsOnly?: boolean
  blockingGuideAssetId?: string
  orientation?: 'landscape' | 'portrait'
  videoTier?: 'draft' | 'production' | 'hero' | 'master'
  contentKind: 'live_action' | 'mixed' | 'animation'
  userApproval: true
}

export interface CinemaConsent {
  projectId: string
  firstFrameAssetId: string
  lastFrameAssetId: string
  candidateAssetId?: string
  retakeRequested?: boolean
  contentKind: 'live_action' | 'mixed' | 'animation'
  pacing?: 'continuous' | 'preserve_holds'
  guide?: { assetId: string; frame: number }
  automaticRetakes: 0 | 1
  userApproval: true
}

export type CinemaDraft = Omit<CinemaConsent, 'userApproval' | 'automaticRetakes'>

export const EMPTY_CINEMA: CinemaDraft = {
  projectId: '', firstFrameAssetId: '', lastFrameAssetId: '', contentKind: 'live_action',
}

export type SonusPreset = 'narrador' | 'locutor' | 'grave' | 'entusiasmado'

export interface NarrationConsent {
  projectId: string
  profileId: 'sonus_drama3_ptbr_v1'
  presetId: SonusPreset
  voiceProfileId?: string
  title: string
  text: string
  userApproval: true
}

export interface ConversionConsent {
  projectId: string
  profileId: 'sonus_seed_vc_v1'
  sourceAssetId: string
  voiceProfileId: string
  audioTrack: number
  preserveBackground: boolean
  title: string
  userApproval: true
}

export interface FoleyConsent {
  projectId: string
  profileId: 'sonus_foley_v1'
  sourceAssetId?: string
  durationSeconds: number
  title: string
  prompt: string
  negativePrompt?: string
  userApproval: true
}

export interface MusicConsent {
  projectId: string
  profileId: 'music_yue2_v1' | 'music_ace_turbo_v1'
  genre: 'heavy_metal' | 'thrash_metal' | 'punk_rock' | 'death_metal' | 'from_prompt'
  reviewApproval: true
  title: string
  style: string
  durationSeconds: number
  instrumental: boolean
  lyrics: string
  userApproval: true
}

export type GenerationConsent = TextVideoConsent | MusicConsent | ImageGenerationConsent | CinemaConsent | NarrationConsent | ConversionConsent | FoleyConsent

export type FrameSpan = [number, number]

export interface BackgroundArea {
  left: number
  top: number
  right: number
  bottom: number
}

export interface BackgroundRepairScope {
  clipId: string
  timelineId: string
  area?: BackgroundArea
  automatic?: true
}

export interface BackgroundProtection {
  minProtectedPixels: number
  maxProtectedPixels: number
  guardSha256: string
}

export interface CinemaQuality {
  fps: string
  long_holds: FrameSpan[]
  color_drifts: { kind: 'luma' | 'chroma'; frames: FrameSpan; box?: [number, number, number, number] | null }[]
  pose_blends?: { frames: FrameSpan }[]
  opening_mismatch?: { frames: FrameSpan; minimum_distance: number } | null
  background_protection?: BackgroundProtection
  notes?: {
    kind: 'slow_motion' | 'uncertain_motion' | 'preserved_hold' | 'unstable_background'
    frames: FrameSpan
    box?: [number, number, number, number] | null
  }[]
}

export interface GenerationJob {
  jobId: string
  projectId: string
  status: string
  stage: string | null
  cancellationRequested: boolean
  memory?: { vramFreeMiB: number; vramRequiredMiB: number; ramFreeMiB: number; ramRequiredMiB: number }
  progress: number
  live?: { step?: number; total?: number; preview?: string }
  mediaType: 'image' | 'video' | 'audio'
  title?: string
  intent?: 'music' | 'narration' | 'voice_clone' | 'voice_conversion' | 'sfx' | 'video_foley'
  engineId: string
  backgroundRepair?: BackgroundRepairScope
  attempt?: number
  maxAttempts?: number
  rejectedAttempts?: { attempt: number; review: CinemaQuality; correctionPrompt?: string; retryScheduled?: boolean }[]
  error: { message: string } | null
  receipt: {
    sceneLightingReview?: {status: string; masterSha256: string; frames: number; fps: number; intervals: {startFrame:number;endFrame:number;surfaces:string[]}[]}
    artifactId: string
    camera?: {profile: 'center_zoom_125'; targetScale: number; lastFrameCrop: {x:number; y:number; width:number; height:number}
      savedPlan?: CameraPlanSource & {anchorSha256: string}}
    maskedEdit?: {sourceAssetId: string; maskAssetId: string; outsideChangedPixels: number; changedPixels: number}
    expansion?: {sourceAssetId: string; margins: Margins; sourceWidth: number; sourceHeight: number; addedPixels: number}
    replacesAssetId?: string
    application?: { status: 'APPLIED' | 'STALE'; revision?: number; previousRevision?: number }
    backgroundRepair?: BackgroundRepairScope & { correctedFrames?: number; trackedFrames?: number }
    previewUrl: string
    thumbnailUrl: string | null
    nativeWidth?: number
    nativeHeight?: number
    resize?: string
    engineVersion: string | null
    workflowHash: string | null
    sha256: string
    seed: number | null
    width?: number
    height?: number
    frames?: number
    fps?: number
    contentKind?: TextVideoConsent['contentKind']
    durationSeconds?: number
    audio?: {
      sampleRate: number; sampleCount: number; channels: number; codec: string; waveform: number[]
      voiceId?: 'daniel' | 'maria'; presetId?: SonusPreset
      sourceAssetId?: string; audioTrack?: number; sourceSamples?: number; preservedBackground?: boolean
    }
    music?: { genre: string; composer: string; lyrics: string; plan: { bpm: number; sections: {
      name: string; start: number; end: number }[] } }
    quality?: {
      review: CinemaQuality
      sourceReview: CinemaQuality
      guide?: CinemaConsent['guide']
      backgroundProtection?: BackgroundProtection
    }
  } | null
}

export const TERMINAL_JOBS = new Set(['COMPLETED', 'FAILED', 'CANCELED', 'INTERRUPTED'])

export const STATUS_MESSAGES: Record<string, string> = {
  QUEUED: 'Na fila', RUNNING: 'Gerando no ComfyUI', VERIFYING: 'Verificando imagem e hash',
  COMPLETED: 'Imagem registrada na biblioteca', CANCELED: 'Geração cancelada', FAILED: 'A geração falhou',
  INTERRUPTED: 'Execução interrompida', WAITING_FOR_RESOURCES: 'Aguardando recursos',
}

export const STAGE_MESSAGES: Record<string, string> = {
  COMFY_QUEUE_BUSY: 'O ComfyUI já está ocupado.', ENGINE_UNAVAILABLE: 'Aguardando o motor local.',
  COMFY_QUEUE_UNVERIFIED: 'A fila do ComfyUI está indisponível.', GPU_UNVERIFIED: 'Aguardando leitura da GPU.',
  INSUFFICIENT_RESOURCES: 'Aguardando VRAM e RAM livres.', COMFY_PENDING: 'Prompt aceito pelo ComfyUI.',
  CANCELING: 'Aguardando confirmação do cancelamento.', RECONCILING: 'Consultando o estado do prompt no ComfyUI.',
  CINEMA_ENGINE_UNAVAILABLE: 'Aguardando o perfil H3 de vídeo no ComfyUI do ARTIFEX.',
  CINEMA_RETAKE_QUEUED: 'O Cinema recusou a tentativa e enfileirou a correção.',
  CINEMA_QUALITY_REJECTED: 'A verificação ainda encontrou defeitos técnicos.',
  SONUS_VOICE_UNAVAILABLE: 'Aguardando a voz pt-BR selecionada no Windows.',
  SONUS_MEDIA_TOOLS_UNAVAILABLE: 'Aguardando FFmpeg e ffprobe locais.',
  SONUS_GPU_BUSY: 'Aguardando memória livre na GPU para o áudio local.',
  SONUS_RUNTIME_NOT_CONFIGURED: 'Aguardando o runtime do Drama 3.',
  SONUS_RUNTIME_MISSING: 'Aguardando os arquivos do Drama 3.',
  SONUS_SFX_ENGINE_UNAVAILABLE: 'Aguardando o runtime local do MMAudio (Foley/SFX).',
  SONUS_FOLEY_RUNTIME_MISSING: 'Aguardando os pesos locais do MMAudio (Foley/SFX).',
  SONUS_FOLEY_GENERATING: 'Gerando Foley / SFX no MMAudio.',
  SEEDVC_RUNTIME_NOT_CONFIGURED: 'Aguardando o runtime do Seed-VC.',
  SEEDVC_RUNTIME_UNVERIFIED: 'Aguardando a verificação do runtime Seed-VC.',
  VOICE_CONSENT_REVOKED: 'A autorização da voz foi revogada.',
}

export function emptyAnchors(mode: NonNullable<TextVideoConsent['clipMode']> | 'fixed'): string[] {
  const count = { text: 0, first: 1, pair: 2, reference: 1, fixed: 2 }[mode]
  return Array(count).fill('')
}
