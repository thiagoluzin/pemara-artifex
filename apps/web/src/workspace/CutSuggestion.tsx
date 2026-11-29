import { useEffect, useState } from 'react'
import { observeSessionResponse } from '../remoteSession'
import { useWorkspaceAction } from './api'
import { endFrame, formatTime } from './timelineTypes'
import type { Clip, Timeline } from './timelineTypes'

type Match = { status: 'suggested'; leftOutFrame: number; rightInFrame: number; direction: string; coveragePercent: number }
type Answer = Match | { status: 'no_match' }
export type CutMarker = { timelineId: string; revision: number; trackId: string; frame: number }
type Mark = (marker?: CutMarker) => void

function PairReview({ timeline, left, right, url, refresh, seek, mark }: {
  timeline: Timeline; left: Clip; right: Clip; url: string; refresh: () => void; seek: (frame: number) => void; mark: Mark
}) {
  const action = useWorkspaceAction()
  const [answer, setAnswer] = useState<Answer>()
  const [out, setOut] = useState(left.sourceOutFrame)
  const [entry, setEntry] = useState(right.sourceInFrame)
  const [preview, setPreview] = useState<{ key: string; url?: string; error?: string }>()
  const [attempt, retry] = useState(0)
  const body = JSON.stringify({ expectedRevision: timeline.revision, leftClipId: left.id, rightClipId: right.id,
    leftOutFrame: out, rightInFrame: entry })
  const matched = answer?.status === 'suggested'
  const join = left.startFrame + out - left.sourceInFrame
  const shortened = left.sourceOutFrame - out + entry - right.sourceInFrame

  useEffect(() => {
    if (matched) mark({ timelineId: timeline.id, revision: timeline.revision, trackId: left.trackId, frame: join })
    return () => mark(undefined)
  }, [matched, timeline.id, timeline.revision, left.trackId, join, mark])

  useEffect(() => {
    if (!matched) return
    const controller = new AbortController()
    let objectUrl: string | undefined
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(url + '/cut-preview', { method: 'POST', signal: controller.signal,
          headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...JSON.parse(body), requestId: crypto.randomUUID() }) })
        if (!response.ok) {
          const error = await response.json().catch(() => null)
          observeSessionResponse(response.status, error)
          throw new Error(error?.error?.message ?? 'Falha ao preparar a prévia.')
        }
        const blob = await response.blob()
        if (controller.signal.aborted) return
        objectUrl = URL.createObjectURL(blob)
        setPreview({ key: body, url: objectUrl })
      } catch (error) {
        if (!controller.signal.aborted) setPreview({ key: body, error: error instanceof Error ? error.message : 'Prévia indisponível.' })
      }
    }, 250)
    return () => { controller.abort(); clearTimeout(timer); if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [body, matched, url, attempt])

  const active = preview?.key === body ? preview : undefined
  async function analyze() {
    setAnswer(undefined)
    setPreview(undefined)
    const result = await action.json<Answer>(url + '/cut-suggestion', 'POST', {
      expectedRevision: timeline.revision, leftClipId: left.id, rightClipId: right.id,
    })
    if (result?.status === 'suggested') {
      setOut(result.leftOutFrame)
      setEntry(result.rightInFrame)
      seek(left.startFrame + result.leftOutFrame - left.sourceInFrame)
    }
    setAnswer(result)
  }
  async function apply() {
    if (await action.json(url, 'PATCH', { expectedRevision: timeline.revision, operations: [
      { op: 'trim', clipId: left.id, sourceInFrame: left.sourceInFrame, sourceOutFrame: out },
      { op: 'trim', clipId: right.id, sourceInFrame: entry, sourceOutFrame: right.sourceOutFrame },
      { op: 'move', clipId: right.id, startFrame: join },
    ] })) refresh()
  }
  return <>
    <button type="button" className="workspace-button" disabled={action.busy} onClick={() => void analyze()}>Sugerir corte</button>
    {action.busy && <p role="status">Processando…</p>}
    {action.error && <p role="alert">{action.error.message}</p>}
    {answer?.status === 'no_match' && <p role="status">Nenhuma oclusão compatível neste par.</p>}
    {answer?.status === 'suggested' && <>
      <p role="status">Movimento para {['direita', 'esquerda'].includes(answer.direction) ? 'a ' : ''}{answer.direction}. Cobertura estimada na sugestão inicial de {answer.coveragePercent}%.</p>
      <div className="cinema-form">
        <label className="field">Último quadro de A
          <input type="number" value={out - 1} min={Math.max(left.sourceInFrame, left.sourceOutFrame - 2 * timeline.fps)}
            max={left.sourceOutFrame - 1} onChange={e => {
              if (e.target.validity.valid && Number.isInteger(e.target.valueAsNumber)) {
                setOut(e.target.valueAsNumber + 1)
                seek(left.startFrame + e.target.valueAsNumber + 1 - left.sourceInFrame)
              }
            }} />
        </label>
        <label className="field">Primeiro quadro de B
          <input type="number" value={entry} min={right.sourceInFrame} max={Math.min(right.sourceOutFrame, right.sourceInFrame + 2 * timeline.fps) - 1}
            onChange={e => { if (e.target.validity.valid && Number.isInteger(e.target.valueAsNumber)) setEntry(e.target.valueAsNumber) }} />
        </label>
      </div>
      <p className="item-meta">Emenda em {formatTime(join, timeline.fps)} · Prévia com o áudio dos dois clipes.</p>
      {active?.url ? <video id="cut-pair-preview" tabIndex={0} key={active.url} className="cinema-export-video" src={active.url} controls playsInline aria-label="Prévia da emenda A e B" />
        : active?.error ? <p role="alert">{active.error} <button type="button" className="workspace-button" onClick={() => retry(value => value + 1)}>Recarregar prévia</button></p>
        : <p role="status">Preparando a prévia…</p>}
      <p className="item-meta">{shortened ? `O par ficará ${shortened} quadro(s) mais curto. Os demais clipes permanecem nas posições atuais.` : 'A emenda já está nesta posição.'}</p>
      <div className="workspace-actions">
        <button type="button" className="workspace-button" disabled={action.busy || !active?.url || !shortened} onClick={() => void apply()}>Aplicar em nova revisão</button>
        <button type="button" className="workspace-button" disabled={action.busy} onClick={() => { setAnswer(undefined); setPreview(undefined) }}>Descartar sugestão</button>
      </div>
    </>}
  </>
}

