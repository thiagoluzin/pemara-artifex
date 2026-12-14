import { useEffect, useRef, useState } from 'react'
import { MediaLightbox } from '../components/MediaLightbox'
import type { LightboxItem } from '../components/MediaLightbox'
import { apiRequest, apiUrl, usePolling, useWorkspaceAction, useWorkspaceResource } from './api'
import type { CinemaQuality, FrameSpan, GenerationJob, ImageProfile } from './generation'
import { STAGE_MESSAGES, STATUS_MESSAGES, TERMINAL_JOBS } from './generation'
import { CopyToProject } from './ProductionActions'
import { ContinueVideo } from './ContinueVideo'
import { Feedback } from './Shared'
import { LoRALicense, ModelLicenses } from './ModelLicenses'
import type { LoraLicenseEvidence, ModelLicenseInventory } from './ModelLicenses'
import type { Asset } from './types'
import { useGenerationJob } from './useGenerationJob'

const NOTE_LABELS = {
  slow_motion: 'Movimento lento preservado',
  uncertain_motion: 'Movimento discreto a conferir',
  preserved_hold: 'Pausa planejada preservada',
  unstable_background: 'Amostra do fundo a conferir',
}

const AUDIO_STATUS: Record<string, string> = {
  RUNNING: 'Gerando voz no Drama 3',
  VERIFYING: 'Verificando áudio e hash',
  COMPLETED: 'Narração registrada na biblioteca',
}
const AUDIO_ENGINES: Record<string, string> = {
  ace_step_local: 'ACE-Step 1.5 Turbo', yue2_local: 'YuE2 local', drama3_local: 'Drama 3 local', seed_vc_local: 'Seed-VC local', mmaudio_local: 'MMAudio 44k · Foley/SFX', windows_speech: 'Windows Speech · histórico',
}
const VISUAL_ENGINES: Record<string,string> = {
  h3_base_native: 'MiniMax H3 Base', minimax_h3_video: 'H3 · Câmera fixa', fasth3_omni: 'FastH3-Omni', pika_flex: 'Pika Flex',
  fasth3_omni_willian: 'FastH3-Omni · Willian (+ LoRA)', h3_singularity_v2: 'MiniMax H3 Singularity V2 (+ Áudio)',
  fasth3_text_video: 'FastH3 8-Step V2', minimax_h3_image: 'MiniMax H3 Image', qwen_image_21: 'Qwen-Image 2.1',
  qwen_image_21_fix: 'Qwen-Image 2.1 + Fix', hidream_o1: 'HiDream-O1 Image',
}
const PRESET_LABELS = { narrador: 'Narrador', locutor: 'Locutor', grave: 'Voz grave', entusiasmado: 'Entusiasmado' }

function ConvertedPreview({ sourceAssetId, previewUrl }: { sourceAssetId: string; previewUrl: string }) {
  const source = useWorkspaceResource<Asset>(`/v1/assets/${sourceAssetId}`)
  const video = useRef<HTMLVideoElement>(null)
  const audio = useRef<HTMLAudioElement>(null)
  const playingTogether = useRef(false)
  const [together, setTogether] = useState(false)

  function stop() {
    playingTogether.current = false
    setTogether(false)
    audio.current?.pause()
    if (video.current) { video.current.pause(); video.current.muted = false }
  }

  function synchronize(force = false) {
    const picture = video.current
    const voice = audio.current
    if (playingTogether.current && picture && voice && (force || Math.abs(picture.currentTime - voice.currentTime) > 0.15)) {
      voice.currentTime = picture.currentTime
    }
  }

  async function playPreview() {
    const picture = video.current
    const voice = audio.current
    if (!picture || !voice) return
    if (together) { stop(); return }
    playingTogether.current = true
    setTogether(true)
    picture.muted = true
    synchronize(true)
    try { await Promise.all([picture.play(), voice.play()]) } catch { stop() }
  }

  return <div className="sonus-comparison">
    <Feedback loading={source.loading} error={source.error} onRetry={source.reload} />
    {source.data?.previewUrl && <div>
      <strong>Original</strong>
      {source.data.kind === 'video'
        ? <video ref={video} src={source.data.previewUrl} className="generation-preview" controls playsInline preload="metadata" aria-label="Vídeo original"
          onSeeking={() => synchronize(true)} onTimeUpdate={() => synchronize()}
          onPause={() => { if (playingTogether.current) audio.current?.pause() }}
          onPlay={() => { if (playingTogether.current) void audio.current?.play().catch(stop) }} onEnded={stop} />
        : <audio className="sonus-player" controls preload="metadata" src={source.data.previewUrl} aria-label="Áudio original" />}
    </div>}
    <div><strong>Voz convertida</strong>
      <audio ref={audio} className="sonus-player" src={previewUrl} controls preload="metadata" aria-label="Áudio com a voz convertida"
        onSeeking={() => { if (playingTogether.current && video.current && audio.current && Math.abs(video.current.currentTime - audio.current.currentTime) > 0.15) video.current.currentTime = audio.current.currentTime }}
        onPause={() => { if (playingTogether.current) video.current?.pause() }}
        onPlay={() => { if (playingTogether.current) void video.current?.play().catch(stop) }} />
      {source.data?.kind === 'video' && <button type="button" className="workspace-button" onClick={() => void playPreview()}>
        {together ? 'Voltar ao áudio original' : 'Ver vídeo com a nova voz'}
      </button>}
    </div>
  </div>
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
      {review.notes.map((note) => <li key={`${note.kind}-${note.frames[0]}-${note.frames[1]}`}>
        {NOTE_LABELS[note.kind]} · {timeSpan(note.frames, review.fps)}
        {note.box && <span> · amostra {note.box.join(', ')} px</span>}
      </li>)}
    </ul>
  </details>
}

