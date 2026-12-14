import { prepareDrafts } from './drafts'

const EXPIRED = 'artifex:maestro-expired'
const RESTORED = 'artifex:maestro-restored'
let expired = false

export function observeSessionResponse(status: number, body: { error?: { code?: unknown } } | null) {
  if (status === 401 && body?.error?.code === 'MAESTRO_LOGIN_REQUIRED' && !expired) {
    expired = true
    window.dispatchEvent(new Event(EXPIRED))
  }
}

export function sessionExpired() {
  return expired
}

export function subscribeSession(change: () => void) {
  window.addEventListener(EXPIRED, change)
  window.addEventListener(RESTORED, change)
  return () => {
    window.removeEventListener(EXPIRED, change)
    window.removeEventListener(RESTORED, change)
  }
}

export function onSessionRestored(change: () => void) {
  window.addEventListener(RESTORED, change)
  return () => window.removeEventListener(RESTORED, change)
}

export async function verifySession() {
  const response = await fetch('/v1/health', { cache: 'no-store', signal: AbortSignal.timeout(10000) })
  if (!response.ok) return false
  await prepareDrafts()
  expired = false
  window.dispatchEvent(new Event(RESTORED))
  return true
}