export function CutSuggestion({ timeline, url, refresh, seek, mark }: {
  timeline: Timeline; url: string; refresh: () => void; seek: (frame: number) => void; mark: Mark
}) {
  const [chosen, choose] = useState('')
  const assets = new Map(timeline.assets.map(asset => [asset.id, asset]))
  const videos = timeline.clips.filter(clip => assets.get(clip.assetId)?.kind === 'video')
  const pairs = videos.flatMap(left => {
    const right = videos.find(clip => clip.trackId === left.trackId && clip.startFrame === endFrame(left))
    return right ? [{ left, right }] : []
  })
  const pair = pairs.find(item => item.left.id === chosen) ?? pairs[0]
  return <section id="cut-pair-review" tabIndex={-1} className="workspace-panel" aria-label="Corte por oclusão">
    <h3>Corte por oclusão</h3>
    {pair ? <>
      <label className="field">Par de takes
        <select value={pair.left.id} onChange={event => choose(event.target.value)}>
          {pairs.map(({ left, right }) => <option key={left.id} value={left.id}>
            {formatTime(left.startFrame, timeline.fps)} · {assets.get(left.assetId)?.filename} → {assets.get(right.assetId)?.filename}
          </option>)}
        </select>
      </label>
      <PairReview key={pair.left.id} {...pair} timeline={timeline} url={url} refresh={refresh} seek={seek} mark={mark} />
    </> : <p className="item-meta">Coloque dois vídeos consecutivos na faixa de vídeo para analisar a emenda.</p>}
  </section>
}
