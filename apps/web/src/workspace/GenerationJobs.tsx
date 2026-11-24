import { useEffect, useState } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import type { CinemaQuality, FrameSpan, GenerationJob, ImageProfile } from './generation'
import { STAGE_MESSAGES, STATUS_MESSAGES, TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'

const NOTE_LABELS = {
  slow_motion: 'Movimento lento preservado',
  uncertain_motion: 'Movimento discreto a conferir',
  preserved_hold: 'Pausa planejada preservada',
  unstable_background: 'Amostra do fundo a conferir',
}

const AUDIO_STATUS: Record<string, string> = {
  RUNNING: 'Gerando narração no Windows',
  VERIFYING: 'Verificando áudio e hash',
  COMPLETED: 'Narração registrada na biblioteca',
}

function gib(mib: number) {
  return (mib / 1024).toLocaleString('pt-BR', { maximumFractionDigits: 1 })
}

function timeSpan(span: FrameSpan, fps: string) {
  const [numerator, denominator = 1] = fps.split('/').map(Number)
  return span.map((frame) => (frame * denominator / numerator).toLocaleString('pt-BR', { maximumFractionDigits: 2 })).join(' a ') + ' s'
}

function CinemaReviewNotes({ review }: { review: CinemaQuality }) {
  if (!review.notes?.length) return null
  return <details className="generation-receipt">
    <summary>Observações da checagem</summary>
    <ul>
      {review.notes.map((note, index) => <li key={index}>
        {NOTE_LABELS[note.kind]} · {timeSpan(note.frames, review.fps)}
        {note.box && <span> · amostra {note.box.join(', ')} px</span>}
      </li>)}
    </ul>
  </details>
}

export function GenerationJobCard({ job }: { job: GenerationJob }) {
  const action = useWorkspaceAction()
  const [changed, setChanged] = useState<GenerationJob>()
  const current = changed && TERMINAL_JOBS.has(changed.status) && !TERMINAL_JOBS.has(job.status) ? changed : job
  const percent = current.status === 'COMPLETED' ? 100 : Math.min(99, Math.round((current.progress ?? 0) * 100))
  const live = current.live
  const thumbnail = current.receipt
  const video = current.mediaType === 'video'
  const audio = current.mediaType === 'audio'
  const repair = !!current.backgroundRepair
  const automatic = current.backgroundRepair?.automatic === true
  const rejection = current.rejectedAttempts?.at(-1)
  const rejected = rejection?.review
  const status = current.stage === 'BACKGROUND_NO_VERIFIED_CHANGE' ? 'Análise de fundo concluída'
    : automatic && current.receipt?.application?.status === 'APPLIED' ? `Fundo corrigido na revisão ${current.receipt.application.revision}`
    : automatic && current.receipt?.application?.status === 'STALE' ? 'Resultado ligado à versão anterior do clipe'
    : automatic && ['RUNNING', 'VERIFYING'].includes(current.status) ? 'Analisando o fundo do clipe'
    : repair && ['RUNNING', 'VERIFYING'].includes(current.status) ? 'Corrigindo o fundo na área marcada'
    : repair && current.status === 'COMPLETED' ? 'Correção pronta para conferir'
    : video && current.status === 'VERIFYING' ? 'Verificando movimento, luz e cor'
    : video && current.status === 'COMPLETED' ? 'Take disponível para revisão'
      : (audio ? AUDIO_STATUS[current.status] : undefined) ?? STATUS_MESSAGES[current.status] ?? current.status
  const canCancel = !TERMINAL_JOBS.has(current.status) && (automatic || audio || current.status !== 'VERIFYING') && !current.cancellationRequested && !changed?.cancellationRequested

  async function cancel() {
    const receipt = await action.run(`cancel ${job.jobId}`, () => apiRequest<GenerationJob>(`/v1/generations/${job.jobId}/cancel`, { method: 'POST' }))
    if (receipt) setChanged(receipt)
  }

  return (
    <article className="generation-job" aria-label={repair ? 'Correção local do fundo' : video ? 'Geração H3 Vídeo' : audio ? 'Geração de áudio' : 'Geração de imagem'}>
      <p className="panel-note" role="status" aria-label="Estado da geração">{status}</p>
      {audio && <p className="item-meta">Vozes do Windows · Português do Brasil</p>}
      {!video && !audio && <p className="item-meta">{current.engineId === 'qwen_image_21' ? 'Qwen-Image 2.1' : current.engineId === 'minimax_h3_image' ? 'MiniMax H3 Image' : current.engineId}</p>}
      <div className="generation-meter">
        <progress aria-label="Progresso da geração" value={percent} max={100} /><strong>{percent}%</strong>
      </div>
      {current.memory && <p className="item-meta">VRAM livre {gib(current.memory.vramFreeMiB)} GiB de {gib(current.memory.vramRequiredMiB)} GiB necessários · RAM livre {gib(current.memory.ramFreeMiB)} GiB de {gib(current.memory.ramRequiredMiB)} GiB necessários.</p>}
      {live?.total && <p className="item-meta">Amostragem · passo {live.step} de {live.total}</p>}
      {live?.preview && !thumbnail && <figure className="generation-live"><img src={live.preview} alt="Imagem parcial do motor durante a geração" /><figcaption>Prévia em formação</figcaption></figure>}
      {current.stage && STAGE_MESSAGES[current.stage] && <p className="panel-note">{STAGE_MESSAGES[current.stage]}</p>}
      {video && !repair && current.attempt && current.maxAttempts && <p className="item-meta">Tentativa {current.attempt} de {current.maxAttempts}</p>}
      {rejected && <p className="panel-note">Motivos da recusa anterior {[
        rejected.long_holds.length ? 'pausa acima de um segundo' : '',
        rejected.color_drifts.length ? 'mudança de luz ou cor' : '',
        rejected.pose_blends?.length ? 'sobreposição de poses' : '',
        rejected.opening_mismatch ? 'abertura diferente da referência' : '',
      ].filter(Boolean).join(' e ')}.</p>}
      {rejected?.opening_mismatch && <p className="item-meta">Divergência da abertura · {timeSpan(rejected.opening_mismatch.frames, rejected.fps)}</p>}
      {rejection?.correctionPrompt && <details className="generation-receipt">
        <summary>{rejection.retryScheduled ? 'Pedido de correção enfileirado' : 'Correção proposta pelo Cinema'}</summary>
        <p>{rejection.correctionPrompt}</p>
        {!!rejection.review.color_drifts.length && <ul>
          {rejection.review.color_drifts.map((drift, index) => <li key={index}>
            {drift.kind === 'luma' ? 'Mudança de brilho' : 'Mudança de cor'} · {timeSpan(drift.frames, rejection.review.fps)}
            {drift.box && <span> · amostra {drift.box.join(', ')} px</span>}
          </li>)}
        </ul>}
      </details>}
      {rejected && <CinemaReviewNotes review={rejected} />}
      {current.error && <p className="panel-note">{current.error.message}</p>}
      {canCancel && <button type="button" className="text-button" disabled={action.busy} onClick={() => void cancel()}>{repair ? 'Cancelar correção' : 'Cancelar geração'}</button>}
      {action.error && <Feedback error={action.error.message} />}
      {thumbnail && <>
        {video ? <video controls preload="metadata" src={thumbnail.previewUrl} poster={thumbnail.thumbnailUrl ?? undefined} className="generation-preview" aria-label={repair ? 'Prévia do fundo corrigido' : 'Take verificado pelo Cinema'} />
          : audio ? <>
            {thumbnail.audio && <div className="sonus-waveform" role="img" aria-label="Forma de onda da narração">
              {thumbnail.audio.waveform.map((peak, index) => <span key={index} style={{ height: `${Math.max(5, peak * 100)}%` }} />)}
            </div>}
            <audio className="sonus-player" src={thumbnail.previewUrl} controls preload="metadata" aria-label="Prévia da narração" />
            <div className="workspace-actions">
              <a className="workspace-button" href={`#biblioteca/${current.projectId}/audio/${thumbnail.artifactId}`}>Abrir na biblioteca</a>
              <a className="workspace-button" href={thumbnail.previewUrl} download={`Narracao-${current.jobId.slice(0, 8)}.wav`}>Baixar WAV</a>
            </div>
          </>
          : <a href={`#biblioteca/${current.projectId}`} className="generation-preview" aria-label="Abrir imagem na biblioteca">
          <img src={thumbnail.thumbnailUrl ?? undefined} alt="Prévia da imagem gerada" width="384" height="216" />
        </a>}
        {!!thumbnail.quality?.sourceReview.long_holds.length && <p className="item-meta">O Cinema encurtou as pausas e verificou o take editado.</p>}
        {thumbnail.quality && <CinemaReviewNotes review={thumbnail.quality.review} />}
        <details className="generation-receipt">
          <summary>Recibo de geração</summary>
          <dl className="asset-metadata">
            {!audio && <><dt>{video ? 'Quadro de saída' : 'Imagem de saída'}</dt><dd>{thumbnail.width} × {thumbnail.height}</dd></>}
            {thumbnail.audio && <><dt>Voz</dt><dd>{thumbnail.audio.voiceId === 'daniel' ? 'Microsoft Daniel' : 'Microsoft Maria'}</dd>
              <dt>Formato</dt><dd>WAV PCM 16 bits · {thumbnail.audio.sampleRate.toLocaleString('pt-BR')} Hz · mono</dd></>}
            {thumbnail.resize === 'lanczos' && <><dt>Geração nativa</dt><dd>{thumbnail.nativeWidth} × {thumbnail.nativeHeight} · saída com Lanczos</dd></>}
            {thumbnail.durationSeconds !== undefined && <><dt>Duração</dt><dd>{thumbnail.durationSeconds.toLocaleString('pt-BR', {maximumFractionDigits: 2})} s</dd></>}
            {thumbnail.seed !== null && <><dt>Seed</dt><dd>{thumbnail.seed}</dd></>}
            {thumbnail.engineVersion && <><dt>{audio ? 'Build do Windows' : 'ComfyUI'}</dt><dd>{thumbnail.engineVersion}</dd></>}
            <dt>SHA-256</dt><dd><code>{thumbnail.sha256}</code></dd>
            {thumbnail.workflowHash && <><dt>Workflow</dt><dd><code>{thumbnail.workflowHash}</code></dd></>}
          </dl>
        </details>
      </>}
    </article>
  )
}

export function useGenerationJob(jobId?: string | null) {
  const resource = useWorkspaceResource<GenerationJob>(jobId ? `/v1/generations/${jobId}` : null)
  const { snapshot, reload } = resource
  useEffect(() => {
    if (!snapshot || (snapshot.data && TERMINAL_JOBS.has(snapshot.data.status))) return
    const timer = window.setTimeout(reload, snapshot.error ? 4000 : 1250)
    return () => window.clearTimeout(timer)
  }, [snapshot, reload])
  return resource
}

export function ActiveGeneration({ jobId }: { jobId: string }) {
  const { data, error, loading, reload } = useGenerationJob(jobId)
  return data ? <GenerationJobCard job={data} /> : <Feedback loading={loading} error={error} onRetry={reload} />
}

export function ProjectGenerations({ projectId, mediaType }: { projectId: string; mediaType?: GenerationJob['mediaType'] }) {
  const { data, error, loading, reload } = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId, mediaType }))
  useEffect(() => {
    if (!data?.items.some(({ status }) => !TERMINAL_JOBS.has(status))) return
    const timer = window.setTimeout(reload, 1500)
    return () => window.clearTimeout(timer)
  }, [data, reload])
  return <section className="workspace-panel" aria-label={mediaType === 'audio' ? 'Histórico de áudio' : 'Gerações do projeto'}>
    {mediaType === 'audio' && <h2>Histórico de áudio</h2>}
    <Feedback loading={loading} error={error} onRetry={reload} />
    {data && (data.items.length ? data.items.map((job) => <GenerationJobCard key={job.jobId} job={job} />)
      : <p className="workspace-empty">{mediaType === 'audio' ? 'Nenhum áudio gerado neste projeto.' : 'Nenhuma geração neste projeto.'}</p>)}
  </section>
}

