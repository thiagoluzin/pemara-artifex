import type { Asset } from './types'
import type { CinemaConsent, GenerationJob, MotionTiming } from './generation'

export type TrackKind = 'video' | 'voice' | 'music' | 'sfx'
export type ContentKind = 'live_action' | 'animation' | 'mixed'
export interface Track { id: string; kind: TrackKind; name: string }
export interface Clip {
  id: string
  trackId: string
  assetId: string
  takeVersionId: string | null
  startFrame: number
  sourceInFrame: number
  sourceOutFrame: number
  volume: number
}
export interface Timeline {
  id: string
  projectId: string
  width: number
  height: number
  fps: number
  revision: number
  durationFrames: number
  tracks: Track[]
  clips: Clip[]
  assets: Asset[]
  openingStill: { clipIds: string[]; durationFrames: number; nextClipId: string } | null
}
export interface TimelineResponse {
  timeline: Timeline | null
  currentRevision: number | null
  history: { revision: number; source: 'manual' | 'codex' | 'restore' | 'automatic'; createdAt: string }[]
  backgroundJobs?: GenerationJob[]
}
export interface TimelineEditConsent {
  userApproval: true
  projectId: string
  timelineId: string
  expectedRevision: number
  clipId: string
}
export type ContinuationConsent = Omit<CinemaConsent, 'automaticRetakes'> & { automaticRetakes: 0 }
export type TimelineEditResult = Omit<TimelineEditConsent, 'expectedRevision' | 'userApproval'> & {
  previousRevision: number
  revision: number
}
export interface ExportJob {
  id: string
  revision: number
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELED' | 'INTERRUPTED'
  cancelRequested: boolean
  error: string | null
  previewUrl: string | null
  receipt: { width: number; height: number; frames: number; fps: number; durationSeconds: number; sha256: string } | null
}
export interface Character {
  sceneLooks: Record<string, {wardrobe: string; referenceAssetIds: string[]}>
  id: string
  name: string
  appearance: string
  referenceAssetIds: string[]
  revision: number
}
export interface TakeVersion {
  id: string
  takeId: string
  parentVersionId: string | null
  asset: Asset
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  reviewNote: string
  parameters: {
    model: string | null; seed: number | null; style: string | null; referenceAssetIds: string[]; loras: string[]
    receipt?: { motion?: MotionTiming; replacesAssetId?: string; frames?: number; fps?: number }
  }
  markers: { id: string; frame: number; note: string }[]
}
export interface CinemaBoardData { characters: Character[]; versions: TakeVersion[] }

export function endFrame(clip: Clip) {
  return clip.startFrame + clip.sourceOutFrame - clip.sourceInFrame
}

export function formatTime(frames: number, fps: number) {
  const seconds = frames / fps
  const minutes = Math.floor(seconds / 60)
  return `${minutes.toString().padStart(2, '0')}:${(seconds % 60).toFixed(2).padStart(5, '0').replace('.', ',')}`
}