export function GenerationJobCard({ job, gallery = false, onInspect }: { job: GenerationJob; gallery?: boolean; onInspect?: (item: LightboxItem) => void }) {
  const action = useWorkspaceAction()
  const [changed, setChanged] = useState<GenerationJob>()
  const [localInspect, setLocalInspect] = useState<LightboxItem | null>(null)
  const current = changed && TERMINAL_JOBS.has(changed.status) && !TERMINAL_JOBS.has(job.status) ? changed : job
  const percent = current.status === 'COMPLETED' ? 100 : Math.min(99, Math.round((current.progress ?? 0) * 100))
  const live = current.live
  const thumbnail = current.receipt
  const video = current.mediaType === 'video'
  const music = current.intent === 'music'
  const audio = current.mediaType === 'audio'
  const conversion = current.intent === 'voice_conversion'
  const foley = current.engineId === 'mmaudio_local'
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
    : video && current.status === 'VERIFYING' ? (current.engineId === 'fasth3_text_video' ? 'Verificando formato, quadros e duração' : 'Verificando movimento, luz e cor')
    : video && current.status === 'COMPLETED' ? 'Take disponível para revisão'
    : foley && current.status === 'RUNNING' ? 'Gerando Foley / SFX no MMAudio'
    : foley && current.status === 'COMPLETED' ? 'Efeito sonoro registrado na biblioteca'
    : conversion && current.status === 'RUNNING' ? 'Trocando a voz com Seed-VC'
    : music && current.status === 'RUNNING' ? (current.stage === 'MUSIC_COMPOSING' ? 'Qwen compondo e preparando o arranjo' : 'Gerando música no ' + AUDIO_ENGINES[current.engineId])
    : music && current.status === 'COMPLETED' ? 'Música registrada na biblioteca'
    : conversion && current.status === 'COMPLETED' ? 'Áudio sincronizado na biblioteca'
      : (audio ? AUDIO_STATUS[current.status] : undefined) ?? STATUS_MESSAGES[current.status] ?? current.status
  const canCancel = !TERMINAL_JOBS.has(current.status) && (automatic || audio || current.status !== 'VERIFYING') && !current.cancellationRequested && !changed?.cancellationRequested
  const inspect = onInspect ?? setLocalInspect
  const completedMedia = current.status === 'COMPLETED' && !!thumbnail
  const engineLabel = audio ? AUDIO_ENGINES[current.engineId] : VISUAL_ENGINES[current.engineId] ?? current.engineId

  async function cancel() {
    const receipt = await action.run(`cancel ${job.jobId}`, () => apiRequest<GenerationJob>(`/v1/generations/${job.jobId}/cancel`, { method: 'POST' }))
    if (receipt) setChanged(receipt)
  }

  const mediaVisual = thumbnail && (
    video ? <video controls playsInline preload="metadata" src={thumbnail.previewUrl} poster={thumbnail.thumbnailUrl ?? undefined} className="generation-preview" aria-label={repair ? 'Prévia do fundo corrigido' : 'Take verificado pelo Cinema'} />
      : audio ? <>
        {thumbnail.audio && <div className="sonus-waveform" role="img" aria-label={music ? 'Forma de onda da música' : foley ? 'Forma de onda do efeito sonoro' : 'Forma de onda da narração'}>
          {thumbnail.audio.waveform.map((peak, index) => <span key={index} style={{ height: `${Math.max(5, peak * 100)}%` }} />)}
        </div>}
        {thumbnail.audio?.sourceAssetId ? <ConvertedPreview sourceAssetId={thumbnail.audio.sourceAssetId} previewUrl={thumbnail.previewUrl} />
          : <audio className="sonus-player" src={thumbnail.previewUrl} controls preload="metadata" aria-label={music ? 'Prévia da música' : foley ? 'Prévia do efeito sonoro' : 'Prévia da narração'} />}
        <div className="workspace-actions">
          <a className="workspace-button" href={`#biblioteca/${current.projectId}/audio/${thumbnail.artifactId}`}>Abrir na biblioteca</a>
          <a className="workspace-button" href={thumbnail.previewUrl} download={`${music ? 'Musica' : foley ? 'Foley' : conversion ? 'Conversao' : 'Narracao'}-${current.jobId.slice(0, 8)}.wav`}>{conversion || foley && thumbnail.audio?.sourceAssetId ? 'Baixar WAV sincronizado' : 'Baixar WAV'}</a>
        </div>
      </>
      : thumbnail.expansion ? <div>
        <div className="mask-comparison">
          <figure><figcaption>Original · {thumbnail.expansion.sourceWidth} × {thumbnail.expansion.sourceHeight}</figcaption><img src={'/v1/assets/' + thumbnail.expansion.sourceAssetId + '/preview'} alt="Imagem antes da expansão" loading="lazy" /></figure>
          <figure><figcaption>Tela expandida · {thumbnail.width} × {thumbnail.height}</figcaption><a href={thumbnail.previewUrl}><img src={thumbnail.previewUrl} alt="Abrir imagem expandida" loading="lazy" /></a></figure>
        </div>
        <p className="item-meta">{thumbnail.expansion.addedPixels.toLocaleString('pt-BR')} pixels novos nas bordas.</p>
        <a className="workspace-button" href={`#imago/${current.projectId}/${thumbnail.expansion.sourceAssetId}`}>Reabrir original</a>
      </div> : thumbnail.maskedEdit ? <div>
        <div className="mask-comparison">
          <figure><figcaption>Original</figcaption><img src={'/v1/assets/' + thumbnail.maskedEdit.sourceAssetId + '/preview'} alt="Imagem original" loading="lazy" /></figure>
          <figure><figcaption>Versão editada</figcaption><img src={thumbnail.previewUrl} alt="Resultado da edição por máscara" loading="lazy" /></figure>
        </div>
        <p className="item-meta">{thumbnail.maskedEdit.changedPixels.toLocaleString('pt-BR')} pixels alterados na seleção · {thumbnail.maskedEdit.outsideChangedPixels} fora.</p>
        <a className="workspace-button" href={`#imago/${current.projectId}/${thumbnail.maskedEdit.sourceAssetId}/${thumbnail.maskedEdit.maskAssetId}`}>Reabrir máscara</a>
      </div> : <a href={thumbnail.previewUrl} className="generation-preview" aria-label="Abrir imagem em tamanho completo">
      <img src={thumbnail.thumbnailUrl ?? undefined} alt="Prévia da imagem gerada" width="384" height="216" loading="lazy" />
    </a>
  )

  const mediaFooter = thumbnail && (
    <>
      {completedMedia && !audio && <a className="workspace-button" href={thumbnail.previewUrl}
        download={video ? 'meu-video.mp4' : 'minha-imagem.png'}>{video ? 'Baixar vídeo' : 'Baixar imagem'}</a>}
      {!audio && !video && <div className="workspace-actions">
        <a className="workspace-button hf-action-accent" href={`#cinema/${current.projectId}/${thumbnail.artifactId}`}>Animar no Cinema</a>
        <a className="workspace-button" href={`#imago/${current.projectId}/${thumbnail.artifactId}`}>Usar como referência</a>
        <button type="button" className="workspace-button" onClick={() => inspect({
          kind: 'image',
          title: current.title || `Imagem ${thumbnail.artifactId.slice(0, 8)}`,
          previewUrl: thumbnail.previewUrl,
          engineLabel: VISUAL_ENGINES[current.engineId] ?? current.engineId,
          width: thumbnail.width,
          height: thumbnail.height,
          seed: thumbnail.seed,
          sha256: thumbnail.sha256,
          downloadName: `imago-${thumbnail.artifactId.slice(0, 8)}.png`,
          animateHref: `#cinema/${current.projectId}/${thumbnail.artifactId}`,
          referenceHref: `#imago/${current.projectId}/${thumbnail.artifactId}`,
        })}>Inspecionar</button>
      </div>}
      {video && <div className="workspace-actions">
        {completedMedia && !repair && <ContinueVideo key={thumbnail.artifactId} videoId={thumbnail.artifactId} projectId={current.projectId} />}
        <button type="button" className="workspace-button" onClick={() => inspect({
          kind: 'video',
          title: current.title || `Shot ${thumbnail.artifactId.slice(0, 8)}`,
          previewUrl: thumbnail.previewUrl,
          posterUrl: thumbnail.thumbnailUrl ?? undefined,
          engineLabel: VISUAL_ENGINES[current.engineId] ?? current.engineId,
          width: thumbnail.width,
          height: thumbnail.height,
          fps: thumbnail.fps,
          durationSeconds: thumbnail.durationSeconds,
          seed: thumbnail.seed,
          sha256: thumbnail.sha256,
          downloadName: `cinema-${thumbnail.artifactId.slice(0, 8)}.mp4`,
        })}>Inspecionar</button>
      </div>}
      {!!thumbnail.quality?.sourceReview.long_holds.length && <p className="item-meta">O Cinema encurtou as pausas e verificou o take editado.</p>}
      {thumbnail.sceneLightingReview && <details className="generation-receipt"><summary>Continuidade de luz · {thumbnail.sceneLightingReview.intervals.length ? 'rever intervalos' : 'medições dentro da faixa'}</summary>
        <p>{thumbnail.sceneLightingReview.frames} quadros · mestre {thumbnail.sceneLightingReview.masterSha256.slice(0,12)}</p>
        <ul>{thumbnail.sceneLightingReview.intervals.map(i=><li key={i.startFrame}>{(i.startFrame/thumbnail.sceneLightingReview!.fps).toFixed(2)}–{((1+i.endFrame)/thumbnail.sceneLightingReview!.fps).toFixed(2)} s · {i.surfaces.join(', ')}</li>)}</ul>
      </details>}
      {gallery && <CopyToProject assetId={thumbnail.artifactId} />}
      {thumbnail.music && <details className="generation-receipt"><summary>Composição do Qwen</summary>
        <p className="item-meta">{thumbnail.music.plan.bpm} BPM · {thumbnail.music.genre.replaceAll('_', ' ')}</p>
        <ol>{thumbnail.music.plan.sections.map(section => <li key={section.start}>{section.name} · {section.start}–{section.end} s</li>)}</ol>
        {thumbnail.music.lyrics && <p style={{ whiteSpace: 'pre-line' }}>{thumbnail.music.lyrics}</p>}
      </details>}
      {thumbnail.quality && <CinemaReviewNotes review={thumbnail.quality.review} />}
      <details className="generation-receipt">
        <summary>Recibo de geração</summary>
        <dl className="asset-metadata">
          {!audio && <><dt>{video ? 'Quadro de saída' : 'Imagem de saída'}</dt><dd>{thumbnail.width} × {thumbnail.height}</dd></>}
          {thumbnail.audio?.voiceId && <><dt>Voz</dt><dd>{thumbnail.audio.voiceId === 'daniel' ? 'Microsoft Daniel' : 'Microsoft Maria'}</dd></>}
          {thumbnail.audio?.presetId && <><dt>Interpretação</dt><dd>{PRESET_LABELS[thumbnail.audio.presetId]}</dd></>}
          {thumbnail.audio && <><dt>Formato</dt><dd>WAV PCM 16 bits · {thumbnail.audio.sampleRate.toLocaleString('pt-BR')} Hz · {thumbnail.audio.channels === 2 ? 'estéreo' : 'mono'}</dd></>}
          {thumbnail.resize === 'lanczos' && <><dt>Geração nativa</dt><dd>{thumbnail.nativeWidth} × {thumbnail.nativeHeight} · saída com Lanczos</dd></>}
          {thumbnail.durationSeconds !== undefined && <><dt>Duração</dt><dd>{thumbnail.durationSeconds.toLocaleString('pt-BR', {maximumFractionDigits: 2})} s</dd></>}
          {thumbnail.seed !== null && <><dt>Seed</dt><dd>{thumbnail.seed}</dd></>}
          {thumbnail.engineVersion && <><dt>{audio ? 'Versão do runtime' : 'ComfyUI'}</dt><dd>{thumbnail.engineVersion}</dd></>}
          <dt>SHA-256</dt><dd><code>{thumbnail.sha256}</code></dd>
          {thumbnail.camera && <><dt>Enquadramento final solicitado</dt><dd>Zoom central de {thumbnail.camera.targetScale.toLocaleString('pt-BR')}×</dd></>}
          {thumbnail.camera?.savedPlan && <><dt>Plano de câmera da cena</dt><dd>
            <a href={`#projetos/${job.projectId}/cena/${thumbnail.camera.savedPlan.sceneId}`}>
              {thumbnail.camera.savedPlan.plan.opening.lensMm} mm → {thumbnail.camera.savedPlan.plan.closing.lensMm} mm
            </a>
          </dd></>}
          {thumbnail.workflowHash && <><dt>Workflow</dt><dd><code>{thumbnail.workflowHash}</code></dd></>}
        </dl>
      </details>
    </>
  )

  return (
    <article className={`generation-job${completedMedia ? ' generation-job--done' : ''}`} aria-label={repair ? 'Correção local do fundo' : video ? 'Geração H3 Vídeo' : audio ? 'Geração de áudio' : 'Geração de imagem'}>
      {completedMedia ? (
        <>
          {mediaVisual}
          <div className="hf-job-card-head">
            {current.title && <h3>{current.title}</h3>}
            <p className="panel-note hf-job-status-pill" role="status" aria-label="Estado da geração">{status}</p>
            <span className="item-meta hf-job-engine-tag">{engineLabel}</span>
          </div>
          {current.error && <p className="panel-note">{current.error.message}</p>}
          {action.error && <Feedback error={action.error.message} />}
          {mediaFooter}
        </>
      ) : (
        <>
          {current.title && <h3>{current.title}</h3>}
          <p className="panel-note" role="status" aria-label="Estado da geração">{status}</p>
          <p className="item-meta">{engineLabel}</p>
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
          {mediaVisual}
          {mediaFooter}
        </>
      )}
      {!onInspect && <MediaLightbox item={localInspect} onClose={() => setLocalInspect(null)} />}
    </article>
  )
}

