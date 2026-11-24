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

export interface ImageEngine { id: string; name: string; available: boolean }

export interface ImageGenerationConsent {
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

export interface CinemaConsent {
  projectId: string
  firstFrameAssetId: string
  lastFrameAssetId: string
  candidateAssetId?: string
  retakeRequested?: boolean
  contentKind: 'live_action' | 'mixed' | 'animation'
  pacing?: 'continuous' | 'preserve_holds'
  guide?: { assetId: string; frame: number }
  automaticRetakes: 1
  userApproval: true
}

export interface NarrationConsent {
  projectId: string
  profileId: 'sonus_narration_ptbr_v1'
  voiceId: string
  text: string
  rate: number
  userApproval: true
}

export type GenerationConsent = ImageGenerationConsent | CinemaConsent | NarrationConsent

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
  engineId: string
  backgroundRepair?: BackgroundRepairScope
  attempt?: number
  maxAttempts?: number
  rejectedAttempts?: { attempt: number; review: CinemaQuality; correctionPrompt?: string; retryScheduled?: boolean }[]
  error: { message: string } | null
  receipt: {
    artifactId: string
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
    durationSeconds?: number
    audio?: { sampleRate: number; sampleCount: number; channels: number; codec: string; voiceId: 'daniel' | 'maria'; waveform: number[] }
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
}
