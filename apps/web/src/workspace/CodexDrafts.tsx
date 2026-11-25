import { useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation, type DraftProposal } from '../useCodexConversation'
import { Feedback } from './Shared'
import { useWorkspaceResource } from './api'
import type { ProjectDetail } from './types'

export function CodexDrafts({ detail }: { detail: ProjectDetail }) {
  const { project, scenes } = detail
  const [open, setOpen] = useState(false)
  const [prompt, setPrompt] = useState('')
  const [approved, setApproved] = useState(false)
  const [kind, setKind] = useState<'plan' | 'revision'>('plan')
  const [target, setTarget] = useState('')
  const bridge = useCapabilities()
  const drafts = useWorkspaceResource<{ items: DraftProposal[] }>(open
    ? `/v1/codex/projects/${project.id}/drafts` : null)
  const chat = useCodexConversation((result) => {
    if (result.draftResult) drafts.reload()
    setPrompt((value) => value.trim() === result.prompt ? '' : value)
  }, bridge.markUnavailable, `rascunhos-${project.id}`)
  const turn = chat.turns.cinema.at(-1)
  const eligible = scenes.filter((scene) => !scene.archivedAt
    && (!scene.episodeId || detail.episodes.some((episode) => episode.id === scene.episodeId && !episode.archivedAt)))
  const choices = kind === 'plan' ? eligible.map((scene) => ({ id: scene.id, title: scene.title }))
    : detail.takes.flatMap((take) => {
      const scene = eligible.find((item) => item.id === take.sceneId)
      return scene && !take.archivedAt ? [{ id: take.id, title: `${scene.title} · ${take.title}` }] : []
    })
  const ready = !project.archivedAt && choices.some((item) => item.id === target)
    && bridge.state.status === 'available' && !chat.active && turn?.status !== 'unconfirmed'

  return <details className="workspace-panel" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Propor plano ou revisão</summary>
    <form className="cinema-request" onSubmit={(event) => {
      event.preventDefault()
      if (!ready || !approved || !prompt.trim()) return
      chat.send('cinema', prompt.trim(), {}, undefined, undefined, undefined, {
        projectId: project.id, userApproval: true, ...(kind === 'plan' ? { sceneId: target } : { takeId: target }),
      })
      setApproved(false)
    }}>
      <label className="field">Tipo de rascunho
        <select value={kind} disabled={!!chat.active || !!project.archivedAt} onChange={(event) => {
          setKind(event.target.value === 'revision' ? 'revision' : 'plan'); setTarget(''); setApproved(false)
        }}>
          <option value="plan">Plano para uma cena</option>
          <option value="revision">Revisão de take</option>
        </select>
      </label>
      <label className="field">{kind === 'plan' ? 'Cena do plano' : 'Take para revisão'}
        <select value={target} disabled={!choices.length || !!chat.active || !!project.archivedAt}
          onChange={(event) => { setTarget(event.target.value); setApproved(false) }}>
          <option value="">Selecione {kind === 'plan' ? 'uma cena' : 'um take'}</option>
          {choices.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select>
      </label>
      {!choices.length && !project.archivedAt && <p className="item-meta">Adicione {kind === 'plan' ? 'uma cena' : 'um take'} na aba Estrutura.</p>}
      <label className="field">Pedido de rascunho
        <textarea rows={3} maxLength={4000} value={prompt} disabled={!!project.archivedAt || !!chat.active}
          placeholder="Proponha um plano de abertura para a cena da oficina."
          onChange={(event) => { setPrompt(event.target.value); setApproved(false) }} />
      </label>
      <label className="archive-filter">
        <input type="checkbox" checked={approved} disabled={!ready || !prompt.trim()}
          onChange={(event) => setApproved(event.target.checked)} />
        Autorizar um rascunho para a seleção
      </label>
      <div className="workspace-actions">
        <button className="btn-primary" type="submit" disabled={!ready || !approved || !prompt.trim()}>Enviar ao Codex</button>
        {turn && chat.active && <button className="workspace-button" type="button" disabled={chat.canceling}
          onClick={() => void chat.cancel(turn)}>Cancelar pedido</button>}
        {turn?.status === 'unconfirmed' && !chat.active && <button className="workspace-button" type="button"
          onClick={() => chat.recover(turn)}>Consultar pedido</button>}
      </div>
      {bridge.state.status === 'available' && <p className="item-meta">O envio pode consumir cota da conta ChatGPT deste computador.</p>}
      <Feedback loading={bridge.state.status === 'checking'} error={['unavailable', 'error'].includes(bridge.state.status)
        ? 'A ponte do Codex está indisponível.' : undefined} onRetry={bridge.retry} />
    </form>
    <div aria-live="polite">
      {turn?.text && <p>{turn.text}</p>}
      {turn?.draftResult && <p role="status">Rascunho salvo.</p>}
      {turn?.error && !turn.draftResult && <Feedback error={turn.error === 'CODEX_STATUS_UNCONFIRMED'
        ? 'Consulte o pedido para recuperar seu estado.' : 'O ARTIFEX não confirmou um rascunho para este pedido.'} />}
      {chat.active && <p className="item-meta">Codex está trabalhando…</p>}
    </div>
    <Feedback loading={drafts.loading} error={drafts.error} onRetry={drafts.reload} />
    {drafts.data?.items.map((draft) => <details key={draft.proposalId}>
      <summary>{draft.title} · {draft.action === 'shot.draft' ? 'Plano' : 'Revisão de take'}</summary>
      <p>{draft.direction}</p>
    </details>)}
  </details>
}