export function ActiveGeneration({ jobId }: { jobId: string }) {
  const { data, error, loading, reload } = useGenerationJob(jobId)
  return data ? <GenerationJobCard job={data} /> : <Feedback loading={loading} error={error} onRetry={reload} />
}

const IMAGO_LOOK_CARDS = [
  {
    id: 'realismo',
    tag: 'REALISMO',
    label: 'Realismo',
    value: 'Tratamento fotorrealista, materiais e iluminação naturais.',
    kind: 'realism',
  },
  {
    id: 'cinema',
    tag: 'CINEMA',
    label: 'Cinema',
    value: 'Plano cinematográfico, iluminação motivada e profundidade de campo seletiva.',
    kind: 'cinema',
  },
  {
    id: 'estudio',
    tag: 'ESTÚDIO',
    label: 'Fotografia de estúdio',
    value: 'Luz suave de estúdio, fundo neutro e textura fotográfica.',
    kind: 'studio',
  },
  {
    id: 'editorial',
    tag: 'EDITORIAL',
    label: 'Retrato editorial',
    value: 'Retrato editorial, luz lateral natural, textura de pele preservada.',
    kind: 'editorial',
  },
  {
    id: 'game3d',
    tag: '3D GAME',
    label: 'Videogame 3D',
    value: 'Visual de videogame 3D, personagens e cenários estilizados em tempo real.',
    kind: 'game3d',
  },
  {
    id: 'ilustracao',
    tag: 'ILUSTRAÇÃO',
    label: 'Ilustração',
    value: 'Ilustração com contornos definidos e cores chapadas.',
    kind: 'illustration',
  },
] as const

