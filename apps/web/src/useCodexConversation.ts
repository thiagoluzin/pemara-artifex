import { draftKey } from './drafts'
import { useEffect, useRef, useState } from 'react'
import { observeSessionResponse } from './remoteSession'
import type { ModuleId as HomeModule } from './types'
type ModuleId = HomeModule | 'music'
import type { GenerationConsent } from './workspace/generation'
import type { ContinuationConsent, TimelineEditConsent, TimelineEditResult } from './workspace/timelineTypes'

export interface DraftProposal {
  proposalId: string
  title: string
  direction: string
  action: 'shot.draft' | 'take.draft'
  status: 'PENDING'
}

export type DraftConsent = { projectId: string; userApproval: true } & ({ sceneId: string } | { takeId: string })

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
  draftResult?: DraftProposal | null
}

export interface ConversationTurn extends Omit<Snapshot, 'status'> {
  conversationId: string
  module: ModuleId
  prompt: string
  status: TurnStatus | 'unconfirmed'
  received: boolean
  requestedGeneration?: boolean
  requestedTimelineEdit?: boolean
  requestedDraft?: boolean
  projectId?: string
}

const TURNS = '/v1/codex/turns'
const MODULES = ['cinema', 'imago', 'sonus', 'music'] as const
const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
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
    observeSessionResponse(response.status, body)
    if (typeof body?.error?.code === 'string') throw new RequestError(body.error.code)
    throw new Error('Falha na API local')
  }
  if (body?.requestId !== requestId || !STATUSES.includes(body.status) || typeof body.text !== 'string'
    || (body.error !== null && typeof body.error !== 'string') || typeof body.contextReset !== 'boolean') {
    throw new Error('Resposta do Codex inválida')
  }
  return body as Snapshot
}

function restore(resumeKey: string) {
  const state: Record<ModuleId, ConversationTurn[]> = { cinema: [], imago: [], sonus: [], music: [] }
  try {
    for (const module of MODULES) {
      const raw = sessionStorage.getItem(draftKey(`${TURNS}/${resumeKey}/${module}`))
      if (!raw) continue
      const { conversationId, requestId, projectId, requestedGeneration, requestedTimelineEdit, requestedDraft } = JSON.parse(raw)
      if (typeof conversationId !== 'string' || typeof requestId !== 'string' || !ID.test(conversationId) || !ID.test(requestId)) continue
      state[module].push({
        conversationId, requestId, projectId, module, requestedGeneration, requestedTimelineEdit, requestedDraft,
        prompt: '', text: '', status: 'unconfirmed', error: 'CODEX_STATUS_UNCONFIRMED', contextReset: false, received: false,
      })
    }
  } catch {
    // The API remains the source of truth if this tab cannot access session storage.
  }
  return state
}

export function useCodexConversation(
  onCompleted: (turn: ConversationTurn) => void,
  onUnavailable: (reason: string) => void,
  resumeKey: string,
) {
  const [turns, setTurns] = useState(() => restore(resumeKey))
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

  function remember(turn: ConversationTurn, pending: boolean) {
    try {
      const key = draftKey(`${TURNS}/${resumeKey}/${turn.module}`)
      if (pending) {
        const { conversationId, requestId, projectId, requestedGeneration, requestedTimelineEdit, requestedDraft } = turn
        sessionStorage.setItem(key, JSON.stringify({
          conversationId, requestId, projectId, requestedGeneration, requestedTimelineEdit, requestedDraft,
        }))
      } else {
        sessionStorage.removeItem(key)
      }
    } catch {
      // The live conversation still works when session storage is disabled.
    }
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
        if (['completed', 'failed', 'canceled'].includes(view.status)) remember(turn, false)
        const hasResult = Boolean(view.jobId || view.timelineResult || view.draftResult)
        if (hasResult && ['completed', 'failed', 'canceled'].includes(view.status)) {
          onCompleted({ ...turn, ...view, received: true })
          return
        }
        if (view.status === 'completed') {
          if (turn.requestedGeneration && !view.jobId) {
            update(turn, { status: 'failed', error: 'GENERATION_NOT_QUEUED' })
            return
          }
          if (turn.requestedTimelineEdit && !view.timelineResult) {
            update(turn, { status: 'failed', error: 'TIMELINE_EDIT_NOT_APPLIED' })
            return
          }
          if (turn.requestedDraft && !view.draftResult) {
            update(turn, { status: 'failed', error: 'DRAFT_NOT_SAVED' })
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
        remember(turn, false)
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
    timelineEdit?: TimelineEditConsent, continuation?: ContinuationConsent, draftProposal?: DraftConsent) {
    const previous = turns[module].at(-1)
    if (controller.current || previous?.status === 'unconfirmed') return
    const projectId = generation?.projectId ?? timelineEdit?.projectId ?? continuation?.projectId ?? draftProposal?.projectId
    const sameContext = previous?.projectId === projectId
    const turn: ConversationTurn = {
      conversationId: (sameContext ? previous?.conversationId : undefined) ?? crypto.randomUUID(),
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
      requestedDraft: !!draftProposal,
      projectId,
    }
    const history = sameContext ? turns[module] : []
    const previousRequestId = [...history].reverse().find((entry) => entry.received)?.requestId
    remember(turn, true)
    setTurns((state) => ({ ...state, [module]: [...history.slice(-11), turn] }))
    void track(turn, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        conversationId: turn.conversationId, requestId: turn.requestId,
        previousRequestId, module, prompt, preferences,
        timelineEdit, draftProposal,
        ...(continuation ? { videoGeneration: continuation }
          : generation && 'contentKind' in generation ? { videoGeneration: generation }
            : generation && ('presetId' in generation || 'audioTrack' in generation || 'instrumental' in generation || 'negativePrompt' in generation || ('profileId' in generation && generation.profileId === 'sonus_foley_v1')) ? { audioGeneration: generation } : { generation }),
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
