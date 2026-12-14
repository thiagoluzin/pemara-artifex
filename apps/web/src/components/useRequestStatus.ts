import { useState } from 'react'
import type { useCodexConversation } from '../useCodexConversation'
import { apiRequest, useWorkspaceAction } from '../workspace/api'
import { TERMINAL_JOBS } from '../workspace/generation'
import { useGenerationJob } from '../workspace/useGenerationJob'

export function useRequestStatus(chat: ReturnType<typeof useCodexConversation>, module: 'imago' | 'sonus' | 'cinema', destination: string) {
  const last = chat.turns[module].at(-1)
  const turn = last?.requestedGeneration && last.projectId === destination ? last : undefined
  const result = useGenerationJob(turn?.jobId)
  const job = result.data
  const running = !!turn?.jobId && (!job || !TERMINAL_JOBS.has(job.status))
  const waiting = last?.status === 'unconfirmed'
  const busy = !!chat.active || running || waiting
  const cancel = useWorkspaceAction()
  const [cancelling, setCancelling] = useState('')
  async function cancelJob(id: string) {
    if (id !== turn?.jobId || !running || !job || job.cancellationRequested || job.status === 'VERIFYING') return
    if (await cancel.run(id, () => apiRequest('/v1/generations/' + id + '/cancel', { method: 'POST' }))) {
      setCancelling(id)
      result.reload()
    }
  }
  return { last, turn, result, job, running, waiting, busy, cancel, cancelling, cancelJob }
}
