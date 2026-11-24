import { useState } from 'react'
import type { FormEvent } from 'react'
import type { OutlineItem, Scene, Take } from './types'

export interface OutlineValues { title: string; direction?: string; durationSeconds?: number }

interface Props<T extends OutlineItem> {
  kind: 'episódio' | 'cena' | 'take'
  title: string
  items: T[]
  selected: T | undefined
  select: (item?: T) => void
  save: (values: OutlineValues, item?: T) => Promise<boolean>
  patch: (item: T, change: { position: number } | { archived: boolean }) => void
  busy: boolean
  writable: boolean
  empty: string
}

export function OutlineColumn<T extends OutlineItem>({ kind, title, items, selected, select, save, patch, busy, writable, empty }: Props<T>) {
  const [editor, setEditor] = useState<'new' | 'edit' | null>(null)
  const index = items.findIndex((entry) => entry.id === selected?.id)
  const here = editor === 'edit' ? selected : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const values: OutlineValues = { title: String(data.get('title') ?? '').trim() }
    if (kind !== 'episódio') values.direction = String(data.get('direction') ?? '').trim()
    if (kind === 'cena') values.durationSeconds = Number(data.get('durationSeconds') || 0)
    if (await save(values, here)) setEditor(null)
  }

  return (
    <section className="workspace-panel outline-column" aria-label={title}>
      <div className="outline-heading">
        <h2>{title}</h2>
        {writable && <button type="button" className="workspace-button" onClick={() => setEditor(editor === 'new' ? null : 'new')}
          aria-expanded={editor === 'new'} disabled={busy}>Adicionar {kind}</button>}
      </div>
      {kind === 'episódio' && <button className="outline-entry" aria-pressed={!selected} type="button"
        onClick={() => { select(); setEditor(null) }}>Cenas avulsas</button>}
      {items.length ? (
        <ul className="outline-items">
          {items.map((item) => <li key={item.id}>
            <button type="button" className="outline-entry" aria-pressed={selected?.id === item.id} onClick={() => { select(item); setEditor(null) }}>
              <span>{item.title}</span>{item.archivedAt && <small>Arquivado</small>}
            </button>
          </li>)}
        </ul>
      ) : <p className="workspace-empty">{empty}</p>}
      {writable && selected && (
        <div className="outline-actions" role="group" aria-label={`Ações de ${selected.title}`}>
          {selected.archivedAt ? (
            <button type="button" className="workspace-button" disabled={busy} onClick={() => patch(selected, { archived: false })}>Restaurar {kind}</button>
          ) : (
            <>
              <button type="button" className="workspace-button" disabled={busy} onClick={() => setEditor(editor === 'edit' ? null : 'edit')}
                aria-expanded={editor === 'edit'}>Editar {kind}</button>
              <button type="button" className="workspace-button" disabled={busy || index < 1} aria-label={`Mover ${selected.title} para cima`}
                onClick={() => patch(selected, { position: items[index - 1].position })}>↑</button>
              <button type="button" className="workspace-button" disabled={busy || index < 0 || index === items.length - 1}
                aria-label={`Mover ${selected.title} para baixo`} onClick={() => patch(selected, { position: items[index + 1].position })}>↓</button>
              <button type="button" className="text-button" disabled={busy} onClick={() => { setEditor(null); patch(selected, { archived: true }) }}>Arquivar {kind}</button>
            </>
          )}
        </div>
      )}
      {writable && editor && (editor === 'new' || (here && !here.archivedAt)) && (
        <form key={`${editor}-${here?.id ?? ''}`} className="workspace-form" aria-label={`${editor === 'new' ? 'Adicionar' : 'Editar'} ${kind}`}
          onSubmit={(event) => void submit(event)}>
          <fieldset disabled={busy}>
            <label className="field">Título de {kind}<input name="title" required maxLength={160} defaultValue={here?.title} /></label>
            {kind !== 'episódio' && <label className="field">Direção<textarea name="direction" rows={2} maxLength={4000}
              defaultValue={(here as Scene | Take | undefined)?.direction} /></label>}
            {kind === 'cena' && <label className="field">Duração prevista em segundos<input name="durationSeconds" type="number"
              min={0} max={86400} step="any" defaultValue={(here as Scene | undefined)?.durationSeconds || undefined} /></label>}
            <button type="submit" className="btn-primary">{editor === 'new' ? `Criar ${kind}` : `Salvar ${kind}`}</button>
          </fieldset>
        </form>
      )}
    </section>
  )
}
