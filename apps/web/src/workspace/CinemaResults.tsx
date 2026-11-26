import { useEffect, useState } from 'react'
import type { Ref } from 'react'
import type { CinemaOptions, ShotDraft } from '../components/CinemaControls'
import { apiUrl, useWorkspaceResource } from './api'
import { GenerationJobCard } from './GenerationJobs'
import type { GenerationJob } from './generation'
import { TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'
import { CinemaSequence } from './CinemaSequence'
import './cinema-flow.css'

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

function CinemaResult({ video, engines, profileId, disabled, onContinue, inSequence, toggleSequence }: {
  video: ReadyVideo; engines: Engine[]; profileId: ShotDraft['profileId']; disabled: boolean
  onContinue: (draft: VideoContinuation) => void
  inSequence: boolean; toggleSequence: (id: string) => void
}) {
  const [engineChoice, setEngineChoice] = useState('')
  const [displayedFrame, setDisplayedFrame] = useState<number>()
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

  return <article className="cinema-result" aria-label="Vídeo gerado">
    <video controls playsInline preload="none" src={video.previewUrl} poster={video.thumbnailUrl ?? undefined}
      aria-label="Prévia do vídeo gerado" onPause={event => rememberFrame(event.currentTarget.currentTime)}
      onSeeked={event => rememberFrame(event.currentTarget.currentTime)} />
    <div className="cinema-result-actions">
      {lastFrame !== undefined && !currentEngine && engines.length > 0 && <label className="field">Motor para continuar
        <select value={engineChoice} onChange={event => setEngineChoice(event.target.value)}>
          <option value="">Escolha um motor com âncora inicial</option>
          {engines.map(engine => <option key={engine.profileId} value={engine.profileId}>{engine.name}</option>)}
        </select>
      </label>}
      {lastFrame === undefined ? <p className="item-meta">A contagem de quadros deste vídeo está indisponível.</p>
        : engines.length === 0 ? <p className="item-meta">A continuação requer um motor disponível com âncora inicial.</p> :
        <div className="workspace-actions">
          <button type="button" className="workspace-button cinema-continue" disabled={!canContinue} onClick={() => continueFrom(lastFrame)}>Continuar do último quadro</button>
          {displayedFrame !== undefined && displayedFrame !== lastFrame && <button type="button" className="text-button"
            disabled={!canContinue} onClick={() => continueFrom(displayedFrame)}>Usar quadro exibido</button>}
        </div>}
      <div className="workspace-actions">
        <button type="button" className="workspace-button" onClick={() => toggleSequence(video.artifactId)}>{inSequence ? 'Remover da sequência' : 'Adicionar à sequência'}</button>
        <a className="text-button" href={video.previewUrl} download={`cinema-${video.artifactId.slice(0, 8)}.mp4`}>Baixar vídeo</a>
      </div>
    </div>
  </article>
}

export function CinemaResults({ projectId, latestJobId, catalog, profileId, working, pending, error, headingRef, onContinue }: {
  projectId: string; latestJobId?: string | null; catalog?: CinemaOptions; profileId: ShotDraft['profileId']
  working: boolean; pending: boolean; error?: string; headingRef: Ref<HTMLHeadingElement>; onContinue: (draft: VideoContinuation) => void
}) {
  const history = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId, mediaType: 'video' }))
  const { data, reload } = history
  const sequenceKey = `artifex/cinema/sequence/${projectId}`
  const [sequence, setSequence] = useState(() => readSequence(sequenceKey))
  useEffect(() => {
    try { sessionStorage.setItem(sequenceKey, JSON.stringify(sequence)) } catch { /* The preview still works in memory. */ }
  }, [sequence, sequenceKey])
  useEffect(() => { if (latestJobId) reload() }, [latestJobId, reload])
  useEffect(() => {
    if (!data?.items.some(job => !TERMINAL_JOBS.has(job.status))) return
    const timer = window.setTimeout(reload, 1500)
    return () => window.clearTimeout(timer)
  }, [data, reload])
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
    {sequence.length > 0 && <CinemaSequence clips={sequence} move={moveClip} remove={id => setSequence(current => current.filter(clip => clip !== id))} />}
    {data?.items.length === 0 && <p className="cinema-results-empty">Os vídeos da fila e os resultados aparecem aqui.</p>}
    <div className="cinema-results-grid">
      {data?.items.map(job => job.status === 'COMPLETED' && job.receipt
        ? <CinemaResult key={job.jobId} video={job.receipt} engines={engines} profileId={profileId} disabled={working || pending} onContinue={onContinue}
            inSequence={sequence.includes(job.receipt.artifactId)} toggleSequence={toggleClip} />
        : <GenerationJobCard key={job.jobId} job={job} />)}
    </div>
  </section>
}
