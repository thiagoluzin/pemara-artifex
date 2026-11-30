import { useEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { CinemaOptions, ShotDraft } from '../components/CinemaControls'
import { MediaLightbox } from '../components/MediaLightbox'
import type { LightboxItem } from '../components/MediaLightbox'
import atlasThumb from '../assets/demo/atlas-boreal.webp'
import cidadeThumb from '../assets/demo/frequencia-da-cidade.webp'
import pedraThumb from '../assets/demo/jardim-de-pedra.webp'
import { apiUrl, usePolling, useWorkspaceResource } from './api'
import { GenerationJobCard } from './GenerationJobs'
import type { GenerationJob } from './generation'
import { TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'
import { CinemaSequence } from './CinemaSequence'
import './cinema-flow.css'

const MOTION_SHOWCASE = [
  { id: 'showcase-push', label: 'Aproximação lenta', tag: 'DOLLY IN', thumb: atlasThumb, motion: 'push', prompt: 'A câmera se aproxima lentamente do sujeito em uma trajetória contínua.' },
  { id: 'showcase-orbit', label: 'Órbita à direita', tag: 'ORBIT 360°', thumb: cidadeThumb, motion: 'orbit-right', prompt: 'Contorne o sujeito pela direita mantendo-o no centro do quadro.' },
  { id: 'showcase-crane', label: 'Subida de grua', tag: 'CRANE UP', thumb: pedraThumb, motion: 'crane', prompt: 'Eleve a câmera e incline-a para baixo para acompanhar o sujeito.' },
  { id: 'showcase-pull', label: 'Recuo com revelação', tag: 'PULL OUT', thumb: atlasThumb, motion: 'pull', prompt: 'Recue a câmera gradualmente para revelar o ambiente ao redor do sujeito.' },
  { id: 'showcase-handheld', label: 'Câmera na mão', tag: 'HANDHELD', thumb: cidadeThumb, motion: 'handheld', prompt: 'Filme com câmera na mão, com oscilações discretas de um operador.' },
  { id: 'showcase-focus', label: 'Mudança de foco', tag: 'RACK FOCUS', thumb: pedraThumb, motion: 'focus', prompt: 'Transfira o foco do primeiro plano para o sujeito ao fundo.' },
] as const

type ReadyVideo = NonNullable<GenerationJob['receipt']>
type Engine = CinemaOptions['engines'][number]
const ASSET_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

function readSequence(key: string): string[] {
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(key) ?? '[]')
    return Array.isArray(value) ? [...new Set(value.filter(id => typeof id === 'string' && ASSET_ID.test(id)))] : []
  } catch {
    return []
  }
}
export interface VideoContinuation {
  video: ReadyVideo
  frame: number
  profileId: ShotDraft['profileId']
}

function lastFrameOf(video: ReadyVideo) {
  if (video.frames && Number.isInteger(video.frames) && video.frames > 0) return video.frames - 1
  const count = (video.durationSeconds ?? 0) * (video.fps ?? 0)
  const rounded = Math.round(count)
  return rounded > 0 && Math.abs(count - rounded) < 0.001 ? rounded - 1 : undefined
}

