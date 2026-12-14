import { useLayoutEffect, useState } from 'react'
import type { ModuleId } from '../types'
import type { ShotDraft } from './CinemaControls'
import type { ImageProfile } from '../workspace/generation'
import { readDraft, saveDraft } from '../drafts'

type Texts = Record<ModuleId, string>
type Ratio = ImageProfile['aspectRatio']
interface Draft {
  texts: Texts
  refs: string[]
  first: boolean
  orientation: ShotDraft['orientation']
  appearance: ShotDraft['contentKind']
  reference: string
  ratio: Ratio
}
function validId(id: unknown): id is string {
  return typeof id === 'string' && /^[0-9a-f-]{36}$/i.test(id)
}

// Restore the visible, editable part only. Never restore engines, approvals or submission flags.
function load(key: string): Draft | undefined {
  try {
    const row = JSON.parse(readDraft(key) || 'null')
    if (!row || !Array.isArray(row.refs) || !row.refs.every(validId) || row.refs.length > 12 ||
        (row.reference && !validId(row.reference)) || !['16:9','9:16'].includes(row.ratio) ||
        !['cinema','imago','sonus'].every(k => typeof row.texts[k] === 'string' && row.texts[k].length <= 24000) ||
        !['landscape','portrait'].includes(row.orientation) || !['','live_action','animation','mixed'].includes(row.appearance)) return
    return row
  } catch { return }
}

export function useCreationDraft(key: string, defaults: Texts, seed: ShotDraft, asset?: string, enabled = true) {
  const [saved] = useState(() => load(key))
  const [drafts, setDrafts] = useState<Texts>(saved?.texts ?? defaults)
  const [imageRatio, setImageRatio] = useState<Ratio>(saved?.ratio ?? '16:9')
  const [studioReference, setReference] = useState(saved?.reference ?? asset ?? '')
  const [studioShot, setShot] = useState<ShotDraft>(() => saved ? {
    ...seed, refs: saved.refs, mode: !saved.refs.length ? 'text' : saved.first && saved.refs.length === 1 ? 'first' : 'reference',
    orientation: saved.orientation, contentKind: saved.appearance,
  } : seed)
  const [stored, setStored] = useState(true)
  useLayoutEffect(() => {
    if (!enabled) return
    const refs = ['first','reference'].includes(studioShot.mode) ? studioShot.refs.filter(Boolean) : []
    const data: Draft = { texts: drafts, refs, first: studioShot.mode === 'first', orientation: studioShot.orientation,
      appearance: studioShot.contentKind, reference: studioReference, ratio: imageRatio }
    const empty = !refs.length && !studioReference && !Object.values(drafts).some(Boolean) && !studioShot.contentKind
    setStored(saveDraft(key, empty ? '' : JSON.stringify(data)))
  }, [drafts, enabled, imageRatio, key, studioReference, studioShot])
  return { drafts, setDrafts, imageRatio, setImageRatio, studioReference, setReference, studioShot, setShot, stored }
}
