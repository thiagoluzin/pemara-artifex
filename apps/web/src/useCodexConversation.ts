import { useEffect, useRef, useState } from 'react'
import type { ModuleId as HomeModule } from './types'
type ModuleId = HomeModule | 'music'
import type { GenerationConsent } from './workspace/generation'
import type { ContinuationConsent, TimelineEditConsent, TimelineEditResult } from './workspace/timelineTypes'

export interface Preferences {
  durationSeconds?: number
  format?: '16:9' | '9:16' | '1:1' | '4:3'
  style?: string
}

const STATUSES = ['pending', 'running', 'cancelling', 'completed', 'canceled', 'failed'] as const
type TurnStatus = typeof STATUSES[number]

interface Snapshot {
  requestId: string
  status: TurnStatus
  text: string
  error: string | null
  contextReset: boolean
  jobId?: string | null
  timelineResult?: TimelineEditResult | null
}

export interface ConversationTurn extends Omit<Snapshot, 'status'> {
  conversationId: string
  module: ModuleId
  prompt: string
  status: TurnStatus | 'unconfirmed'
  received: boolean
  requestedGeneration?: boolean
  requestedTimelineEdit?: boolean
}

const TURNS = '/v1/codex/turns'
const UNAVAILABLE = new Set([
  'CODEX_BRIDGE_NOT_CONFIGURED', 'CODEX_CONNECTION_LOST', 'CODEX_EXECUTABLE_MISSING',
  'CODEX_LOGIN_REQUIRED', 'CODEX_ACCOUNT_UNSUPPORTED', 'CODEX_CONFIG_UNSUPPORTED',
])

class RequestError extends Error {
  constructor(readonly code: string) {
    super(code)
  }
}

function turnUrl(turn: ConversationTurn) {
  return `${TURNS}/${turn.conversationId}/${turn.requestId}`
}

async function readSnapshot(url: string, signal: AbortSignal, requestId: string, init?: RequestInit) {
  const response = await fetch(url, {
    ...init,
    cache: 'no-store',
    signal: AbortSignal.any([signal, AbortSignal.timeout(18000)]),
  })
  const body = await response.json()
  if (!response.ok) {
    if (typeof body?.error?.code === 'string') throw new RequestError(body.error.code)
    throw new Error('Falha na API local')
  }
  if (body?.requestId !== requestId || !STATUSES.includes(body.status) || typeof body.text !== 'string'
    || (body.error !== null && typeof body.error !== 'string') || typeof body.contextReset !== 'boolean') {
    throw new Error('Resposta do Codex inválida')
  }
  return body as Snapshot
}

export function useCodexConversation(
  onCompleted: (turn: ConversationTurn) => void,
  onUnavailable: (reason: string) => void,
) {
  const [turns, setTurns] = useState<Record<ModuleId, ConversationTurn[]>>({ cinema: [], imago: [], sonus: [], music: [] })
  const [active, setActive] = useState<ModuleId | null>(null)
  const [canceling, setCanceling] = useState(false)
  const [cancelError, setCancelError] = useState(false)
  const controller = useRef<AbortController | null>(null)
  const cancelRequest = useRef<AbortController | null>(null)

  useEffect(() => () => {
    controller.current?.abort()
    cancelRequest.current?.abort()
  }, [])

  function update(turn: ConversationTurn, next: Partial<ConversationTurn>) {
    setTurns((state) => ({
      ...state,
      [turn.module]: state[turn.module].map((entry) => entry.requestId === turn.requestId
        ? { ...entry, ...next } : entry),
    }))
  }

  async function track(turn: ConversationTurn, init?: RequestInit) {
    const run = new AbortController()
    controller.current = run
    setActive(turn.module)
    setCancelError(false)
    const url = turnUrl(turn)
    let sending = !!init
    try {
      let view = await readSnapshot(sending ? TURNS : url, run.signal, turn.requestId, init)
      sending = false
      while (!run.signal.aborted) {
        update(turn, { ...view, received: true })
        if (view.status === 'completed') {
          if (turn.requestedGeneration && !view.jobId) {
            update(turn, { status: 'failed', error: 'GENERATION_NOT_QUEUED' })
            return
          }
          if (turn.requestedTimelineEdit && !view.timelineResult) {
            update(turn, { status: 'failed', error: 'TIMELINE_EDIT_NOT_APPLIED' })
            return
          }
          onCompleted({ ...turn, ...view, received: true })
          return
        }
        if (view.status === 'failed') {
          if (view.error && UNAVAILABLE.has(view.error)) onUnavailable(view.error)
          return
        }
        if (view.status === 'canceled') return
        await new Promise((resolve) => window.setTimeout(resolve, 375))
        run.signal.throwIfAborted()
        view = await readSnapshot(url, run.signal, turn.requestId)
      }
    } catch (error) {
      if (run.signal.aborted) return
      if (error instanceof RequestError && (sending || error.code === 'CODEX_REQUEST_UNKNOWN')) {
        update(turn, { status: 'failed', error: error.code })
        if (UNAVAILABLE.has(error.code)) onUnavailable(error.code)
      } else {
        update(turn, { status: 'unconfirmed', error: 'CODEX_STATUS_UNCONFIRMED' })
      }
    } finally {
      controller.current = null
      if (!run.signal.aborted) setActive(null)
    }
  }

  function send(module: ModuleId, prompt: string, preferences: Preferences, generation?: GenerationConsent,
    timelineEdit?: TimelineEditConsent, continuation?: ContinuationConsent) {
    const previous = turns[module].at(-1)
    if (controller.current || previous?.status === 'unconfirmed') return
    const turn: ConversationTurn = {
      conversationId: previous?.conversationId ?? crypto.randomUUID(),
      requestId: crypto.randomUUID(),
      module,
      prompt,
      text: '',
      status: 'pending',
      error: null,
      contextReset: false,
      received: false,
      requestedGeneration: !!generation || !!continuation,
      requestedTimelineEdit: !!timelineEdit,
    }
    const previousRequestId = [...turns[module]].reverse().find((entry) => entry.received)?.requestId
    setTurns((state) => ({ ...state, [module]: [...state[module].slice(-11), turn] }))
    void track(turn, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        conversationId: turn.conversationId, requestId: turn.requestId,
        previousRequestId, module, prompt, preferences,
        timelineEdit,
        ...(continuation ? { videoGeneration: continuation }
          : generation && 'contentKind' in generation ? { videoGeneration: generation }
            : generation && ('presetId' in generation || 'audioTrack' in generation || 'instrumental' in generation) ? { audioGeneration: generation } : { generation }),
      }),
    })
  }

  function recover(turn: ConversationTurn) {
    if (!controller.current) void track(turn)
  }

  async function cancel(turn: ConversationTurn) {
    if (cancelRequest.current) return
    const run = new AbortController()
    cancelRequest.current = run
    setCanceling(true)
    setCancelError(false)
    try {
      await readSnapshot(`${turnUrl(turn)}/cancel`, run.signal, turn.requestId, { method: 'POST' })
    } catch {
      if (!run.signal.aborted) setCancelError(true)
    } finally {
      cancelRequest.current = null
      if (!run.signal.aborted) setCanceling(false)
    }
  }

  return { turns, active, send, recover, cancel, canceling, cancelError }
}