function CinemaResult({ video, projectId, engines, profileId, disabled, onContinue, onInspect, inSequence, toggleSequence }: {
  video: ReadyVideo; projectId: string; engines: Engine[]; profileId: ShotDraft['profileId']; disabled: boolean
  onContinue: (draft: VideoContinuation) => void
  onInspect: (item: LightboxItem) => void
  inSequence: boolean; toggleSequence: (id: string) => void
}) {
  const [engineChoice, setEngineChoice] = useState('')
  const [displayedFrame, setDisplayedFrame] = useState<number>()
  const positionedByEditor = useRef(false)
  const currentEngine = engines.find(engine => engine.profileId === profileId)
  const selected = currentEngine ?? engines.find(engine => engine.profileId === engineChoice)
  const lastFrame = lastFrameOf(video)
  const canContinue = lastFrame !== undefined && !!selected && !disabled

  function rememberFrame(time: number) {
    if (lastFrame !== undefined && video.fps && Number.isFinite(time)) {
      setDisplayedFrame(Math.min(lastFrame, Math.floor(time * video.fps)))
    }
  }

  function continueFrom(frame: number | undefined) {
    if (canContinue && frame !== undefined) onContinue({ video, frame, profileId: selected.profileId })
  }

  return <article className="cinema-result hf-shot-card" aria-label="Vídeo gerado">
    <div className="hf-shot-media">
      <video controls playsInline preload="none" src={video.previewUrl} poster={video.thumbnailUrl ?? undefined}
        aria-label="Prévia do vídeo gerado"
        onMouseEnter={event => { if (!positionedByEditor.current && event.currentTarget.paused) void event.currentTarget.play().catch(() => undefined) }}
        onMouseLeave={event => { if (!positionedByEditor.current && !event.currentTarget.paused) event.currentTarget.pause() }}
        onSeeking={() => { positionedByEditor.current = true }}
        onPause={event => rememberFrame(event.currentTarget.currentTime)}
        onSeeked={event => rememberFrame(event.currentTarget.currentTime)} />
      {video.width && video.height && (
        <span className="hf-shot-badge">{video.width}×{video.height}{video.fps ? ` · ${video.fps}fps` : ''}</span>
      )}
    </div>
    <div className="cinema-result-actions">
      {video.camera?.savedPlan && <a className="text-button" href={`#projetos/${projectId}/cena/${video.camera.savedPlan.sceneId}`}>Cena de origem do plano</a>}
      {lastFrame !== undefined && !currentEngine && engines.length > 0 && <label className="field">Motor para continuar
        <select value={engineChoice} onChange={event => setEngineChoice(event.target.value)}>
          <option value="">Escolha um motor com âncora inicial</option>
          {engines.map(engine => <option key={engine.profileId} value={engine.profileId}>{engine.name}</option>)}
        </select>
      </label>}
      {lastFrame === undefined ? <p className="item-meta">A contagem de quadros deste vídeo está indisponível.</p>
        : engines.length === 0 ? <p className="item-meta">A continuação requer um motor disponível com âncora inicial.</p> :
        <div className="workspace-actions">
          <button type="button" className="workspace-button cinema-continue hf-action-accent" disabled={!canContinue} onClick={() => continueFrom(lastFrame)}>Continuar do último quadro</button>
          {displayedFrame !== undefined && displayedFrame !== lastFrame && <button type="button" className="text-button"
            disabled={!canContinue} onClick={() => continueFrom(displayedFrame)}>Usar quadro exibido</button>}
        </div>}
      <div className="workspace-actions">
        <button type="button" className={`workspace-button${inSequence ? ' hf-in-seq' : ''}`} onClick={() => toggleSequence(video.artifactId)}>{inSequence ? 'Remover da sequência' : 'Adicionar à sequência'}</button>
        <button type="button" className="workspace-button" onClick={() => onInspect({
          kind: 'video',
          title: `Shot ${video.artifactId.slice(0, 8)}`,
          previewUrl: video.previewUrl,
          posterUrl: video.thumbnailUrl ?? undefined,
          width: video.width,
          height: video.height,
          fps: video.fps,
          durationSeconds: video.durationSeconds,
          seed: video.seed,
          sha256: video.sha256,
          downloadName: `cinema-${video.artifactId.slice(0, 8)}.mp4`,
          onContinueLastFrame: canContinue ? () => continueFrom(lastFrame) : undefined,
          continueDisabled: !canContinue,
        })}>Inspecionar</button>
        <a className="workspace-button" href={video.previewUrl} download={`cinema-${video.artifactId.slice(0, 8)}.mp4`}>Baixar vídeo</a>
      </div>
    </div>
  </article>
}

