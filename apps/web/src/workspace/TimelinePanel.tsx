import { useEffect, useState } from 'react'
import type { DragEvent, FormEvent } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource, WorkspaceApiError } from './api'
import { BackgroundRepairStatus } from './BackgroundRepairPanel'
import { TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'
import { TimelineConversation } from './TimelineConversation'
import { endFrame, formatTime } from './timelineTypes'
import type { CinemaBoardData, Clip, ContentKind, ExportJob, Timeline, TimelineResponse, Track } from './timelineTypes'
import type { Asset, Page, ProjectDetail } from './types'
import './timeline.css'

const SOURCE = { manual: 'Manual', codex: 'Codex', restore: 'Restauração', automatic: 'Correção automática' }
const EXPORT_STATUS = {
  QUEUED: 'Na fila', RUNNING: 'Exportando', COMPLETED: 'Concluída',
  FAILED: 'Falhou', CANCELED: 'Cancelada', INTERRUPTED: 'Interrompida',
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
      ? <img src={asset.previewUrl} alt={asset.filename} />
      : asset.kind === 'audio'
        ? <audio src={asset.previewUrl} controls preload="metadata" aria-label={title}
          onLoadedMetadata={(event) => { event.currentTarget.currentTime = first }} onTimeUpdate={(event) => limit(event.currentTarget)} />
        : <video src={asset.previewUrl} poster={asset.thumbnailUrl ?? undefined} controls playsInline
          preload="metadata" aria-label={title} onLoadedMetadata={(event) => { event.currentTarget.currentTime = first }}
          onTimeUpdate={(event) => limit(event.currentTarget)} />)}
    <p className="item-meta">Origem {formatTime(clip.sourceInFrame, fps)} a {formatTime(clip.sourceOutFrame, fps)}</p>
  </figure>
}

function TimelineTracks({ timeline, selected, select, move, writable }: {
  timeline: Timeline; selected?: string; select: (id: string) => void; writable: boolean
  move: (clipId: string, track: Track, frame: number) => void
}) {
  const extent = Math.max(timeline.fps * 8, timeline.durationFrames)
  const [dragOffset, setDragOffset] = useState(0)
  function drop(event: DragEvent<HTMLDivElement>, track: Track) {
    event.preventDefault()
    const clip = timeline.clips.find((item) => item.id === event.dataTransfer.getData('text/x-artifex-clip'))
    if (!clip || !writable) return
    const box = event.currentTarget.getBoundingClientRect()
    move(clip.id, track, Math.max(0, Math.round((event.clientX - box.left) / box.width * extent - dragOffset)))
  }
  return <div className="cinema-tracks" aria-label="Faixas da timeline">
    <div className="cinema-ruler">
      <span>Faixas</span><div>{[0, .25, .5, .75, 1].map((offset) => <span key={offset}>{formatTime(extent * offset, timeline.fps)}</span>)}</div>
    </div>
    {timeline.tracks.map((track) => <div key={track.id} className="cinema-track">
      <span>{track.name}</span>
      <div className="cinema-lane" onDragOver={(event) => { if (writable && event.dataTransfer.types.includes('text/x-artifex-clip')) event.preventDefault() }}
        onDrop={(event) => drop(event, track)}>
        {timeline.clips.filter((clip) => clip.trackId === track.id).map((clip) => {
          const asset = timeline.assets.find((candidate) => candidate.id === clip.assetId)
          const frames = endFrame(clip) - clip.startFrame
          return <button type="button" key={clip.id} draggable={writable} aria-pressed={selected === clip.id}
            className={`cinema-clip cinema-clip-${track.kind}`} title={asset?.filename}
            aria-label={`${asset?.filename ?? 'Clipe'} em ${track.name}, ${formatTime(clip.startFrame, timeline.fps)}`}
            onClick={() => select(clip.id)}
            onDragStart={(event) => {
              const box = event.currentTarget.getBoundingClientRect()
              setDragOffset(Math.min(frames, Math.max(0, (event.clientX - box.left) / box.width * frames)))
              event.dataTransfer.effectAllowed = 'move'
              event.dataTransfer.setData('text/x-artifex-clip', clip.id)
            }}
            style={{ left: `${clip.startFrame / extent * 100}%`, width: `${frames / extent * 100}%` }}>
            {asset?.filename ?? 'Clipe'}
          </button>
        })}
      </div>
    </div>)}
  </div>
}