function ImagoLookArt({ kind }: { kind: (typeof IMAGO_LOOK_CARDS)[number]['kind'] }) {
  if (kind === 'cinema') {
    return (
      <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
        <rect width="320" height="180" fill="#090c14" />
        <polygon points="74,40 320,12 320,96" fill="#ff6a00" fillOpacity="0.24" />
        <rect x="64" y="42" width="18" height="106" fill="#d8e1eb" />
        <rect x="0" y="136" width="320" height="44" fill="#06080e" />
      </svg>
    )
  }
  if (kind === 'studio') {
    return (
      <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
        <rect width="320" height="180" fill="#0d0f15" />
        <circle cx="160" cy="76" r="64" fill="#ffffff" fillOpacity="0.09" />
        <rect x="136" y="48" width="48" height="90" rx="14" fill="#232938" />
        <rect x="92" y="138" width="136" height="42" rx="6" fill="#141822" />
      </svg>
    )
  }
  if (kind === 'editorial') {
    return (
      <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
        <rect width="320" height="180" fill="#100d10" />
        <circle cx="210" cy="64" r="46" fill="#ff6a00" fillOpacity="0.2" />
        <circle cx="160" cy="72" r="28" fill="#c79b7e" fillOpacity="0.68" />
        <path d="M104 180 C112 126 134 114 160 114 C186 114 208 126 216 180 Z" fill="#1c1f29" />
      </svg>
    )
  }
  if (kind === 'game3d') {
    return (
      <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
        <rect width="320" height="180" fill="#0b0d1b" />
        <polygon points="160,26 230,72 160,118 90,72" fill="#1d2547" />
        <polygon points="160,118 230,72 230,138 160,164" fill="#151b36" />
        <polygon points="160,118 90,72 90,138 160,164" fill="#27315e" />
        <circle cx="160" cy="72" r="18" fill="#4fd1c5" fillOpacity="0.62" />
      </svg>
    )
  }
  if (kind === 'illustration') {
    return (
      <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
        <rect width="320" height="180" fill="#101218" />
        <circle cx="232" cy="54" r="26" fill="#ff6a00" fillOpacity="0.82" />
        <path d="M0 132 L90 88 L175 124 L250 96 L320 130 L320 180 L0 180 Z" fill="#1f2738" />
        <path d="M0 150 L120 118 L215 148 L320 128 L320 180 L0 180 Z" fill="#12355b" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 320 180" className="flow-look-svg" aria-hidden="true">
      <rect width="320" height="180" fill="#0b0f16" />
      <circle cx="160" cy="82" r="54" fill="#ff6a00" fillOpacity="0.16" />
      <path d="M0 138 Q84 106 160 126 T320 114 L320 180 L0 180 Z" fill="#18202c" />
      <path d="M0 156 Q104 140 212 152 T320 144 L320 180 L0 180 Z" fill="#0d121a" />
    </svg>
  )
}

export function ImagoResults({ projectId, latestJobId, activeLook, onPickLook }: {
  projectId: string
  latestJobId?: string | null
  activeLook?: string
  onPickLook?: (value: string) => void
}) {
  const history = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId, mediaType: 'image' }))
  const { data, reloading, reload } = history
  useEffect(() => { if (latestJobId) reload() }, [latestJobId, reload])
  const hasActiveJobs = !!data?.items.some(job => !TERMINAL_JOBS.has(job.status))
  usePolling(hasActiveJobs, reload, history.error ? 3500 : 1500, reloading)
  return (
    <section className="cinema-results imago-results" aria-labelledby="imago-results-heading">
      <h3 id="imago-results-heading" tabIndex={-1}>Galeria Imago</h3>
      <Feedback loading={history.loading} error={history.error} onRetry={reload} />
      {data?.items.length === 0 && (
        <>
          <p className="cinema-results-empty">Os quadros e edições gerados em Imago aparecem aqui prontos para animar no Cinema.</p>
          {onPickLook && (
            <section className="hf-camera-showcase" aria-label="Estilos Visuais · Imago">
              <details className="studio-disclosure"><summary>Explorar estilos de imagem</summary>
              <div className="hf-showcase-grid">
                {IMAGO_LOOK_CARDS.map(item => {
                  const selected = activeLook === item.value
                  return (
                    <button
                      key={item.id}
                      type="button"
                      className={`hf-showcase-card${selected ? ' active' : ''}`}
                      aria-pressed={selected}
                      onClick={() => onPickLook(selected ? '' : item.value)}
                    >
                      <div className="hf-showcase-thumb">
                        <ImagoLookArt kind={item.kind} />
                        <span className="hf-showcase-tag">{item.tag}</span>
                      </div>
                      <span className="hf-showcase-label">{item.label}</span>
                    </button>
                  )
                })}
              </div>
              </details>
            </section>
          )}
        </>
      )}
      <div className="cinema-results-grid">
        {data?.items.map(job => <GenerationJobCard key={job.jobId} job={job} />)}
      </div>
    </section>
  )
}

