import { useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import { apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { useGenerationJob } from './useGenerationJob'
import { STATUS_MESSAGES, TERMINAL_JOBS } from './generation'
import type { BackgroundArea, GenerationJob } from './generation'
import { Feedback } from './Shared'
import { formatTime } from './timelineTypes'
import type { Clip, ContentKind, Timeline } from './timelineTypes'
import type { Asset, Page } from './types'

function pointerPosition(event: PointerEvent<HTMLButtonElement>) {
  const rect = event.currentTarget.getBoundingClientRect()
  const normalize = (value: number) => Math.round(Math.max(0, Math.min(1, value)) * 1000)
  return { x: normalize((event.clientX - rect.left) / rect.width), y: normalize((event.clientY - rect.top) / rect.height) }
}

export function BackgroundRepairStatus({ jobs, revision }: { jobs: GenerationJob[]; revision: number }) {
  const running = jobs.filter((job) => !TERMINAL_JOBS.has(job.status)).length
  if (running) return <p className="item-meta" role="status">Correção automática de fundo em andamento · {running} {running === 1 ? 'clipe' : 'clipes'}.</p>
  const applied = jobs.find((job) => job.receipt?.application?.revision === revision)
  if (applied) return <p className="item-meta" role="status">Fundo corrigido automaticamente na revisão {revision}.</p>
  return null
}

export function BackgroundRepairEditor({ timeline, selected, writable, select, changed, jobs }: {
  timeline: Timeline; selected?: Clip; writable: boolean
  select: (id: string) => void; changed: (revision: number) => void
  jobs: GenerationJob[]
}) {
  if (!writable) return <p className="item-meta">Abra a revisão atual de uma montagem ativa para corrigir o fundo.</p>
  const videos = timeline.clips.flatMap((clip) => {
    const asset = timeline.assets.find((item) => item.id === clip.assetId)
    return asset?.kind === 'video' ? [{ clip, asset }] : []
  })
  if (!videos.length) return <p className="item-meta">Adicione um vídeo à montagem para iniciar a análise automática.</p>
  const target = videos.find(({ clip }) => clip.id === selected?.id) ?? (videos.length === 1 ? videos[0] : undefined)
  const job = jobs.find((item) => item.backgroundRepair?.clipId === target?.clip.id)
  const applied = job?.receipt?.application?.status === 'APPLIED' && job.receipt.artifactId === target?.asset.id ? job.receipt : undefined
  const manual = target?.asset.width === 1088 && target.asset.height === 608
    && (target.asset.durationSeconds ?? Infinity) <= 124 / 24 + 0.001
  return <>
    {videos.length > 1 && <label className="field">Clipe para conferir
      <select value={target?.clip.id ?? ''} onChange={(event) => select(event.target.value)}>
        <option value="">Selecione um vídeo da montagem</option>
        {videos.map(({ clip, asset }) => <option key={clip.id} value={clip.id}>
          {asset.filename} · {formatTime(clip.startFrame, timeline.fps)}
        </option>)}
      </select>
    </label>}
    {target && <>
      <p className="item-meta">{target.asset.filename} · revisão {timeline.revision}</p>
      {applied && <div className="cinema-previews">
        <figure className="cinema-preview">
          <figcaption>Original</figcaption>
          <video controls playsInline preload="metadata" src={`/v1/assets/${applied.replacesAssetId}/preview`} aria-label="Original da revisão automática" />
        </figure>
        <figure className="cinema-preview">
          <figcaption>Fundo corrigido automaticamente · {applied.backgroundRepair?.correctedFrames} quadros</figcaption>
          <video controls playsInline preload="metadata" src={applied.previewUrl} aria-label="Revisão automática do fundo" />
        </figure>
      </div>}
      {job?.stage === 'BACKGROUND_NO_VERIFIED_CHANGE' &&
        <p className="item-meta">A análise terminou sem encontrar uma região de fundo que pudesse ser corrigida com segurança.</p>}
      {job?.error && <Feedback error={job.error.message} />}
      {manual && <details>
        <summary>Avançado · correção manual</summary>
        <BackgroundRepairPanel key={`${target.clip.id}-${target.asset.id}`} timeline={timeline} {...target}
          changed={(previousRevision) => { select(target.clip.id); changed(previousRevision) }} />
      </details>}
    </>}
  </>
}

function BackgroundRepairPanel({ timeline, clip, asset, changed }: {
  timeline: Timeline; clip: Clip; asset: Asset; changed: (revision: number) => void
}) {
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [kind, setKind] = useState<ContentKind | ''>('')
  const [marked, setMarked] = useState<BackgroundArea | null>()
  const [frame, setFrame] = useState(clip.sourceInFrame)
  const [submitted, setSubmitted] = useState<GenerationJob>()
  const start = useRef<{ x: number; y: number }>()
  const original = useRef<HTMLVideoElement>(null)
  const corrected = useRef<HTMLVideoElement>(null)
  const action = useWorkspaceAction()
  const timelineUrl = `/v1/projects/${timeline.projectId}/timeline`
  const route = `${timelineUrl}/background-repairs`
  const previous = useWorkspaceResource<{ ready: boolean; job: GenerationJob | null }>(
    apiUrl(route, { clipId: clip.id, assetId: asset.id }),
  )
  const images = useWorkspaceResource<Page<Asset>>(
    apiUrl('/v1/assets', { projectId: timeline.projectId, kind: 'image', limit: 100 }),
  )
  const anchors = images.data?.items.filter((item) =>
    item.width && item.height && Math.abs(item.width / item.height - 16 / 9) <= 0.03)
  const initial = submitted ?? previous.data?.job
  const resource = useGenerationJob(initial?.jobId)
  const job = resource.data ?? initial
  const active = !!job && !TERMINAL_JOBS.has(job.status)
  const area = marked === undefined ? job?.backgroundRepair?.area : marked
  const valid = !!area && area.right > area.left && area.bottom > area.top
  const receipt = job?.receipt
  const preview = receipt && receipt.replacesAssetId === asset.id ? receipt : null
  const canSend = previous.data?.ready && valid && first && last && first !== last && kind && !active && !action.busy

  function mark(event: PointerEvent<HTMLButtonElement>) {
    if (!start.current || !event.currentTarget.hasPointerCapture(event.pointerId)) return
    const point = pointerPosition(event)
    const corner = start.current
    setMarked({
      left: Math.min(corner.x, point.x), top: Math.min(corner.y, point.y),
      right: Math.max(corner.x, point.x), bottom: Math.max(corner.y, point.y),
    })
  }

  function seek(next: number) {
    setFrame(next)
    if (original.current?.readyState) original.current.currentTime = next / timeline.fps
    if (corrected.current?.readyState) {
      corrected.current.pause()
      corrected.current.currentTime = next / timeline.fps
    }
  }

  return <form className="cinema-request" aria-label="Correção local de fundo" onSubmit={async (event) => {
      event.preventDefault()
      if (!area || !canSend) return
      const result = await action.json<GenerationJob>(route, 'POST', {
        expectedRevision: timeline.revision, clipId: clip.id, firstFrameAssetId: first, lastFrameAssetId: last,
        area, contentKind: kind,
      })
      if (result) setSubmitted(result)
    }}>
      {preview ? <div className="workspace-actions">
        <p role="status" className="item-meta">Prévia pronta para conferir.</p>
        <button type="button" className="btn-primary" disabled={action.busy} onClick={async () => {
          if (await action.json<Timeline>(timelineUrl, 'PATCH', {
            expectedRevision: timeline.revision,
            operations: [{ op: 'apply_background_repair', clipId: clip.id, jobId: job?.jobId, sha256: preview.sha256 }],
          })) changed(timeline.revision)
        }}>Aprovar e aplicar na montagem</button>
      </div> : <p className="item-meta">Vá até a mancha e arraste para marcar a região. Use dois quadros alinhados do mesmo plano de câmera fixa.</p>}
      <div className="cinema-repair-views">
        <figure className="cinema-preview">
          <figcaption>Original · marque o fundo</figcaption>
          <div className="cinema-repair-surface">
            <video ref={original} src={asset.previewUrl ?? undefined} poster={asset.thumbnailUrl ?? undefined}
              playsInline muted preload="metadata" aria-label="Quadro do clipe original"
              onLoadedMetadata={(event) => { event.currentTarget.currentTime = frame / timeline.fps }} />
            <button type="button" className="cinema-repair-target" aria-label="Arrastar sobre a mancha no fundo"
              disabled={active || action.busy}
              onPointerDown={(event) => {
                if (event.button !== 0) return
                start.current = pointerPosition(event)
                event.currentTarget.setPointerCapture(event.pointerId)
                mark(event)
              }}
              onPointerMove={mark}
              onPointerUp={(event) => { mark(event); start.current = undefined }}
              onPointerCancel={() => { start.current = undefined; setMarked(null) }}>
              {valid && area && <span className="cinema-repair-box" style={{
                left: `${area.left / 10}%`, top: `${area.top / 10}%`,
                width: `${(area.right - area.left) / 10}%`, height: `${(area.bottom - area.top) / 10}%`,
              }} />}
            </button>
          </div>
        </figure>
        {preview && <figure className="cinema-preview">
          <figcaption>Fundo corrigido</figcaption>
          <video ref={corrected} controls playsInline muted preload="metadata" src={preview.previewUrl}
            aria-label="Prévia do fundo corrigido"
            onLoadedMetadata={(event) => { event.currentTarget.currentTime = frame / timeline.fps }} />
        </figure>}
      </div>
      <label className="field">Posição no clipe · {formatTime(frame, timeline.fps)}
        <input aria-label="Posição no clipe" type="range" min={clip.sourceInFrame} max={clip.sourceOutFrame - 1} step={1}
          value={frame} onChange={(event) => seek(event.currentTarget.valueAsNumber)} />
      </label>
      {valid && <button type="button" className="workspace-button" disabled={active} onClick={() => setMarked(null)}>Limpar área</button>}
      <div className="cinema-form">
        <label className="field">Quadro de referência inicial
          <select aria-label="Quadro de referência inicial" value={first} onChange={(event) => setFirst(event.target.value)}>
            <option value="">Selecione uma imagem</option>
            {anchors?.map((item) => <option key={item.id} value={item.id} disabled={item.id === last}>{item.filename}</option>)}
          </select>
        </label>
        <label className="field">Quadro de referência final
          <select aria-label="Quadro de referência final" value={last} onChange={(event) => setLast(event.target.value)}>
            <option value="">Selecione uma imagem</option>
            {anchors?.map((item) => <option key={item.id} value={item.id} disabled={item.id === first}>{item.filename}</option>)}
          </select>
        </label>
        <label className="field">Tipo de produção da correção
          <select value={kind} onChange={(event) => setKind(event.target.value as ContentKind | '')}>
            <option value="">Selecione</option><option value="live_action">Live action</option>
            <option value="animation">Animação</option><option value="mixed">Mista</option>
          </select>
        </label>
      </div>
      <button type="submit" className="workspace-button" disabled={!canSend}>{preview ? 'Gerar nova prévia' : 'Gerar prévia da correção'}</button>
      {previous.data && !previous.data.ready && <p className="item-meta">O worker local de correção está indisponível.</p>}
      {job && !preview && <p role="status" className="item-meta">{
        ['RUNNING', 'VERIFYING'].includes(job.status) ? 'Corrigindo o fundo na área marcada…'
          : STATUS_MESSAGES[job.status] ?? job.status
      }</p>}
      {job?.error && <Feedback error={job.error.message} />}
      <Feedback error={action.error?.message ?? previous.error ?? images.error ?? resource.error} />
    </form>
}
