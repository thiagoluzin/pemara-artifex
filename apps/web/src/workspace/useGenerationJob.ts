import { usePolling, useWorkspaceResource } from './api'
import type { GenerationJob } from './generation'
import { TERMINAL_JOBS } from './generation'

export function useGenerationJob(jobId?: string | null) {
  const resource = useWorkspaceResource<GenerationJob>(jobId ? `/v1/generations/${jobId}` : null)
  const { snapshot, reloading, reload } = resource
  const active = !!jobId && (!snapshot?.data || !TERMINAL_JOBS.has(snapshot.data.status))
  usePolling(active, reload, snapshot?.error ? 4000 : 1250, reloading)
  return resource
}