export function ProjectGenerations({ projectId, mediaType, musicOnly = false, gallery = false }: { gallery?: boolean; projectId: string; mediaType?: GenerationJob['mediaType']; musicOnly?: boolean }) {
  const { data, error, loading, reloading, reload } = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId, mediaType, intent: musicOnly ? "music" : undefined }))
  const hasActive = !!data?.items.some(({ status }) => !TERMINAL_JOBS.has(status))
  usePolling(hasActive, reload, error ? 3500 : 1500, reloading)
  return <section className="workspace-panel" aria-label={mediaType === 'audio' ? 'Histórico de áudio' : 'Gerações do projeto'}>
    {mediaType === 'audio' && <h2>{musicOnly ? 'Histórico de músicas' : 'Histórico de áudio'}</h2>}
    <Feedback loading={loading} error={error} onRetry={reload} />
    {data && (data.items.length ? <div className={gallery ? 'cinema-results-grid' : 'generations-stack'}>{data.items.map((job) => <GenerationJobCard key={job.jobId} job={job} gallery={gallery} />)}</div>
      : <p className="workspace-empty">{gallery ? 'Suas criações vão aparecer aqui.' : musicOnly ? 'As faixas geradas aqui aparecerão para você ouvir.' : mediaType === 'audio' ? 'Nenhum áudio gerado neste projeto.' : 'Nenhuma geração neste projeto.'}</p>)}
  </section>
}

