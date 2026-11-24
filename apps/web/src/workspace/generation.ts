export interface ImageProfile {
  id: string
  engineId: string
  name: string
  width: number
  height: number
  aspectRatio: '16:9'
}

export interface GenerationConsent {
  projectId: string
  profileId: string
  aspectRatio: '16:9'
  engineSelection: { mode: 'auto' }
  userApproval: true
}

export interface GenerationJob {
  jobId: string
  projectId: string
  status: string
  stage: string | null
  cancellationRequested: boolean
  error: { message: string } | null
  receipt: {
    artifactId: string
    previewUrl: string
    thumbnailUrl: string
    engineVersion: string
    workflowHash: string
    sha256: string
    seed: number
    width: number
    height: number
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
}
