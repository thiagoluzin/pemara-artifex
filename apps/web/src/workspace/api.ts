import { useCallback, useEffect, useRef, useState } from 'react'
import { observeSessionResponse, onSessionRestored } from '../remoteSession'
import type { Asset } from './types'

export class WorkspaceApiError extends Error {
  constructor(readonly status: number, readonly code: string, message: string, readonly details?: {assetId?: string}) {
    super(message)
  }
}

export function errorMessage(error: unknown) {
  return error instanceof WorkspaceApiError ? error.message : 'A API local está indisponível. Verifique a conexão e tente novamente.'
}

export function apiUrl(path: string, params: Record<string, string | number | null | undefined> = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') query.set(key, String(value))
  })
  return query.size ? `${path}?${query}` : path
}

const inflightGets = new Map<string, Promise<unknown>>()

function raceSignal<T>(promise: Promise<T>, signal?: AbortSignal | null): Promise<T> {
  if (!signal) return promise
  if (signal.aborted) {
    return Promise.reject(signal.reason ?? new DOMException('Aborted', 'AbortError'))
  }
  return new Promise<T>((resolve, reject) => {
    const onAbort = () => {
      reject(signal.reason ?? new DOMException('Aborted', 'AbortError'))
    }
    signal.addEventListener('abort', onAbort, { once: true })
    promise.then(
      (value) => {
        signal.removeEventListener('abort', onAbort)
        resolve(value)
      },
      (error) => {
        signal.removeEventListener('abort', onAbort)
        reject(error)
      },
    )
  })
}

async function fetchJson<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(path, { cache: 'no-store', ...options })
  if (response.status === 204 && response.ok) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    observeSessionResponse(response.status, body)
    throw new WorkspaceApiError(response.status, body?.error?.code ?? 'LOCAL_API_ERROR',
      body?.error?.message ?? 'A operação falhou. Tente novamente.', body?.error?.details)
  }
  if (body === null) throw new Error('Resposta vazia da API local')
  return body as T
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const canDedup = method === 'GET' && !options.headers && !options.body
  if (canDedup) {
    const existing = inflightGets.get(path)
    if (existing) return raceSignal(existing as Promise<T>, options.signal)

    const shared = fetchJson<T>(path, { signal: AbortSignal.timeout(10000) })
    inflightGets.set(path, shared)
    shared
      .finally(() => {
        if (inflightGets.get(path) === shared) inflightGets.delete(path)
      })
      .catch(() => undefined)
    return raceSignal(shared, options.signal)
  }
  return fetchJson<T>(path, options)
}

export async function uploadReference(projectId: string, file: File, requestId: string) {
  let image: Asset
  try {
    image = await apiRequest<Asset>(apiUrl('/v1/assets', { projectId, requestId, filename: file.name }), {
      method: 'POST', body: file, headers: { 'Content-Type': file.type || 'application/octet-stream' },
    })
  } catch (error) {
    if (!(error instanceof WorkspaceApiError) || error.code !== 'ASSET_DUPLICATE' || !error.details?.assetId) throw error
    image = await apiRequest<Asset>('/v1/assets/' + error.details.assetId)
  }
  if (image.kind !== 'image' || image.projectId !== projectId || image.archivedAt) {
    throw new WorkspaceApiError(409, 'INVALID_REFERENCE', 'Escolha outra foto. Esta imagem não está disponível aqui.')
  }
  return image
}

export async function extractVideoFrame(videoId: string, frame: number | 'last', requestId: string, projectId: string | null) {
  let asset: Asset
  try {
    asset = await apiRequest<Asset>(`/v1/assets/${videoId}/frames`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ frame, requestId }),
    })
  } catch (error) {
    if (!(error instanceof WorkspaceApiError) || error.code !== 'ASSET_DUPLICATE' || !error.details?.assetId) throw error
    asset = await apiRequest<Asset>(`/v1/assets/${error.details.assetId}`)
  }
  if (asset.projectId !== projectId || asset.kind !== 'image' || asset.archivedAt) {
    throw new WorkspaceApiError(409, 'FRAME_SCOPE_MISMATCH', 'O quadro não está disponível na biblioteca deste projeto.')
  }
  return asset
}

export function useWorkspaceResource<T>(url: string | null) {
  const [state, setState] = useState<{ url: string; data?: T; error?: string }>()
  const [reloading, setReloading] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const reload = useCallback(() => setAttempt((current) => current + 1), [])

  useEffect(() => url ? onSessionRestored(reload) : undefined, [reload, url])

  useEffect(() => {
    if (!url) {
      setReloading(false)
      return
    }
    const controller = new AbortController()
    setReloading(true)
    async function load(path: string) {
      for (let remaining = 1; remaining >= 0; remaining -= 1) {
        try {
          const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10000)])
          const data = await apiRequest<T>(path, { signal })
          if (!controller.signal.aborted) {
            setState({ url: path, data })
            setReloading(false)
          }
          return
        } catch (error) {
          if (controller.signal.aborted) return
          const rejected = error instanceof WorkspaceApiError && error.status < 500
          if (rejected || !remaining) {
            setState((previous) => {
              if (previous?.url === path && previous.data !== undefined) {
                if (error instanceof WorkspaceApiError && error.code === 'MAESTRO_LOGIN_REQUIRED') return previous
                return { url: path, data: previous.data, error: errorMessage(error) }
              }
              return { url: path, error: errorMessage(error) }
            })
            setReloading(false)
            return
          }
        }
      }
    }
    void load(url)
    return () => controller.abort()
  }, [url, attempt])

  const current = state?.url === url ? state : undefined
  return { data: current?.data, error: current?.error, loading: !!url && !current, reloading, snapshot: current, reload }
}

export function usePolling(enabled: boolean, reload: () => void, intervalMs: number, busy = false) {
  useEffect(() => {
    if (!enabled || busy) return
    let timer: number | undefined
    function schedule() {
      window.clearTimeout(timer)
      if (document.visibilityState === 'hidden') return
      timer = window.setTimeout(reload, intervalMs)
    }
    function handleVisibility() {
      if (document.visibilityState === 'visible') reload()
      else window.clearTimeout(timer)
    }
    schedule()
    document.addEventListener('visibilitychange', handleVisibility)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', handleVisibility)
    }
  }, [enabled, reload, intervalMs, busy])
}

export function useWorkspaceAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<WorkspaceApiError>()
  const pending = useRef(false)
  const retry = useRef<{ key: string; id: string } | undefined>(undefined)

  async function run<T>(key: string, send: (requestId: string) => Promise<T>): Promise<T | undefined> {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setError(undefined)
    const attempt = retry.current?.key === key ? retry.current : { key, id: crypto.randomUUID() }
    try {
      const result = await send(attempt.id)
      retry.current = undefined
      return result
    } catch (error) {
      const known = error instanceof WorkspaceApiError ? error : undefined
      retry.current = !known || known.status >= 500 || known.status === 408 ? attempt : undefined
      setError(known ?? new WorkspaceApiError(0, 'NETWORK', errorMessage(error)))
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  function json<T>(path: string, method: 'POST' | 'PATCH', payload: Record<string, unknown>) {
    return run<T>(`${method} ${path} ${JSON.stringify(payload)}`, (requestId) => apiRequest(path, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...payload, requestId }),
    }))
  }

  return { busy, error, run, json }
}
