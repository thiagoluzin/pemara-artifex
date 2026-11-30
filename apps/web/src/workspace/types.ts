export const PROJECT_KINDS = {
  film: 'Filme', series: 'Série', commercial: 'Publicidade', audio: 'Áudio', photo: 'Fotografia', mixed: 'Multimídia',
} as const

export type ProjectKind = keyof typeof PROJECT_KINDS
export type ProjectStorageOperation = 'archive' | 'restore' | 'delete'

export const PROJECT_STORAGE_RESULT = {
  archive: 'Projeto arquivado no G:',
  restore: 'Projeto restaurado.',
  delete: 'Projeto apagado definitivamente.',
}

export interface Project {
  id: string
  name: string
  kind: ProjectKind
  aspectRatio: string
  summary: string
  revision: number
  archivedAt: string | null
  archivedOnDisk?: boolean
  storageOperation?: ProjectStorageOperation | null
  updatedAt: string
}

export interface ProjectCard { project: Project; sceneCount: number; coverUrl?: string | null }

export interface OutlineItem {
  id: string
  title: string
  position: number
  archivedAt: string | null
}

export interface Episode extends OutlineItem { number: number }
export interface CameraPose {
  azimuthDeg: number
  elevationDeg: number
  distanceM: number
  lensMm: number
  targetHeightM: number
}

export interface CameraPlan {
  schemaVersion: '1.0'
  opening: CameraPose
  closing: CameraPose
}

export interface Scene extends OutlineItem {
  episodeId: string | null
  direction: string
  durationSeconds: number
  cameraPlan?: CameraPlan | null
}
export interface Take extends OutlineItem { sceneId: string; direction: string; revision: number }

export interface ProjectDetail {
  project: Project
  episodes: Episode[]
  scenes: Scene[]
  takes: Take[]
}

export interface Page<T> { items: T[]; nextCursor: string | null }

export interface ChangeReceipt { entityId: string; projectRevision: number }

export interface Asset {
  createdAt: string
  archivedAt?: string | null
  id: string
  projectId: string | null
  filename: string
  kind: 'image' | 'video' | 'audio' | 'reference' | 'document'
  mime: string
  sizeBytes: number
  sha256: string
  width: number | null
  height: number | null
  durationSeconds: number | null
  previewUrl: string | null
  thumbnailUrl: string | null
}

export interface HistoryEntry {
  revision: number
  action: string
  entityId: string
  changes: { before?: Record<string, unknown>; after?: Record<string, unknown>; positions?: unknown[] }
  createdAt: string
}

export interface HistoryPage { items: HistoryEntry[]; nextBeforeRevision: number | null }

export interface BackupReceipt { backupId: string; projectRevision: number; assetCount: number; manifestUrl: string }

export const ASSET_KINDS: Record<Asset['kind'], string> = {
  image: 'Imagem', video: 'Vídeo', audio: 'Áudio', reference: 'Referência', document: 'Documento',
}

export const SHORT_DATE = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' })
