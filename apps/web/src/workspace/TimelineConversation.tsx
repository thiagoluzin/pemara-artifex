import { useTextDraft } from '../drafts'
import { useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import { apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { BackgroundRepairEditor } from './BackgroundRepairPanel'
import { GenerationJobCard } from './GenerationJobs'
import { useGenerationJob } from './useGenerationJob'
import type { CinemaProfile, GenerationJob } from './generation'
import { Feedback } from './Shared'
import { formatTime } from './timelineTypes'
import type { CinemaBoardData, Clip, ContentKind, Timeline } from './timelineTypes'
import type { Asset, Page, ProjectDetail } from './types'

const ERRORS: Record<string, string> = {
  TIMELINE_EDIT_NOT_APPLIED: 'O Codex encerrou o pedido sem registrar uma revisão.',
  TIMELINE_REVISION_CONFLICT: 'A montagem mudou. Abra a revisão atual antes de enviar novamente.',
  CODEX_BUSY: 'O Codex já está respondendo a outro pedido.',
  CODEX_LOGIN_REQUIRED: 'Entre no Codex para enviar o pedido.',
  CODEX_REQUEST_UNKNOWN: 'A sessão do pedido mudou. Confira a revisão na montagem.',
  CODEX_TURN_INTERRUPTED: 'O ARTIFEX foi reiniciado durante este pedido. Confira a revisão e as gerações do projeto.',
  CODEX_TIMEOUT: 'O Codex excedeu o tempo de resposta. Confira a revisão e as gerações do projeto.',
}

export function TimelineConversation({ detail, timeline, selected, writable, initialRepair, changed, select, backgroundJobs, simple }: {
  simple?: boolean
  detail: ProjectDetail; timeline: Timeline; selected?: Clip; writable: boolean
  initialRepair?: boolean
  backgroundJobs: GenerationJob[]
  changed: (previousRevision: number) => void
  select: (id: string) => void
}) {
  const [approvalScope, setApprovalScope] = useState('')
  const [mode, setMode] = useState<'edit' | 'repair' | 'continue' | 'retake'>(initialRepair ? 'repair' : 'edit')
  const [prompt, setPrompt] = useTextDraft(['editar', timeline.projectId, timeline.id, timeline.revision, selected?.id, mode].join('/'))
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [contentKind, setContentKind] = useState<ContentKind | ''>('')
  const [guideId, setGuide] = useState('')
  const [guideFrame, setGuideFrame] = useState(62)
  const [takeId, setTake] = useState('')
  const [submittedTake, setSubmittedTake] = useState<{ id: string; parentVersionId?: string }>()
  const [linked, setLinked] = useState('')
  const repair = mode === 'repair'
  const renders = mode === 'continue' || mode === 'retake'
  const retake = mode === 'retake'
  const media = timeline.assets.find((asset) => asset.id === selected?.assetId)
  const capabilities = useCapabilities()
  const video = useWorkspaceResource<{ cinemaGeneration?: { status: string; profile?: CinemaProfile; guideReady?: boolean } }>(
    renders ? '/v1/capabilities' : null)
  const anchors = useWorkspaceResource<Page<Asset>>(renders
    ? apiUrl('/v1/assets', { projectId: timeline.projectId, kind: 'image', limit: 100 }) : null)
  const board = useWorkspaceResource<CinemaBoardData>(retake && selected?.takeVersionId
    ? `/v1/projects/${timeline.projectId}/cinema` : null)
  const chat = useCodexConversation((turn) => {
    if (turn.timelineResult) changed(turn.timelineResult.previousRevision)
    setPrompt((value) => value.trim() === turn.prompt ? '' : value)
  }, capabilities.markUnavailable, `montagem-${timeline.projectId}`)
  const turn = chat.turns.cinema.at(-1)
  const job = useGenerationJob(turn?.jobId)
  const action = useWorkspaceAction()
  const resultId = job.data?.receipt?.artifactId
  const ready = capabilities.state.status === 'available'
  const videoReady = video.data?.cinemaGeneration?.status === 'available'
  const profile = video.data?.cinemaGeneration?.profile
  const guideReady = video.data?.cinemaGeneration?.guideReady === true
  const eligibleAnchors = anchors.data?.items.filter((asset) =>
    asset.width && asset.height && Math.abs(asset.width / asset.height - 16 / 9) <= 0.03) ?? []
  const guide = retake && guideReady && guideId && guideId !== first && guideId !== last
    ? { assetId: guideId, frame: guideFrame } : undefined
  const parent = retake ? board.data?.versions.find((version) => version.id === selected?.takeVersionId) : undefined
  const destination = parent?.takeId ?? takeId
  const compatible = media?.kind === 'video' && media.width === profile?.width && media.height === profile?.height
    && media.durationSeconds != null && !!profile && media.durationSeconds <= profile.frames / profile.fps + 0.001
  const takes = detail.takes.filter((take) => !take.archivedAt && detail.scenes.some((scene) => scene.id === take.sceneId && !scene.archivedAt))
  const able = writable && (renders
    ? videoReady && takes.some((take) => take.id === destination) && !!first && !!last && first !== last && !!contentKind
      && (!retake || (compatible && (!selected?.takeVersionId || !!parent) && (!guideId || !!guide)))
    : !!selected)
  const scope = JSON.stringify([mode, timeline.id, timeline.revision, selected?.id, destination, first, last, contentKind, guide, prompt.trim()])
  const approved = approvalScope === scope
  const opening = timeline.openingStill

  async function cutOpening() {
    if (!opening || !writable || chat.active) return
    const result = await action.json<Timeline>(`/v1/projects/${timeline.projectId}/timeline`, 'PATCH', {
      expectedRevision: timeline.revision,
      operations: [{ op: 'cut_opening_still', clipId: opening.nextClipId }],
    })
    if (result) {
      select(opening.nextClipId)
      changed(timeline.revision)
    }
  }

  return <section className="workspace-panel cinema-conversation" aria-label="Continuação e edição">
    <header><h2>{simple ? 'O que você quer mudar?' : 'Continuação e edição'}</h2></header>
    {!simple && <div className="workspace-tabs" role="group" aria-label="Ações de edição">
      <button type="button" className="workspace-tab" aria-pressed={mode === 'edit'} disabled={!!chat.active}
        onClick={() => { setMode('edit'); setApprovalScope('') }}>Editar clipe</button>
      <button type="button" className="workspace-tab" aria-pressed={repair} disabled={!!chat.active}
        onClick={() => { setMode('repair'); setApprovalScope('') }}>Corrigir mancha no fundo</button>
      <button type="button" className="workspace-tab" aria-pressed={retake} disabled={!!chat.active}
        onClick={() => { setMode('retake'); setApprovalScope('') }}>Refazer take</button>
      <button type="button" className="workspace-tab" aria-pressed={mode === 'continue'} disabled={!!chat.active}
        onClick={() => { setMode('continue'); setApprovalScope('') }}>Gerar continuação</button>
    </div>}
    {repair ? <BackgroundRepairEditor timeline={timeline} selected={selected} writable={writable}
      jobs={backgroundJobs} select={select} changed={changed} /> : <>
    {mode !== 'continue' && <p className="item-meta">{media ? `${media.filename} · revisão ${timeline.revision}` : 'Selecione um clipe na montagem.'}</p>}
    {mode === 'edit' && opening && <div className="workspace-actions">
      <p className="item-meta">Imagem fixa no início · {formatTime(opening.durationFrames, timeline.fps)}. O corte antecipa a faixa de vídeo. Voz, música e efeitos conservam suas posições.</p>
      <button type="button" className="workspace-button" disabled={!writable || action.busy || !!chat.active}
        onClick={() => void cutOpening()}>Retirar abertura fixa</button>
    </div>}
    <form className="cinema-request" onSubmit={(event) => {
      event.preventDefault()
      if (!able || !ready || !approved || !prompt.trim()) return
      if (mode === 'edit' && selected) {
        chat.send('cinema', prompt.trim(), {}, undefined, {
          projectId: timeline.projectId, timelineId: timeline.id, clipId: selected.id,
          expectedRevision: timeline.revision, userApproval: true,
        })
      } else if (renders && contentKind) {
        setSubmittedTake({ id: destination, parentVersionId: parent?.id })
        setLinked('')
        chat.send('cinema', prompt.trim(), {}, undefined, undefined, {
          projectId: detail.project.id, firstFrameAssetId: first, lastFrameAssetId: last,
          contentKind, automaticRetakes: 0, userApproval: true,
          ...(retake && media ? { candidateAssetId: media.id, retakeRequested: true, guide } : {}),
        })
      }
      setApprovalScope('')
    }}>
      {renders && (videoReady ? <fieldset className="cinema-request" disabled={!!chat.active || !writable}>
        {retake && <p className="item-meta">Descreva a mudança na atuação ou na imagem. O H3 usa os quadros do mesmo plano e entrega uma nova versão para você conferir.</p>}
        {retake && media && !compatible && <p className="item-meta">Selecione um clipe do perfil H3 Vídeo · Câmera fixa.</p>}
        <label className="field">Take de destino<select value={destination} disabled={!!parent} onChange={(event) => setTake(event.target.value)}>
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
              {eligibleAnchors.map((asset) =>
                <option key={asset.id} value={asset.id} disabled={asset.id === field.other || (retake && asset.id === guideId)}>{asset.filename}</option>)}
            </select>
          </label>)}
          <label className="field">Tipo de produção da continuação
            <select value={contentKind} onChange={(event) => setContentKind(event.target.value as ContentKind | '')}>
              <option value="">Selecione</option><option value="live_action">Live action</option>
              <option value="animation">Animação</option><option value="mixed">Mista</option>
            </select>
          </label>
        </div>
        {retake && (guideReady || guideId) && <details>
          <summary>Avançado</summary>
          <label className="field">Quadro intermediário
            <select aria-label="Quadro intermediário" value={guideId} onChange={(event) => setGuide(event.target.value)}>
              <option value="">Usar abertura e encerramento</option>
              {eligibleAnchors.filter((asset) => asset.id !== first && asset.id !== last).map((asset) =>
                <option key={asset.id} value={asset.id}>{asset.filename}</option>)}
            </select>
          </label>
          {guide && <label className="field">Posição do quadro intermediário
            <input type="number" min={1} max={122} step={1} value={guideFrame} onChange={(event) => {
              const frame = event.currentTarget.valueAsNumber
              if (Number.isInteger(frame) && frame >= 1 && frame <= 122) setGuideFrame(frame)
            }} />
          </label>}
          {guideId && !guideReady && <p className="item-meta">O perfil local de quadro intermediário está indisponível.</p>}
        </details>}
        {anchors.data && eligibleAnchors.length < 2 && <a className="workspace-button" href={`#biblioteca/${timeline.projectId}`}>Importar quadros do plano</a>}
        <Feedback error={anchors.error} onRetry={anchors.reload} />
        <Feedback error={board.error} onRetry={board.reload} />
      </fieldset> : <p className="item-meta">{video.loading ? 'Consultando o runtime de vídeo…' : 'A geração local de vídeo está indisponível neste runtime.'}</p>)}
      <label className="field">{simple ? 'Descreva a alteração' : 'Pedido ao Codex'}
        {media?.thumbnailUrl && <img className="edit-target" alt={'Editando ' + media.filename} src={media.thumbnailUrl} />}
        <textarea required value={prompt} rows={3} maxLength={4000} onChange={(event) => { setApprovalScope(''); setPrompt(event.target.value) }}
          placeholder={simple ? 'Exemplo: corte o primeiro segundo deste clipe.' : mode === 'edit' ? 'Retire a imagem fixa de abertura.' : retake ? 'Suavize a virada e retire o artefato acima do cabelo.' : 'Descreva o próximo movimento da cena.'} />
      </label>
      <label className="archive-filter" key={`${mode}-${selected?.id}-${timeline.revision}`}>
        <input type="checkbox" checked={approved} disabled={!able || !!chat.active} onChange={(event) => setApprovalScope(event.target.checked ? scope : '')} />
        {mode === 'edit' ? 'Autorizar uma nova revisão deste clipe' : 'Autorizar um vídeo H3 local com uso elevado de VRAM'}
      </label>
      <div className="workspace-actions">
        <button type="submit" className="btn-primary" disabled={!able || !ready || !approved || !!chat.active || !prompt.trim() || turn?.status === 'unconfirmed'}>{simple ? 'Aplicar alteração' : 'Enviar ao Codex'}</button>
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
    {turn?.jobId && (job.data ? <GenerationJobCard job={job.data} /> : <Feedback loading={job.loading} error={job.error} onRetry={job.reload} />)}
    {resultId && submittedTake && <button type="button" className="workspace-button"
      disabled={!!linked || action.busy} onClick={async () => {
        const result = await action.json<{ id: string }>(`/v1/projects/${detail.project.id}/cinema/takes/${submittedTake.id}/versions`,
          'POST', { assetId: resultId, jobId: turn?.jobId, parentVersionId: submittedTake.parentVersionId })
        if (result) setLinked(result.id)
      }}>{linked ? 'Nova versão vinculada ao take' : 'Vincular resultado ao take'}</button>}
    {linked && job.data?.receipt?.replacesAssetId && <p className="item-meta">Abra Cinema para comparar e aprovar a versão. Depois, selecione o clipe na montagem para substituir.</p>}
    <Feedback error={action.error?.message} />
    </>}
  </section>
}
