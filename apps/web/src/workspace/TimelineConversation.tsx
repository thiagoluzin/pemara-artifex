import { useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import { apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { ActiveGeneration } from './GenerationJobs'
import type { GenerationJob } from './generation'
import { Feedback } from './Shared'
import type { Clip, ContentKind, Timeline } from './timelineTypes'
import type { Asset, Page, ProjectDetail } from './types'

const ERRORS: Record<string, string> = {
  TIMELINE_EDIT_NOT_APPLIED: 'O Codex encerrou o pedido sem registrar uma revisão.',
  TIMELINE_REVISION_CONFLICT: 'A montagem mudou. Abra a revisão atual antes de enviar novamente.',
  CODEX_BUSY: 'O Codex já está respondendo a outro pedido.',
  CODEX_LOGIN_REQUIRED: 'Entre no Codex para enviar o pedido.',
  CODEX_REQUEST_UNKNOWN: 'A sessão do pedido mudou. Confira a revisão na montagem.',
}

export function TimelineConversation({ detail, timeline, selected, writable, changed }: {
  detail: ProjectDetail; timeline: Timeline; selected?: Clip; writable: boolean
  changed: (previousRevision: number) => void
}) {
  const [prompt, setPrompt] = useState('')
  const [approvalScope, setApprovalScope] = useState('')
  const [mode, setMode] = useState<'edit' | 'continue'>('edit')
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [contentKind, setContentKind] = useState<ContentKind | ''>('')
  const [takeId, setTake] = useState('')
  const [submittedTake, setSubmittedTake] = useState('')
  const [linked, setLinked] = useState('')
  const capabilities = useCapabilities()
  const video = useWorkspaceResource<{ cinemaGeneration?: { status: string } }>(mode === 'continue' ? '/v1/capabilities' : null)
  const anchors = useWorkspaceResource<Page<Asset>>(mode === 'continue'
    ? apiUrl('/v1/assets', { projectId: detail.project.id, kind: 'image', limit: 100 }) : null)
  const chat = useCodexConversation((turn) => {
    if (turn.timelineResult) changed(turn.timelineResult.previousRevision)
    setPrompt((value) => value.trim() === turn.prompt ? '' : value)
  }, capabilities.markUnavailable)
  const turn = chat.turns.cinema.at(-1)
  const job = useWorkspaceResource<GenerationJob>(turn?.jobId ? `/v1/generations/${turn.jobId}` : null)
  const action = useWorkspaceAction()
  const resultId = job.data?.receipt?.artifactId
  const ready = capabilities.state.status === 'available'
  const videoReady = video.data?.cinemaGeneration?.status === 'available'
  const able = mode === 'edit' ? writable && !!selected : writable && videoReady && !!takeId && !!first && !!last && !!contentKind
  const takes = detail.takes.filter((take) => !take.archivedAt && detail.scenes.some((scene) => scene.id === take.sceneId && !scene.archivedAt))
  const media = timeline.assets.find((asset) => asset.id === selected?.assetId)
  const scope = JSON.stringify([mode, timeline.id, timeline.revision, selected?.id, takeId, first, last, contentKind, prompt.trim()])
  const approved = approvalScope === scope

  return <section className="workspace-panel cinema-conversation" aria-label="Continuação e edição">
    <header><h2>Continuação e edição</h2></header>
    <div className="workspace-tabs" role="group" aria-label="Operação do Codex">
      <button type="button" className="workspace-tab" aria-pressed={mode === 'edit'} disabled={!!chat.active}
        onClick={() => { setMode('edit'); setApprovalScope('') }}>Editar clipe</button>
      <button type="button" className="workspace-tab" aria-pressed={mode === 'continue'} disabled={!!chat.active}
        onClick={() => { setMode('continue'); setApprovalScope('') }}>Gerar continuação</button>
    </div>
    {mode === 'edit' && <p className="item-meta">{media ? `${media.filename} · revisão ${timeline.revision}` : 'Selecione um clipe da montagem para editar.'}</p>}
    <form className="cinema-request" onSubmit={(event) => {
      event.preventDefault()
      if (!able || !ready || !approved || !prompt.trim()) return
      if (mode === 'edit' && selected) {
        chat.send('cinema', prompt.trim(), {}, undefined, {
          projectId: timeline.projectId, timelineId: timeline.id, clipId: selected.id,
          expectedRevision: timeline.revision, userApproval: true,
        })
      } else if (mode === 'continue' && contentKind) {
        setSubmittedTake(takeId)
        setLinked('')
        chat.send('cinema', prompt.trim(), {}, undefined, undefined, {
          projectId: detail.project.id, firstFrameAssetId: first, lastFrameAssetId: last,
          contentKind, automaticRetakes: 0, userApproval: true,
        })
      }
      setApprovalScope('')
    }}>
      {mode === 'continue' && (videoReady ? <fieldset className="cinema-request" disabled={!!chat.active || !writable}>
        <label className="field">Take de destino<select value={takeId} onChange={(event) => setTake(event.target.value)}>
          <option value="">Selecione um take do projeto</option>
          {takes.map((take) => <option key={take.id} value={take.id}>{take.title}</option>)}
        </select></label>
        <div className="cinema-form">
          {([
            { label: 'Quadro de abertura', value: first, other: last, set: setFirst },
            { label: 'Quadro final', value: last, other: first, set: setLast },
          ]).map((field) => <label className="field" key={field.label}>{field.label}
            <select aria-label={field.label} value={field.value} onChange={(event) => field.set(event.target.value)}>
              <option value="">Selecione uma imagem</option>
              {anchors.data?.items.filter((asset) => asset.width && asset.height && Math.abs(asset.width / asset.height - 16 / 9) <= 0.03).map((asset) =>
                <option key={asset.id} value={asset.id} disabled={asset.id === field.other}>{asset.filename}</option>)}
            </select>
          </label>)}
          <label className="field">Tipo de produção da continuação
            <select value={contentKind} onChange={(event) => setContentKind(event.target.value as ContentKind | '')}>
              <option value="">Selecione</option><option value="live_action">Live action</option>
              <option value="animation">Animação</option><option value="mixed">Mista</option>
            </select>
          </label>
        </div>
        <Feedback error={anchors.error} onRetry={anchors.reload} />
      </fieldset> : <p className="item-meta">{video.loading ? 'Consultando o runtime de vídeo…' : 'A geração local de vídeo está indisponível neste runtime.'}</p>)}
      <label className="field">Pedido ao Codex
        <textarea required value={prompt} rows={3} maxLength={4000} onChange={(event) => setPrompt(event.target.value)}
          placeholder={mode === 'edit' ? 'Corte o primeiro segundo deste clipe.' : 'Descreva o próximo movimento da cena.'} />
      </label>
      <label className="archive-filter" key={`${mode}-${selected?.id}-${timeline.revision}`}>
        <input type="checkbox" checked={approved} disabled={!able || !!chat.active} onChange={(event) => setApprovalScope(event.target.checked ? scope : '')} />
        {mode === 'edit' ? 'Autorizar uma nova revisão deste clipe' : 'Autorizar um vídeo H3 local com uso elevado de VRAM'}
      </label>
      <div className="workspace-actions">
        <button type="submit" className="btn-primary" disabled={!able || !ready || !approved || !!chat.active || !prompt.trim() || turn?.status === 'unconfirmed'}>Enviar ao Codex</button>
        {turn && chat.active && <button type="button" className="workspace-button" disabled={chat.canceling} onClick={() => void chat.cancel(turn)}>Cancelar pedido</button>}
        {turn?.status === 'unconfirmed' && <button type="button" className="workspace-button" onClick={() => chat.recover(turn)}>Consultar pedido</button>}
      </div>
      {ready && <p className="item-meta">O envio usa a conta ChatGPT deste computador e pode consumir sua cota.</p>}
    </form>
    {!ready && <p className="item-meta">{capabilities.state.status === 'checking' ? 'Consultando o Codex…' : 'Codex indisponível nesta sessão.'}{' '}
      {capabilities.state.status !== 'checking' && <button type="button" className="workspace-button" onClick={capabilities.retry}>Verificar conexão</button>}</p>}
    {turn && <div aria-live="polite" className="cinema-reply">
      {turn.text && <p>{turn.text}</p>}
      {turn.timelineResult && <p role="status">Revisão {turn.timelineResult.revision} registrada. A revisão {turn.timelineResult.previousRevision} está disponível para comparação.</p>}
      {turn.error && <p role="alert">{ERRORS[turn.error] ?? 'O ARTIFEX não confirmou o pedido. Confira a sessão e a revisão.'}</p>}
      {chat.active && <p className="item-meta">Codex está trabalhando…</p>}
    </div>}
    {turn?.jobId && <ActiveGeneration jobId={turn.jobId} />}
    {turn?.jobId && submittedTake && !resultId && <button type="button" className="workspace-button" onClick={job.reload}>Verificar saída para vincular ao take</button>}
    {resultId && submittedTake && <button type="button" className="workspace-button"
      disabled={!!linked || action.busy} onClick={async () => {
        const result = await action.json<{ id: string }>(`/v1/projects/${detail.project.id}/cinema/takes/${submittedTake}/versions`,
          'POST', { assetId: resultId, jobId: turn?.jobId })
        if (result) setLinked(result.id)
      }}>{linked ? 'Nova versão vinculada ao take' : 'Vincular resultado ao take'}</button>}
    <Feedback error={action.error?.message} />
  </section>
}