const modeNames: Record<string, string> = {
  text_to_video: 'Texto para vídeo', image_to_video: 'Âncora inicial', first_last_frame: 'Âncoras inicial e final',
  reference_to_video: 'Vídeo por referência', text_to_image: 'Texto em imagem', image_edit: 'Imagem por referência',
}

interface Engine {
  modes: string[]
  id: string
  displayName: string
  status: string
  reasons: string[]
  mediaTypes: ('image' | 'video' | 'audio')[]
  capabilities: {
    nativeResolutions: { width: number; height: number }[]
    supportsLora: boolean
    modesInfo?: { narration?: { presets: { label: string }[] } }
  }
}

interface Lora {
  id: string
  filename: string
  baseFamily: string | null
  compatibility: 'unknown' | 'unsupported_profile' | 'incompatible'
  licenseEvidence?: LoraLicenseEvidence
}

const ENGINE_STATES: Record<string, string> = {
  available: 'Disponível', missing_model: 'Pesos ausentes', missing_nodes: 'Nós ausentes',
  incompatible_runtime: 'Runtime incompatível', disabled: 'Desativado', unknown: 'Indisponível',
}

const LORA_STATES = {
  unknown: 'Compatibilidade sem confirmação', unsupported_profile: 'Perfil sem suporte a LoRA', incompatible: 'Família ou revisão incompatível',
}

