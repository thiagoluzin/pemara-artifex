import { useEffect, useMemo, useRef, useState } from 'react'
import type { DragEvent, FormEvent } from 'react'
import { apiRequest, apiUrl, extractVideoFrame, usePolling, useWorkspaceAction, useWorkspaceResource, WorkspaceApiError } from './api'
import { BackgroundRepairStatus } from './BackgroundRepairPanel'
import { CutSuggestion, type CutMarker } from './CutSuggestion'
import { TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'
import { FilmPanel } from './FilmPanel'
import { TimelineConversation } from './TimelineConversation'
import { SimpleMontage } from './SimpleMontage'
import { BackToSimple } from '../components/BackToSimple'
import { endFrame, formatTime } from './timelineTypes'
import type { CinemaBoardData, Clip, ContentKind, ExportJob, Timeline, TimelineResponse, Track } from './timelineTypes'
import type { Asset, Page, ProjectDetail } from './types'
import './timeline.css'

const SOURCE = { manual: 'Manual', codex: 'Codex', restore: 'Restauração', automatic: 'Correção automática' }
const EXPORT_STATUS = {
  QUEUED: 'Na fila', RUNNING: 'Exportando', COMPLETED: 'Concluída',
  FAILED: 'Falhou', CANCELED: 'Cancelada', INTERRUPTED: 'Interrompida',
}

function ProgramMonitor({
  timeline,
  projectId,
  playheadFrame,
  onSeekFrame,
  onSelectClip,
  focusClip,
}: {
  timeline: Timeline
  projectId: string
  playheadFrame: number
  onSeekFrame: (frame: number) => void
  onSelectClip: (clipId: string) => void
  focusClip?: string
}) {
  const visualClips = useMemo(() => {
    const videoTrackIds = new Set(timeline.tracks.filter(track => track.kind === 'video').map(track => track.id))
    return timeline.clips.filter(clip => videoTrackIds.has(clip.trackId)).sort((a, b) => a.startFrame - b.startFrame)
  }, [timeline])
  const [playing, setPlaying] = useState(false)
  const [activeIndex, setActiveIndex] = useState(0)
  const videoRef = useRef<HTMLVideoElement>(null)
  const extendAction = useWorkspaceAction()

  const clampedIndex = visualClips.length ? Math.min(activeIndex, visualClips.length - 1) : 0
  const currentClip = visualClips[clampedIndex]
  const currentAsset = currentClip ? timeline.assets.find((asset) => asset.id === currentClip.assetId) : undefined
  const lastVideoClip = [...visualClips].reverse().find((clip) => {
    const candidate = timeline.assets.find((asset) => asset.id === clip.assetId)
    return candidate?.kind === 'video'
  })
  const lastVideoAsset = lastVideoClip ? timeline.assets.find((asset) => asset.id === lastVideoClip.assetId) : undefined
  const extent = Math.max(timeline.fps, timeline.durationFrames)

  useEffect(() => {
    if (!focusClip) return
    const index = visualClips.findIndex(item => item.id === focusClip)
    if (index >= 0 && index !== clampedIndex) {
      setPlaying(false)
      setActiveIndex(index)
      onSeekFrame(visualClips[index].startFrame)
    }
  }, [focusClip, visualClips, clampedIndex, onSeekFrame])

  useEffect(() => {
    if (!playing || !currentClip || currentAsset?.kind !== 'image') return
    const timer = window.setTimeout(() => {
      const next = visualClips[clampedIndex + 1]
      if (next) {
        setActiveIndex(clampedIndex + 1)
        onSelectClip(next.id)
        onSeekFrame(next.startFrame)
      } else {
        onSeekFrame(endFrame(currentClip))
        setPlaying(false)
      }
    }, 1000 * (currentClip.sourceOutFrame - currentClip.sourceInFrame) / timeline.fps)
    return () => window.clearTimeout(timer)
  }, [playing, currentClip, currentAsset, clampedIndex, timeline.fps, onSelectClip, onSeekFrame, visualClips])

  useEffect(() => {
    const element = videoRef.current
    if (!element || !currentClip || !currentAsset || currentAsset.kind !== 'video') return
    const targetTime = currentClip.sourceInFrame / timeline.fps
    if (Math.abs(element.currentTime - targetTime) > 0.08) {
      element.currentTime = targetTime
    }
    if (playing) {
      void element.play().catch(() => setPlaying(false))
    }
  }, [currentClip, currentAsset, playing, timeline.fps])

  if (!visualClips.length) return null

  function jumpToClip(index: number, shouldPlay: boolean) {
    const target = visualClips[index]
    if (!target) return
    setActiveIndex(index)
    onSelectClip(target.id)
    onSeekFrame(target.startFrame)
    setPlaying(shouldPlay)
  }

  function advanceSequence() {
    if (clampedIndex + 1 < visualClips.length) {
      jumpToClip(clampedIndex + 1, true)
    } else {
      setPlaying(false)
    }
  }

  async function extendLastClip() {
    if (!lastVideoClip || !lastVideoAsset) return
    const frame = Math.max(0, lastVideoClip.sourceOutFrame - 1)
    const anchor = await extendAction.run(`extend-${lastVideoAsset.id}-${frame}`, (requestId) =>
      extractVideoFrame(lastVideoAsset.id, frame, requestId, projectId),
    )
    if (anchor) {
      window.location.hash = `#cinema/${projectId}/${anchor.id}`
    }
  }

  return (
    <section className="workspace-panel flow-program-monitor" aria-label="Monitor de sequência">
      <div className="flow-monitor-head">
        <div>
          <strong>Prévia dos clipes</strong>
          <span className="item-meta">
            Clipe {clampedIndex + 1} de {visualClips.length}
            {currentAsset ? ` · ${currentAsset.filename}` : ''}
          </span>
        </div>
        <div className="flow-timecode" aria-live="off">
          <span>{formatTime(playheadFrame, timeline.fps)}</span>
          <span className="flow-timecode-sep">/</span>
          <span>{formatTime(timeline.durationFrames, timeline.fps)}</span>
        </div>
      </div>

      <div className="flow-monitor-viewport">
        {currentAsset?.previewUrl && currentAsset.kind === 'video' ? (
          <video
            key={currentClip.id}
            ref={videoRef}
            src={currentAsset.previewUrl}
            poster={currentAsset.thumbnailUrl ?? undefined}
            controls
            playsInline
            preload="metadata"
            aria-label={`Prévia contínua de ${currentAsset.filename}`}
            onTimeUpdate={(event) => {
              const media = event.currentTarget
              const clipInSec = currentClip.sourceInFrame / timeline.fps
              const clipOutSec = currentClip.sourceOutFrame / timeline.fps
              const relativeFrames = Math.max(0, Math.round((media.currentTime - clipInSec) * timeline.fps))
              onSeekFrame(Math.min(extent, currentClip.startFrame + relativeFrames))
              if (media.currentTime >= clipOutSec && !media.paused) {
                media.pause()
                advanceSequence()
              }
            }}
            onEnded={advanceSequence}
          />
        ) : currentAsset?.previewUrl && currentAsset.kind === 'image' ? (
          <img src={currentAsset.previewUrl} alt={currentAsset.filename} />
        ) : (
          <p className="item-meta">Prévia indisponível para o clipe selecionado.</p>
        )}
      </div>

      <div className="flow-monitor-transport">
        <div className="workspace-actions">
          <button type="button" className="workspace-button" onClick={() => jumpToClip(0, false)}>
            Início
          </button>
          <button
            type="button"
            className="workspace-button hf-action-accent"
            onClick={() => {
              if (playing) {
                videoRef.current?.pause()
                setPlaying(false)
              } else {
                jumpToClip(clampedIndex, true)
              }
            }}
          >
            {playing ? 'Pausar' : 'Reproduzir sequência'}
          </button>
          <button
            type="button"
            className="workspace-button"
            disabled={clampedIndex + 1 >= visualClips.length}
            onClick={() => jumpToClip(clampedIndex + 1, playing)}
          >
            Próximo clipe
          </button>
        </div>

        <label className="flow-scrub-field">
          <span className="item-meta">Posição no filme · {formatTime(playheadFrame, timeline.fps)}</span>
          <input
            type="range"
            min={0}
            max={extent}
            step={1}
            value={Math.min(extent, playheadFrame)}
            aria-label="Posição no filme"
            onChange={(event) => {
              const targetFrame = Number(event.target.value)
              onSeekFrame(targetFrame)
              const matchIndex = visualClips.findIndex(
                (clip) => targetFrame >= clip.startFrame && targetFrame < endFrame(clip),
              )
              if (matchIndex >= 0) {
                setActiveIndex(matchIndex)
                onSelectClip(visualClips[matchIndex].id)
              }
            }}
          />
        </label>

        {lastVideoAsset && (
          <button
            type="button"
            className="workspace-button hf-action-accent"
            disabled={extendAction.busy}
            onClick={() => void extendLastClip()}
          >
            {extendAction.busy ? 'Extraindo quadro…' : 'Estender último clipe no Cinema'}
          </button>
        )}
      </div>
      {extendAction.error && <Feedback error={extendAction.error.message} />}
    </section>
  )
}

function ClipPreview({ title, clip, asset, fps }: { title: string; clip: Clip; asset: Asset; fps: number }) {
  const first = clip.sourceInFrame / fps
  const last = clip.sourceOutFrame / fps
  function limit(media: HTMLMediaElement) {
    if (media.currentTime < first) media.currentTime = first
    if (media.currentTime >= last && !media.paused) {
      media.pause()
      media.currentTime = first
    }
  }
  return <figure className="cinema-preview">
    <figcaption>{title}<span>{asset.filename}</span></figcaption>
    {asset.previewUrl && (asset.kind === 'image'
      ? <img src={asset.previewUrl} alt={asset.filename} loading="lazy" />
      : asset.kind === 'audio'
        ? <audio src={asset.previewUrl} controls preload="metadata" aria-label={title}
          onLoadedMetadata={(event) => { event.currentTarget.currentTime = first }} onTimeUpdate={(event) => limit(event.currentTarget)} />
        : <video src={asset.previewUrl} poster={asset.thumbnailUrl ?? undefined} controls playsInline
          preload="metadata" aria-label={title} onLoadedMetadata={(event) => { event.currentTarget.currentTime = first }}
          onTimeUpdate={(event) => limit(event.currentTarget)} />)}
    <p className="item-meta">Origem {formatTime(clip.sourceInFrame, fps)} a {formatTime(clip.sourceOutFrame, fps)}</p>
  </figure>
}

function TimelineSetup({ initialWidth, initialHeight, busy, error, archived, onCreate }: {
  initialWidth: number; initialHeight: number; busy: boolean; error?: string; archived: boolean
  onCreate: (event: FormEvent<HTMLFormElement>) => void
}) {
  const [width, setWidth] = useState(initialWidth)
  const [height, setHeight] = useState(initialHeight)
  const presets = [
    { label: 'Horizontal', w: 1920, h: 1080 },
    { label: 'Vertical', w: 1080, h: 1920 },
    { label: 'Quadrado', w: 1080, h: 1080 },
  ] as const

  return (
    <section className="workspace-panel flow-empty-timeline">
      <div className="flow-empty-theater" aria-hidden="true">
        <div className="flow-empty-theater-screen" style={{ aspectRatio: `${width} / ${height}` }}>
          <span className="flow-timecode">{width === height ? 'Quadrado' : width > height ? 'Horizontal' : 'Vertical'}</span>
        </div>
      </div>
      <div className="flow-empty-setup-bar">
        <div>
          <h2>Montagem</h2>
          <p className="item-meta">Escolha o formato. Depois, adicione vídeos, fotos e narrações.</p>
        </div>
        <div className="flow-ratio-presets" role="group" aria-label="Formatos sugeridos">
          {presets.map(preset => {
            const active = width === preset.w && height === preset.h
            return (
              <button
                key={preset.label}
                type="button"
                className={`workspace-tab${active ? ' active' : ''}`}
                aria-pressed={active}
                onClick={() => { setWidth(preset.w); setHeight(preset.h) }}
              >
                {preset.label}
              </button>
            )
          })}
        </div>
      </div>
      {!archived && (
        <form className="cinema-form" onSubmit={onCreate}>
          <details className="studio-disclosure"><summary>Dimensões personalizadas</summary>
          <button type="button" className="workspace-button" onClick={() => { setWidth(1088); setHeight(608) }}>H3 nativo</button>
          <label className="field">Largura<input name="width" type="number" min="2" max="3840" step="2" value={width} onChange={e => setWidth(Number(e.target.value) || 2)} required /></label>
          <label className="field">Altura<input name="height" type="number" min="2" max="3840" step="2" value={height} onChange={e => setHeight(Number(e.target.value) || 2)} required /></label>
          </details>
          <button type="submit" className="btn-primary" disabled={busy}>Criar montagem</button>
        </form>
      )}
      <Feedback error={error} />
    </section>
  )
}

function TimelineTracks({ timeline, selected, select, move, writable, playheadFrame, cut, addClipHref }: {
  timeline: Timeline; selected?: string; select: (id: string) => void; writable: boolean
  move: (clipId: string, track: Track, frame: number) => void; playheadFrame: number; cut?: CutMarker; addClipHref: string
}) {
  const extent = Math.max(timeline.fps * 8, timeline.durationFrames)
  const [dragOffset, setDragOffset] = useState(0)
  const [zoom, setZoom] = useState<1 | 2 | 4>(1)
  function drop(event: DragEvent<HTMLDivElement>, track: Track) {
    event.preventDefault()
    const clip = timeline.clips.find((item) => item.id === event.dataTransfer.getData('text/x-artifex-clip'))
    if (!clip || !writable) return
    const box = event.currentTarget.getBoundingClientRect()
    move(clip.id, track, Math.max(0, Math.round((event.clientX - box.left) / box.width * extent - dragOffset)))
  }
  const playheadPercent = Math.min(100, Math.max(0, (playheadFrame / extent) * 100))

  return (
    <div className="flow-tracks-wrap">
      <div className="flow-zoom-bar">
        <span className="item-meta">Zoom da timeline</span>
        <div className="workspace-actions" role="group" aria-label="Zoom da timeline">
          {([1, 2, 4] as const).map((factor) => (
            <button
              key={factor}
              type="button"
              className={`workspace-tab${zoom === factor ? ' active' : ''}`}
              aria-pressed={zoom === factor}
              onClick={() => setZoom(factor)}
            >
              {factor}×
            </button>
          ))}
          <a className="flow-track-plus" href={addClipHref} title="Gerar próximo clipe no Cinema">+</a>
        </div>
      </div>

      <div className="cinema-tracks" aria-label="Faixas da timeline">
        <div className="flow-tracks-canvas" style={{ minWidth: zoom > 1 ? `${zoom * 100}%` : undefined }}>
          <div className="cinema-ruler">
            <span>Faixas</span><div>{[0, .25, .5, .75, 1].map((offset) => <span key={offset}>{formatTime(extent * offset, timeline.fps)}</span>)}</div>
          </div>
          {timeline.tracks.map((track) => <div key={track.id} className="cinema-track">
            <span>{track.name}</span>
            <div className="cinema-lane" onDragOver={(event) => { if (writable && event.dataTransfer.types.includes('text/x-artifex-clip')) event.preventDefault() }}
              onDrop={(event) => drop(event, track)}>
              <div className="flow-playhead" style={{ left: `${playheadPercent}%` }} aria-hidden="true" />
              {cut?.trackId === track.id && cut.timelineId === timeline.id && cut.revision === timeline.revision &&
                <button type="button" className="cut-frame-marker" style={{ left: `${cut.frame / extent * 100}%` }}
                  title={`Emenda sugerida no quadro ${cut.frame}`} aria-label="Ir para a prévia da emenda"
                  onClick={() => (document.getElementById('cut-pair-preview') ?? document.getElementById('cut-pair-review'))?.focus()}>▾</button>}
              {timeline.clips.filter((clip) => clip.trackId === track.id).map((clip) => {
                const asset = timeline.assets.find((candidate) => candidate.id === clip.assetId)
                const frames = endFrame(clip) - clip.startFrame
                const hasFilmstrip = (track.kind === 'video') && !!asset?.thumbnailUrl
                return <button type="button" key={clip.id} draggable={writable} aria-pressed={selected === clip.id}
                  className={`cinema-clip cinema-clip-${track.kind}${hasFilmstrip ? ' flow-clip-filmstrip' : ''}`} title={asset?.filename}
                  aria-label={`${asset?.filename ?? 'Clipe'} em ${track.name}, ${formatTime(clip.startFrame, timeline.fps)}`}
                  onClick={() => select(clip.id)}
                  onDragStart={(event) => {
                    const box = event.currentTarget.getBoundingClientRect()
                    setDragOffset(Math.min(frames, Math.max(0, (event.clientX - box.left) / box.width * frames)))
                    event.dataTransfer.effectAllowed = 'move'
                    event.dataTransfer.setData('text/x-artifex-clip', clip.id)
                  }}
                  style={{
                    left: `${clip.startFrame / extent * 100}%`,
                    width: `${frames / extent * 100}%`,
                    ...(hasFilmstrip ? { backgroundImage: `url(${asset.thumbnailUrl})` } : {}),
                  }}>
                  <span className="flow-clip-label">{asset?.filename ?? 'Clipe'}</span>
                  <span className="flow-clip-dur">{formatTime(frames, timeline.fps)}</span>
                </button>
              })}
            </div>
          </div>)}
        </div>
      </div>
    </div>
  )
}

function ExportPanel({ url, revision, canExport, simple = false }: { url: string; revision: number; canExport: boolean; simple?: boolean }) {
  const resource = useWorkspaceResource<{ items: ExportJob[] }>(`${url}/exports`)
  const action = useWorkspaceAction()
  const [contentKind, setContentKind] = useState<ContentKind | ''>('')
  const [submitted, setSubmitted] = useState<string>()
  const jobs = resource.data?.items.filter((job) => job.revision === revision) ?? []
  const active = !!resource.data?.items.some((job) => job.status === 'QUEUED' || job.status === 'RUNNING')
  const pending = !!submitted && !resource.data?.items.some((job) => job.id === submitted)
  usePolling(active || pending, resource.reload, resource.error ? 2500 : 900, resource.reloading)

  async function send(event: FormEvent) {
    event.preventDefault()
    if (!contentKind) return
    const job = await action.json<ExportJob>(`${url}/exports`, 'POST', { revision, contentKind })
    if (job) {
      setSubmitted(job.id)
      resource.reload()
    }
  }

  return <details className="workspace-panel cinema-export" open={simple || undefined}>
    <summary>{simple ? 'Salvar o filme em vídeo' : 'Prévia e exportação da revisão'}</summary>
    {!simple && <a className="workspace-button" download href={apiUrl(url + '/interchange', { revision })}>
      Baixar revisão {revision} em OTIO com mídias
    </a>}
    <form className="cinema-form" onSubmit={(event) => void send(event)}>
      <label className="field">Tipo de produção
        <select aria-label="Tipo de produção" value={contentKind} onChange={(event) => setContentKind(event.target.value as ContentKind | '')}>
          <option value="">Selecione</option><option value="live_action">Filmagem real</option>
          <option value="animation">Animação</option><option value="mixed">Misturar os dois</option>
        </select>
      </label>
      <button type="submit" className="workspace-button" disabled={!canExport || !contentKind || action.busy || active || pending}>
        {simple ? 'Criar arquivo MP4' : 'Exportar revisão ' + revision}
      </button>
    </form>
    <Feedback error={action.error?.message ?? resource.error} onRetry={resource.reload} />
    {jobs.map((job, index) => <div key={job.id} className="cinema-export-item">
      <p className="item-meta" role="status">MP4 · {EXPORT_STATUS[job.status]}{job.error ? ` · ${job.error}` : ''}</p>
      {['QUEUED', 'RUNNING'].includes(job.status) && !job.cancelRequested && <button type="button" className="workspace-button"
        disabled={action.busy} onClick={async () => {
          if (await action.json(`${url}/exports/${job.id}/cancel`, 'POST', {})) resource.reload()
        }}>Cancelar exportação</button>}
      {job.previewUrl && job.receipt && <>
        {index === 0 && <video className="cinema-export-video" controls playsInline preload="metadata" src={job.previewUrl} aria-label={`Prévia da revisão ${job.revision}`} />}
        <a href={`${job.previewUrl}?download=true`} className="workspace-button">Baixar MP4</a>
        <p className="item-meta">{job.receipt.width} × {job.receipt.height} · {job.receipt.frames} quadros · {job.receipt.durationSeconds.toFixed(3)} s</p>
        {!simple && <details className="cinema-digest"><summary>SHA-256</summary><code>{job.receipt.sha256}</code></details>}
      </>}
    </div>)}
  </details>
}

export function TimelinePanel({ detail, initialRepair, initialClipId, onChange }: {
  detail: ProjectDetail; initialRepair?: boolean; initialClipId?: string; onChange: () => void
}) {
  const project = detail.project
  const [advanced, setAdvanced] = useState(!!initialRepair)
  const url = `/v1/projects/${project.id}/timeline`
  const [revision, setRevision] = useState<number>()
  const resource = useWorkspaceResource<TimelineResponse>(apiUrl(url, { revision }))
  const [assetPage, setAssetPage] = useState<{ project: string; cursor: string }>()
  const cursor = assetPage?.project === project.id ? assetPage.cursor : undefined
  const assets = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: project.id, limit: 100, cursor }))
  const nextCursor = assets.data?.nextCursor
  const action = useWorkspaceAction()
  const [selectedId, setSelected] = useState(initialClipId)
  const [playheadFrame, setPlayheadFrame] = useState(0)
  const [cut, setCut] = useState<CutMarker>()
  const [trackId, setTrack] = useState('')
  const [assetId, setAsset] = useState('')
  const [compareWith, setCompareWith] = useState<number>()
  const previous = useWorkspaceResource<TimelineResponse>(compareWith ? apiUrl(url, { revision: compareWith }) : null)
  const timeline = resource.data?.timeline
  const selected = timeline?.clips.find((clip) => clip.id === selectedId)
  const chosenTrack = timeline?.tracks.find((track) => track.id === trackId) ?? timeline?.tracks[0]
  const chosenAsset = assets.data?.items.find((asset) => asset.id === assetId)
  const selectedAsset = timeline?.assets.find((asset) => asset.id === selected?.assetId)
  const oldClip = previous.data?.timeline?.clips.find((clip) => clip.id === selectedId)
  const oldAsset = previous.data?.timeline?.assets.find((asset) => asset.id === oldClip?.assetId)
  const writable = !!timeline && timeline.revision === resource.data?.currentRevision && !project.archivedAt
  const hasVideo = timeline?.assets.some((asset) => asset.kind === 'video')
  const liveRevision = advanced && writable && hasVideo ? timeline.revision : undefined
  const backgroundJobs = resource.data?.backgroundJobs ?? []
  const checkingBackground = backgroundJobs.some((job) => !TERMINAL_JOBS.has(job.status))
  const reloadTimeline = resource.reload
  useEffect(() => {
    if (!liveRevision) return
    const controller = new AbortController()
    void apiRequest(`${url}/background-repairs/automatic`, {
      method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expectedRevision: liveRevision }),
    }).then(() => { if (!controller.signal.aborted) reloadTimeline() }).catch((error) => {
      if (!controller.signal.aborted && error instanceof WorkspaceApiError && error.status === 409) reloadTimeline()
    })
    return () => controller.abort()
  }, [liveRevision, reloadTimeline, url])
  usePolling(checkingBackground, reloadTimeline, resource.error ? 3000 : 1500, resource.reloading)
  const board = useWorkspaceResource<CinemaBoardData>(writable && selectedAsset?.kind === 'video'
    ? `/v1/projects/${project.id}/cinema` : null)
  const selectedVersion = board.data?.versions.find((version) => version.id === selected?.takeVersionId)
  const replacements = board.data?.versions.filter((version) => version.status === 'APPROVED'
    && version.parameters.receipt?.replacesAssetId === selectedAsset?.id
    && (!selected?.takeVersionId || selectedVersion?.takeId === version.takeId)) ?? []
  const kinds = chosenTrack?.kind === 'video' ? ['video', 'image'] : ['audio']
  const firstVideo = assets.data?.items.find((asset) => asset.kind === 'video' && asset.width && asset.height)

  function refresh() {
    setRevision(undefined)
    resource.reload()
    onChange()
  }

  async function edit(operations: object[]) {
    if (writable && timeline && await action.json<Timeline>(url, 'PATCH', { expectedRevision: timeline.revision, operations })) refresh()
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (await action.json<Timeline>(url, 'POST', { width: Number(form.get('width')), height: Number(form.get('height')) })) refresh()
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!timeline || !chosenTrack || !chosenAsset) return
    const form = new FormData(event.currentTarget)
    const duration = chosenAsset.durationSeconds === null ? 2 * timeline.fps : Math.floor(chosenAsset.durationSeconds * timeline.fps + 0.001)
    void edit([{ op: 'add', trackId: chosenTrack.id, assetId, startFrame: Number(form.get('start')), sourceOutFrame: duration }])
  }

  if (!resource.data) return <Feedback loading={resource.loading} error={resource.error} onRetry={resource.reload} />
  if (!timeline) return (
    <TimelineSetup
      key={firstVideo?.id ?? 'default'}
      initialWidth={firstVideo?.width ?? (project.aspectRatio === '9:16' ? 1080 : 1920)}
      initialHeight={firstVideo?.height ?? (project.aspectRatio === '9:16' ? 1920 : 1080)}
      busy={action.busy}
      error={action.error?.message}
      archived={!!project.archivedAt}
      onCreate={(event) => void create(event)}
    />
  )

  const hasPicture = timeline.clips.some(clip => timeline.tracks.some(t => t.kind === 'video' && t.id === clip.trackId))
  if (!advanced && writable) return <div className="easy-edit">
    <div className="workspace-header">
      <div className="workspace-actions">
        <a className="workspace-button" href={`#cinema/${project.id}`}>Criar vídeo</a>
        <a className="workspace-button" href={`#imago/${project.id}`}>Criar imagem</a>
        <a className="workspace-button" href={`#sonus/${project.id}`}>Criar narração</a>
      </div>
      <button type="button" className="text-button" disabled={action.busy} onClick={() => setAdvanced(true)}>Modo avançado</button>
    </div>
    <SimpleMontage timeline={timeline} selected={selected} select={setSelected} files={assets.data?.items ?? []}
      busy={action.busy || resource.reloading} edit={edit} reload={assets.reload}
      first={cursor ? () => setAssetPage(undefined) : undefined}
      next={nextCursor ? () => setAssetPage({ project: project.id, cursor: nextCursor }) : undefined} />
    <Feedback error={action.error?.message ?? assets.error ?? resource.error} onRetry={() => { resource.reload(); assets.reload() }} />
    {hasPicture && <>
      <ProgramMonitor key={timeline.revision} timeline={timeline} projectId={project.id} playheadFrame={playheadFrame} focusClip={selected?.id}
        onSeekFrame={setPlayheadFrame} onSelectClip={setSelected} />
      <p className="item-meta">A prévia mostra os clipes de imagem. Para conferir o som das outras faixas, crie o MP4.</p>
    </>}
    {selected && <TimelineConversation simple detail={detail} timeline={timeline} selected={selected} writable={writable}
      select={setSelected} backgroundJobs={backgroundJobs} changed={() => refresh()} />}
    {hasPicture && <ExportPanel key={timeline.revision} simple url={url} revision={timeline.revision} canExport={writable} />}
  </div>

  return <>
    {!project.archivedAt && <div>
      <BackToSimple disabled={action.busy} onClick={() => {
        setCompareWith(undefined)
        setRevision(undefined)
        setAdvanced(false)
      }} />
      {!writable && <span className="item-meta"> O modo simples abre a versão atual da montagem.</span>}
    </div>}
    <div className="flow-scenebuilder-bar">
      <div className="flow-scenebuilder-title">
        <span className="flow-pill-dot" aria-hidden="true" />
        <strong>Linha do tempo</strong>
        <span className="item-meta">Revisão {timeline.revision} · {timeline.clips.length} {timeline.clips.length === 1 ? 'clipe' : 'clipes'} · {formatTime(timeline.durationFrames, timeline.fps)}</span>
      </div>
      <div className="workspace-actions">
        <a className="workspace-button hf-action-accent" href={`#cinema/${project.id}`}>Criar vídeo</a>
        <a className="workspace-button" href={`#imago/${project.id}`}>Criar imagem</a>

      </div>
    </div>
    <ProgramMonitor
      timeline={timeline}
      projectId={project.id}
      playheadFrame={playheadFrame}
      onSeekFrame={setPlayheadFrame}
      onSelectClip={setSelected}
    />
    <BackgroundRepairStatus jobs={backgroundJobs} revision={timeline.revision} />
    {writable && <CutSuggestion key={`${timeline.id}-${timeline.revision}`} timeline={timeline} url={url} refresh={refresh} seek={setPlayheadFrame} mark={setCut} />}
    <TimelineConversation detail={detail} timeline={timeline} selected={selected} writable={writable}
      initialRepair={initialRepair} select={setSelected} backgroundJobs={backgroundJobs}
      changed={(previousRevision) => { setCompareWith(previousRevision); refresh() }} />
    <section className="workspace-panel cinema-editor" aria-label="Montagem">
      <header className="outline-heading">
        <div><h2>Montagem</h2><p className="item-meta">{timeline.width} × {timeline.height} · {timeline.fps} fps · {formatTime(timeline.durationFrames, timeline.fps)}</p></div>
        <label className="field">Revisão da montagem
          <select value={revision ?? ''} onChange={(event) => { setRevision(event.target.value ? Number(event.target.value) : undefined); setCompareWith(undefined) }}>
            <option value="">Atual · {resource.data.currentRevision}</option>
            {resource.data.history.filter((item) => item.revision !== resource.data?.currentRevision).map((item) =>
              <option value={item.revision} key={item.revision}>Revisão {item.revision} · {SOURCE[item.source]}</option>)}
          </select>
        </label>
      </header>
      {revision && resource.data.currentRevision && !project.archivedAt && <button type="button" className="workspace-button"
        disabled={action.busy} onClick={async () => {
          if (await action.json(`${url}/restore`, 'POST', { expectedRevision: resource.data?.currentRevision, sourceRevision: revision })) refresh()
        }}>Restaurar como nova revisão</button>}
      <TimelineTracks timeline={timeline} selected={selectedId} select={(id) => {
        setSelected(id)
        const clip = timeline.clips.find((entry) => entry.id === id)
        if (clip) setPlayheadFrame(clip.startFrame)
      }} writable={writable && !action.busy}
        move={(clipId, track, startFrame) => { void edit([{ op: 'move', clipId, trackId: track.id, startFrame }]) }}
        playheadFrame={playheadFrame} cut={cut} addClipHref={`#cinema/${project.id}`} />
      {writable && <form className="cinema-form" onSubmit={add}>
        <label className="field">Faixa
          <select value={chosenTrack?.id} onChange={(event) => { setTrack(event.target.value); setAsset('') }}>
            {timeline.tracks.map((track) => <option value={track.id} key={track.id}>{track.name}</option>)}
          </select>
        </label>
        <label className="field">Mídia da Biblioteca
          <select value={assetId} onChange={(event) => setAsset(event.target.value)}>
            <option value="">Selecione uma mídia</option>
            {assets.data?.items.filter((asset) => kinds.includes(asset.kind)).map((asset) => <option value={asset.id} key={asset.id}>{asset.filename}</option>)}
          </select>
        </label>
        {cursor && <button type="button" className="workspace-button" onClick={() => { setAssetPage(undefined); setAsset('') }}>Primeiras mídias</button>}
        {assets.data?.nextCursor && <button type="button" className="workspace-button" onClick={() => {
          if (assets.data?.nextCursor) { setAssetPage({ project: project.id, cursor: assets.data.nextCursor }); setAsset('') }
        }}>Próximas mídias</button>}
        <label className="field">Posição (quadro)
          <input type="number" name="start" min="0" step="1" required key={`${chosenTrack?.id}-${timeline.revision}`}
            defaultValue={Math.max(0, ...timeline.clips.filter((clip) => clip.trackId === chosenTrack?.id).map(endFrame))} />
        </label>
        <button type="submit" className="workspace-button" disabled={!chosenAsset || action.busy}>Adicionar clipe</button>
      </form>}
      {selected && selectedAsset && <div className="cinema-selection">
        <div className="cinema-previews">
          <ClipPreview key={`${selected.id}-${timeline.revision}`} title={`Prévia do clipe · revisão ${timeline.revision}`}
            clip={selected} asset={selectedAsset} fps={timeline.fps} />
          {oldClip && oldAsset && <ClipPreview key={`old-${compareWith}`} title={`Antes · revisão ${compareWith}`}
            clip={oldClip} asset={oldAsset} fps={timeline.fps} />}
        </div>
        {writable && <form className="cinema-form" key={`${selected.id}-${timeline.revision}`} onSubmit={(event) => {
          event.preventDefault()
          const fields = new FormData(event.currentTarget)
          void edit([
            { op: 'trim', clipId: selected.id, sourceInFrame: Number(fields.get('in')), sourceOutFrame: Number(fields.get('out')) },
            { op: 'move', clipId: selected.id, startFrame: Number(fields.get('start')) },
            { op: 'volume', clipId: selected.id, volume: Number(fields.get('volume')) },
          ])
        }}>
          <label className="field">Entrada (quadro)<input name="in" type="number" min="0" required defaultValue={selected.sourceInFrame} /></label>
          <label className="field">Saída (quadro)<input name="out" type="number" min="1" required defaultValue={selected.sourceOutFrame} /></label>
          <label className="field">Posição na montagem (quadro)<input name="start" type="number" min="0" required defaultValue={selected.startFrame} /></label>
          <label className="field">Volume (×)<input name="volume" type="number" min="0" max="4" step="0.01" required defaultValue={selected.volume} /></label>
          <button type="submit" className="workspace-button" disabled={action.busy}>Salvar corte</button>
          <button type="button" className="workspace-button" disabled={action.busy}
            onClick={() => void edit([{ op: 'remove', clipId: selected.id }])}>Retirar clipe</button>
        </form>}
        {writable && replacements.length > 0 && <form className="cinema-form" key={selected.id} onSubmit={async (event) => {
          event.preventDefault()
          const versionId = new FormData(event.currentTarget).get('replacement')
          if (versionId && await action.json<Timeline>(url, 'PATCH', {
            expectedRevision: timeline.revision,
            operations: [{ op: 'replace_take', clipId: selected.id, takeVersionId: versionId }],
          })) {
            setCompareWith(timeline.revision)
            refresh()
          }
        }}>
          <label className="field">Versão aprovada para este clipe
            <select name="replacement" required defaultValue="">
              <option value="">Selecione a versão</option>
              {replacements.map((version) => <option key={version.id} value={version.id}>
                {version.asset.filename} · {formatTime((version.asset.durationSeconds ?? 0) * timeline.fps, timeline.fps)}
              </option>)}
            </select>
          </label>
          <button type="submit" className="workspace-button" disabled={action.busy}>Substituir na montagem</button>
        </form>}
      </div>}
      <Feedback error={action.error?.message ?? assets.error} onRetry={action.error ? resource.reload : assets.error ? assets.reload : undefined} />
    </section>
    <ExportPanel url={url} revision={timeline.revision} canExport={!project.archivedAt && timeline.clips.some((clip) => timeline.tracks.some((track) => track.id === clip.trackId && track.kind === 'video'))} />
    <FilmPanel projectId={project.id} revision={timeline.revision} currentRevision={resource.data.currentRevision ?? timeline.revision}
      archived={!!project.archivedAt} hasPicture={timeline.clips.some(clip => timeline.tracks.some(t => t.kind === 'video' && t.id === clip.trackId))} refresh={refresh} />
  </>
}