export function CinemaResults({ projectId, latestJobId, catalog, profileId, working, pending, error, headingRef, onContinue, isQuickDestination = false, activeCamera = '', onPickCameraPreset }: {
  projectId: string; latestJobId?: string | null; catalog?: CinemaOptions; profileId: ShotDraft['profileId']
  working: boolean; pending: boolean; error?: string; headingRef: Ref<HTMLHeadingElement>; onContinue: (draft: VideoContinuation) => void; isQuickDestination?: boolean
  activeCamera?: string; onPickCameraPreset?: (prompt: string) => void
}) {
  const history = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId, mediaType: 'video' }))
  const { data, reloading, reload } = history
  const sequenceKey = `artifex/cinema/sequence/${projectId}`
  const [sequence, setSequence] = useState(() => readSequence(sequenceKey))
  const [lightbox, setLightbox] = useState<LightboxItem | null>(null)
  useEffect(() => {
    try { sessionStorage.setItem(sequenceKey, JSON.stringify(sequence)) } catch { /* The preview still works in memory. */ }
  }, [sequence, sequenceKey])
  useEffect(() => { if (latestJobId) reload() }, [latestJobId, reload])
  const hasActiveJobs = !!data?.items.some(job => !TERMINAL_JOBS.has(job.status))
  usePolling(hasActiveJobs, reload, history.error ? 3500 : 1500, reloading)
  const engines = catalog?.workerReady ? catalog.engines.filter(engine => engine.modes.first?.available) : []

  function moveClip(index: number, offset: -1 | 1) {
    setSequence(current => {
      const reordered = [...current]
      const adjacent = index + offset
      if (adjacent < 0 || adjacent >= current.length) return current
      reordered[index] = current[adjacent]
      reordered[adjacent] = current[index]
      return reordered
    })
  }

  function toggleClip(id: string) {
    setSequence(current => current.includes(id) ? current.filter(clip => clip !== id) : [...current, id])
  }

  return <section className="cinema-results" aria-labelledby="cinema-results-heading">
    <h3 id="cinema-results-heading" ref={headingRef} tabIndex={-1}>Resultados</h3>
    <Feedback loading={history.loading} error={history.error} onRetry={reload} />
    {error && <Feedback error={error} />}
    {working && <p className="item-meta" role="status">Preparando quadro para a continuação…</p>}
    {sequence.length > 0 && <CinemaSequence clips={sequence} move={moveClip} remove={id => setSequence(current => current.filter(clip => clip !== id))}
      scenebuilderHref={!isQuickDestination ? `#flow/${projectId}` : undefined} />}
    {data?.items.length === 0 && (
      <div className="flow-empty-stage">
        <p className="cinema-results-empty">Os vídeos da fila e os resultados aparecem aqui.</p>
        {onPickCameraPreset && (
          <div className="hf-showcase-block">
            <div className="hf-showcase-head">
              <strong>Presets de Câmera · Cinema</strong>
              <span>Clique em um movimento para aplicá-lo ao próximo take</span>
            </div>
            <div className="hf-showcase-grid">
              {MOTION_SHOWCASE.map(item => {
                const selected = activeCamera === item.prompt
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`hf-showcase-card${selected ? ' active' : ''}`}
                    aria-pressed={selected}
                    onClick={() => onPickCameraPreset(selected ? '' : item.prompt)}
                  >
                    <div className="hf-showcase-thumb">
                      <img src={item.thumb} alt="" className={`camera-${item.motion}`} loading="lazy" />
                      <span className="hf-showcase-tag">{item.tag}</span>
                    </div>
                    <span className="hf-showcase-title">{item.label}</span>
                  </button>
                )
              })}
            </div>
          </div>
        )}
      </div>
    )}
    <div className="cinema-results-grid">
      {data?.items.map(job => job.status === 'COMPLETED' && job.receipt
        ? <CinemaResult key={job.jobId} video={job.receipt} projectId={projectId} engines={engines} profileId={profileId} disabled={working || pending}
            onContinue={onContinue} onInspect={setLightbox}
            inSequence={sequence.includes(job.receipt.artifactId)} toggleSequence={toggleClip} />
        : <GenerationJobCard key={job.jobId} job={job} />)}
    </div>
    <MediaLightbox item={lightbox} onClose={() => setLightbox(null)} />
  </section>
}