const MEDIA_TYPE_BADGES: Record<Engine['mediaTypes'][number], string> = {
  video: 'Vídeo',
  image: 'Imagem',
  audio: 'Áudio',
}

export function ModelsView({ profilesOnly = false }: { profilesOnly?: boolean }) {
  const engines = useWorkspaceResource<{ items: Engine[]; licenseInventory?: ModelLicenseInventory }>('/v1/engines')
  const profiles = useWorkspaceResource<{ items: Pick<ImageProfile, 'id' | 'engineId' | 'name'>[] }>('/v1/profiles')
  const [showLoras, setShowLoras] = useState(false)
  const [mediaFilter, setMediaFilter] = useState<'all' | 'video' | 'image' | 'audio'>('all')
  const loras = useWorkspaceResource<{ items: Lora[] }>(showLoras ? '/v1/loras' : null)
  const filteredEngines = (engines.data?.items ?? []).filter(
    engine => mediaFilter === 'all' || engine.mediaTypes.includes(mediaFilter),
  )

  if (profilesOnly) return <>
    <header className="workspace-header"><h1>Perfis dos motores</h1></header>
    <Feedback loading={profiles.loading || engines.loading} error={profiles.error ?? engines.error} onRetry={() => { profiles.reload(); engines.reload() }} />
    <div className="flow-bento-grid">
      {engines.data?.items.map(engine => {
        const engineProfiles = profiles.data?.items.filter(profile => profile.engineId === engine.id) ?? []
        return (
          <section className="workspace-panel flow-engine-card" key={engine.id}>
            <div className="flow-engine-head">
              <h2>{engine.displayName}</h2>
              <span className={`flow-status-badge status-${engine.status}`}>{ENGINE_STATES[engine.status] ?? engine.status}</span>
            </div>
            <div className="flow-engine-tags">
              {engine.mediaTypes.map(type => <span key={type} className="flow-engine-tag">{MEDIA_TYPE_BADGES[type]}</span>)}
            </div>
            {engineProfiles.length > 0 ? (
              <details className="studio-disclosure"><summary>Ver perfis ({engineProfiles.length})</summary>
              <ul className="flow-engine-profiles">{engineProfiles.map(profile => <li key={profile.id}>{profile.name}</li>)}</ul>
              </details>
            ) : (
              <p className="item-meta">Perfil padrão</p>
            )}
          </section>
        )
      })}
    </div>
  </>
  return <>
    <header className="workspace-header">
      <div>
        <h1>Modelos</h1>
        <div className="flow-home-filters" role="group" aria-label="Filtrar modelos por mídia">
          {([
            ['all', 'Todos'],
            ['video', 'Vídeo'],
            ['image', 'Imagem'],
            ['audio', 'Áudio'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`flow-home-filter${mediaFilter === key ? ' active' : ''}`}
              aria-pressed={mediaFilter === key}
              onClick={() => setMediaFilter(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <button type="button" className="workspace-button" onClick={engines.reload}>Verificar disponibilidade</button>
    </header>
    <Feedback loading={engines.loading} error={engines.error} onRetry={engines.reload} />
    <div className="flow-bento-grid">
      {filteredEngines.map((engine) => {
        const engineProfiles = profiles.data?.items.filter((profile) => profile.engineId === engine.id) ?? []
        return (
          <section className="workspace-panel flow-engine-card" key={engine.id}>
            <div className="flow-engine-head">
              <h2>{engine.displayName}</h2>
              <span className={`flow-status-badge status-${engine.status}`}>{ENGINE_STATES[engine.status] ?? engine.status}</span>
            </div>
            <div className="flow-engine-tags">
              {engine.mediaTypes.map(type => <span key={type} className="flow-engine-tag">{MEDIA_TYPE_BADGES[type]}</span>)}
            </div>
            <details className="studio-disclosure"><summary>Detalhes técnicos</summary>
            {engine.mediaTypes.includes('audio') ? <p className="item-meta">{['yue2_local', 'ace_step_local'].includes(engine.id) ? 'Música instrumental e com letra' : engine.id === 'seed_vc_local' ? 'Troca de voz de gravações' : ['Narração e clonagem', ...(engine.capabilities.modesInfo?.narration?.presets.map(item => item.label) ?? [])].join(' · ')}</p>
              : <p className="item-meta">{engine.modes.map(mode => modeNames[mode] ?? mode).join(' · ')} · {engine.capabilities.nativeResolutions.map(({ width, height }) => `${width} × ${height}`).join(', ')} nativo</p>}
            {engineProfiles.map((profile) => <p key={profile.id} className="item-meta">Perfil {profile.name}</p>)}
            {engine.reasons.length > 0 && <p className="item-meta">{engine.reasons.join(' · ')}</p>}
            </details>
            {engines.data?.licenseInventory && <ModelLicenses engine={engine.id} inventory={engines.data.licenseInventory} />}
          </section>
        )
      })}
    </div>
    <details className="workspace-panel" onToggle={(event) => setShowLoras(event.currentTarget.open)}>
      <summary>LoRAs locais</summary>
      <Feedback loading={loras.loading} error={loras.error} onRetry={loras.reload} />
      {loras.data?.items.length === 0 && <p className="workspace-empty">Nenhuma LoRA no catálogo dedicado.</p>}
      {loras.data?.items.map((lora) => <p className="item-meta" key={lora.filename}>{lora.filename} · {LORA_STATES[lora.compatibility]}<LoRALicense evidence={lora.licenseEvidence} /></p>)}
    </details>
  </>
}
