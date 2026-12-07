import { useState } from 'react'
import { usePolling, useWorkspaceAction, useWorkspaceResource } from './api'
import { Feedback } from './Shared'
import { formatTime } from './timelineTypes'
import type { ContentKind } from './timelineTypes'

type Sequence = { id: string; name: string; revision: number; frames: number; clips: number }
type FilmJob = { id: string; status: keyof typeof status; done: number; reused: number; revision: number; attempt: number; error?: string; media?: string }
type Film = { revision: number; sequences: Sequence[]; exports: FilmJob[] }
const status = { QUEUED: 'Na fila', RUNNING: 'Exportando', PAUSING: 'Interrompendo', PAUSED: 'Interrompida', FAILED: 'Falhou', COMPLETED: 'Concluída' }

export function FilmPanel({ projectId, revision, hasPicture, currentRevision, archived, refresh }: {
  projectId: string; revision: number; hasPicture: boolean; currentRevision: number; archived: boolean; refresh: () => void
}) {
  const url = `/v1/projects/${projectId}/film`
  const data = useWorkspaceResource<Film>(url)
  const action = useWorkspaceAction()
  const [name, setName] = useState('')
  const [kind, setKind] = useState<ContentKind | ''>('')
  const film = data.data
  const active = film?.exports.some(job => ['QUEUED', 'RUNNING', 'PAUSING'].includes(job.status)) ?? false
  usePolling(active, data.reload, 1000, data.reloading)
  if (!film) return <Feedback loading={data.loading} error={data.error} onRetry={data.reload} />
  const sequences = film.sequences
  const busy = archived || action.busy || data.reloading
  async function save(items: Sequence[]) {
    const result = await action.json(url, 'PATCH', { expectedRevision: film?.revision,
      sequences: items.map(({ id, name, revision }) => ({ id, name, revision })) })
    data.reload()
    return !!result
  }
  async function open(sourceRevision: number) {
    if (await action.json(`/v1/projects/${projectId}/timeline/restore`, 'POST', { sourceRevision, expectedRevision: currentRevision })) refresh()
  }
  function move(index: number, by: number) {
    const items = sequences.slice()
    items.splice(index + by, 0, ...items.splice(index, 1))
    void save(items)
  }
  return <section className="workspace-panel" aria-label="Montagem do filme">
    <details className="studio-disclosure"><summary>Organizar sequências do filme</summary>
    <p className="item-meta">Filme · revisão {film.revision} · {sequences.length} sequências · {formatTime(sequences.reduce((sum, s) => sum + s.frames, 0), 24)}</p>
    <form className="cinema-form" onSubmit={async e => {
      e.preventDefault()
      if (await save([...sequences, { id: crypto.randomUUID(), name: name.trim(), revision, clips: 0, frames: 0 }])) setName('')
    }}>
      <label className="field">Nome da sequência<input value={name} onChange={e => setName(e.target.value)} maxLength={100} /></label>
      <button className="workspace-button" disabled={busy || !name.trim() || !hasPicture}>Adicionar revisão {revision} ao filme</button>
      <button type="button" className="workspace-button" disabled={busy || !hasPicture} onClick={() => void open(1)}>Abrir montagem inicial para nova sequência</button>
    </form>
    <ol>{sequences.map((s, i) => <li key={s.id}><strong>{s.name}</strong> · revisão {s.revision} · {s.clips} clipes · {formatTime(s.frames, 24)}
      <div className="workspace-actions">
        <button className="workspace-button" disabled={busy} onClick={() => void open(s.revision)}>Editar {s.name}</button>
        <button className="workspace-button" disabled={busy || !hasPicture || revision === s.revision} onClick={() => void save(sequences.map(item => item.id === s.id ? { ...s, revision } : item))}>Usar revisão {revision} em {s.name}</button>
        <button className="workspace-button" disabled={busy || i === 0} onClick={() => move(i, -1)} aria-label={`Antecipar ${s.name}`}>Subir</button>
        <button className="workspace-button" disabled={busy || i === sequences.length - 1} onClick={() => move(i, 1)} aria-label={`Adiar ${s.name}`}>Descer</button>
        <button className="workspace-button" disabled={busy} onClick={() => void save(sequences.filter(item => item.id !== s.id))}>Retirar {s.name} do filme</button>
      </div></li>)}</ol>
    <div className="cinema-form"><label className="field">Tipo de produção do filme
      <select value={kind} onChange={e => setKind(e.target.value as ContentKind | '')}>
        <option value="">Selecione</option><option value="live_action">Live action</option><option value="animation">Animação</option><option value="mixed">Mista</option>
      </select></label>
      <button className="workspace-button" disabled={busy || !kind || !sequences.length} onClick={async () => {
        if (await action.json(url + '/exports', 'POST', { revision: film.revision, contentKind: kind })) data.reload()
      }}>Exportar filme inteiro</button>
    </div>
    </details>
    {film.exports.map(job => <div className="cinema-export-item" key={job.id}>
      <p role="status">Filme · {status[job.status]} · revisão {job.revision} · {job.done} {job.done === 1 ? 'sequência concluída' : 'sequências concluídas'} · {job.reused} {job.reused === 1 ? 'reaproveitada' : 'reaproveitadas'}{job.error ? ` · ${job.error}` : ''}</p>
      {['QUEUED', 'RUNNING', 'PAUSED', 'FAILED'].includes(job.status) && <button className="workspace-button" disabled={archived || action.busy} onClick={async () => {
        const resume = ['PAUSED', 'FAILED'].includes(job.status)
        if (await action.json(`${url}/exports/${job.id}/${resume ? 'resume' : 'pause'}`, 'POST', {})) data.reload()
      }}>{['PAUSED', 'FAILED'].includes(job.status) ? 'Retomar exportação do filme' : 'Interromper exportação do filme'}</button>}
      {job.media && <><video className="cinema-export-video" controls playsInline preload="none" src={job.media} aria-label="Filme completo" />
        <a className="workspace-button" href={job.media + '?download=true'}>Baixar filme completo</a></>}
    </div>)}
    <Feedback error={action.error?.message ?? data.error} onRetry={data.reload} />
  </section>
}
