import { useState } from 'react'

const remote = location.hostname === 'artifex.pemaratech.com.br'
let owner = remote ? '' : 'local'
export async function prepareDrafts() {
  if (!remote) return
  const response = await fetch('/draft-scope', { cache: 'no-store', signal: AbortSignal.timeout(8000) })
  if (!response.ok || response.redirected) throw Error()
  const { scope } = await response.json()
  if (typeof scope !== 'string' || !/^[a-f0-9]{64}$/.test(scope)) throw Error()
  if (owner && owner !== scope) {
    location.reload()
    throw Error()
  }
  owner = scope
}
export function draftKey(name: string) {
  return 'artifex:v2:' + owner + ':' + name
}

// Only drafts, never authorizations.
const memory = new Map<string, string>()
export function readDraft(key: string) {
  try { return memory.get(key) ?? localStorage.getItem(draftKey(key)) ?? '' }
  catch { return memory.get(key) ?? '' }
}
export function saveDraft(key: string, value: string) {
  memory.set(key, value)
  try {
    if (value) localStorage.setItem(draftKey(key), value)
    else localStorage.removeItem(draftKey(key))
    return true
  } catch { return false }
}

export function useTextDraft(key: string) {
  const [data, setData] = useState(() => ({ key, text: readDraft(key) }))
  if (data.key !== key) setData({ key, text: readDraft(key) })
  function change(next: string | ((old: string) => string)) {
    const text = typeof next === 'string' ? next : next(readDraft(key))
    saveDraft(key, text)
    setData({ key, text })
  }
  return [data.text, change] as const
}