function ExportPanel({ url, revision, canExport }: { url: string; revision: number; canExport: boolean }) {
  const resource = useWorkspaceResource<{ items: ExportJob[] }>(`${url}/exports`)
  const action = useWorkspaceAction()
  const [contentKind, setContentKind] = useState<ContentKind | ''>('')
  const [submitted, setSubmitted] = useState<string>()
  const jobs = resource.data?.items.filter((job) => job.revision === revision) ?? []
  const active = resource.data?.items.some((job) => job.status === 'QUEUED' || job.status === 'RUNNING')
  const pending = !!submitted && !resource.data?.items.some((job) => job.id === submitted)
  useEffect(() => {
    if (!active && !pending) return
    const timer = window.setInterval(resource.reload, 800)
    return () => window.clearInterval(timer)
  }, [active, pending, resource.reload])

  async function send(event: FormEvent) {
    event.preventDefault()
    if (!contentKind) return
    const job = await action.json<ExportJob>(`${url}/exports`, 'POST', { revision, contentKind })
    if (job) {
      setSubmitted(job.id)
      resource.reload()
    }
  }

  return <details className="workspace-panel cinema-export">
    <summary>Prévia e exportação da revisão</summary>
    <form className="cinema-form" onSubmit={(event) => void send(event)}>
      <label className="field">Tipo de produção
        <select aria-label="Tipo de produção" value={contentKind} onChange={(event) => setContentKind(event.target.value as ContentKind | '')}>
          <option value="">Selecione</option><option value="live_action">Live action</option>
          <option value="animation">Animação</option><option value="mixed">Mista</option>
        </select>
      </label>
      <button type="submit" className="workspace-button" disabled={!canExport || !contentKind || action.busy}>Exportar revisão {revision}</button>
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
        <details className="cinema-digest"><summary>SHA-256</summary><code>{job.receipt.sha256}</code></details>
      </>}
    </div>)}
  </details>
}

export function TimelinePanel({ detail, initialRepair, initialClipId, onChange }: {
  detail: ProjectDetail; initialRepair?: boolean; initialClipId?: string; onChange: () => void
}) {
  const project = detail.project
  const url = `/v1/projects/${project.id}/timeline`
  const [revision, setRevision] = useState<number>()
  const resource = useWorkspaceResource<TimelineResponse>(apiUrl(url, { revision }))
  const assets = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: project.id, limit: 100 }))
  const action = useWorkspaceAction()
  const [selectedId, setSelected] = useState(initialClipId)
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
  const liveRevision = writable && hasVideo ? timeline.revision : undefined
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
  useEffect(() => {
    if (!checkingBackground) return
    const timer = window.setInterval(reloadTimeline, 1500)
    return () => window.clearInterval(timer)
  }, [checkingBackground, reloadTimeline])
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
  if (!timeline) return <section className="workspace-panel">
    <h2>Montagem</h2>
    <p className="item-meta">Crie a timeline de 24 fps e adicione as mídias da Biblioteca.</p>
    {!project.archivedAt && <form className="cinema-form" onSubmit={(event) => void create(event)} key={firstVideo?.id ?? 'default'}>
      <label className="field">Largura<input name="width" type="number" min="2" max="3840" step="2" defaultValue={firstVideo?.width ?? 1920} required /></label>
      <label className="field">Altura<input name="height" type="number" min="2" max="3840" step="2" defaultValue={firstVideo?.height ?? 1080} required /></label>
      <button type="submit" className="btn-primary" disabled={action.busy}>Criar montagem</button>
    </form>}
    <Feedback error={action.error?.message} />
  </section>

  return <>
    <BackgroundRepairStatus jobs={backgroundJobs} revision={timeline.revision} />
    <a className="workspace-button" download href={apiUrl(url + '/interchange', {revision: timeline.revision})}>
      Exportar revisão {timeline.revision} em OTIO com mídias
    </a>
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
      <TimelineTracks timeline={timeline} selected={selectedId} select={setSelected} writable={writable && !action.busy}
        move={(clipId, track, startFrame) => { void edit([{ op: 'move', clipId, trackId: track.id, startFrame }]) }} />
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
  </>
}
