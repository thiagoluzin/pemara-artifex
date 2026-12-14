import { apiRequest, apiUrl, WorkspaceApiError } from './api'
import type { Asset } from './types'
import type { Timeline } from './timelineTypes'

export async function importMedia(projectId: string, file: File, requestId: string) {
  try {
    return await apiRequest<Asset>(apiUrl('/v1/assets', { projectId, requestId, filename: file.name }), {
      method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file,
    })
  } catch (error) {
    if (!(error instanceof WorkspaceApiError) || error.code !== 'ASSET_DUPLICATE' || !error.details?.assetId) throw error
    const existing = await apiRequest<Asset>('/v1/assets/' + error.details.assetId)
    if (existing.projectId !== projectId || existing.archivedAt) throw error
    return existing
  }
}

export function additions(timeline: Timeline, files: Asset[]) {
  const positions = new Map<string, number>()
  return files.map(file => {
    const kind = file.kind === 'audio' ? 'voice' : 'video'
    const track = timeline.tracks.find(t => t.kind === kind)
    const duration = file.kind === 'image' ? 2 * timeline.fps : Math.floor((file.durationSeconds ?? 0) * timeline.fps + 0.001)
    if (!track || duration < 1 || file.projectId !== timeline.projectId || file.archivedAt) throw Error('Arquivo incompatível com esta montagem.')
    const startFrame = positions.get(track.id) ?? Math.max(0, ...timeline.clips.filter(c => c.trackId === track.id)
      .map(c => c.startFrame + c.sourceOutFrame - c.sourceInFrame))
    positions.set(track.id, startFrame + duration)
    return { op: 'add', trackId: track.id, assetId: file.id, startFrame, sourceOutFrame: duration }
  })
}