interface Engine {
  id: string
  displayName: string
  status: string
  reasons: string[]
  mediaTypes: ('image' | 'video' | 'audio')[]
  capabilities: {
    nativeResolutions: { width: number; height: number }[]
    supportsLora: boolean
    modesInfo?: { narration?: { voices: { label: string }[] } }
  }
}

interface Lora {
  id: string
  filename: string
  baseFamily: string | null
  compatibility: 'unknown' | 'unsupported_profile' | 'incompatible'
}

const ENGINE_STATES: Record<string, string> = {
  available: 'Disponível', missing_model: 'Pesos ausentes', missing_nodes: 'Nós ausentes',
  incompatible_runtime: 'Runtime incompatível', disabled: 'Desativado', unknown: 'Indisponível',
}

const LORA_STATES = {
  unknown: 'Compatibilidade sem confirmação', unsupported_profile: 'Perfil sem suporte a LoRA', incompatible: 'Família ou revisão incompatível',
}

export function ModelsView() {
  const engines = useWorkspaceResource<{ items: Engine[] }>('/v1/engines')
  const profiles = useWorkspaceResource<{ items: Pick<ImageProfile, 'id' | 'engineId' | 'name'>[] }>('/v1/profiles')
  const [showLoras, setShowLoras] = useState(false)
  const loras = useWorkspaceResource<{ items: Lora[] }>(showLoras ? '/v1/loras' : null)
  return <>
    <header className="workspace-header"><h1>Modelos</h1><button type="button" className="workspace-button" onClick={engines.reload}>Verificar disponibilidade</button></header>
    <Feedback loading={engines.loading} error={engines.error} onRetry={engines.reload} />
    {engines.data?.items.map((engine) => <section className="workspace-panel" key={engine.id}>
      <h2>{engine.displayName}</h2>
      <p className="item-meta">{ENGINE_STATES[engine.status] ?? engine.status}</p>
      {engine.mediaTypes.includes('audio') ? <p className="item-meta">{['Narração pt-BR', ...(engine.capabilities.modesInfo?.narration?.voices.map(voice => voice.label) ?? [])].join(' · ')}</p>
        : <p className="item-meta">{engine.mediaTypes.includes('video') ? 'Vídeo com quadro inicial e final' : 'Texto em imagem'} · {engine.capabilities.nativeResolutions.map(({ width, height }) => `${width} × ${height}`).join(', ')} nativo</p>}
      {profiles.data?.items.filter((profile) => profile.engineId === engine.id).map((profile) => <p key={profile.id} className="item-meta">Perfil {profile.name}</p>)}
      {engine.reasons.length > 0 && <p className="item-meta">{engine.reasons.join(' · ')}</p>}
    </section>)}
    <details className="workspace-panel" onToggle={(event) => setShowLoras(event.currentTarget.open)}>
      <summary>LoRAs locais</summary>
      <Feedback loading={loras.loading} error={loras.error} onRetry={loras.reload} />
      {loras.data?.items.length === 0 && <p className="workspace-empty">Nenhuma LoRA no catálogo dedicado.</p>}
      {loras.data?.items.map((lora) => <p className="item-meta" key={lora.filename}>{lora.filename} · {LORA_STATES[lora.compatibility]}</p>)}
    </details>
  </>
}
