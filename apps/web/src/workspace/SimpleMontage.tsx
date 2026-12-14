import { useRef, useState } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, WorkspaceApiError } from './api'
import { Feedback } from './Shared'
import { endFrame, formatTime } from './timelineTypes'
import type { Clip, Timeline } from './timelineTypes'
import type { Asset } from './types'

interface Props {
  timeline: Timeline
  files: Asset[]
  selected?: Clip
  select: (id: string) => void
  edit: (operations: object[]) => Promise<void>
  busy: boolean
  reload: () => void
  next?: () => void
  first?: () => void
}

export function SimpleMontage({ timeline, files, selected, select, edit, busy, reload, next, first }: Props) {
  const { projectId, tracks, clips, fps } = timeline
  const [imported, setImported] = useState<Asset>()
  const [choice, setChoice] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const upload = useWorkspaceAction()
  const available = files.filter(file => ['image', 'video', 'audio'].includes(file.kind))
  if (imported && choice === imported.id && !available.some(file => file.id === imported.id)) available.unshift(imported)
  const chosen = available.find(file => file.id === choice)
  const target = tracks.find(track => track.kind === (chosen?.kind === 'audio' ? 'voice' : 'video'))
  const duration = chosen?.kind === 'image' ? 2 * fps : Math.floor((chosen?.durationSeconds ?? 0) * fps + 0.001)
  const locked = busy || upload.busy

  async function importFile(file?: File) {
    if (!file) return
    const asset = await upload.run([projectId, file.name, file.size, file.lastModified].join('/'), async requestId => {
      try {
        return await apiRequest<Asset>(apiUrl('/v1/assets', { projectId, requestId, filename: file.name }), {
          method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file,
        })
      } catch (error) {
        if (!(error instanceof WorkspaceApiError) || error.code !== 'ASSET_DUPLICATE' || !error.details?.assetId) throw error
        const existing = await apiRequest<Asset>('/v1/assets/' + error.details.assetId)
        if (existing.projectId !== projectId || existing.archivedAt) throw error
        return existing
      }
    })
    if (!asset || !input.current || asset.projectId !== projectId) return
    setImported(asset)
    setChoice(asset.id)
    reload()
  }

  function append() {
    if (!chosen || !target || !duration || locked) return
    const startFrame = Math.max(0, ...clips.filter(item => item.trackId === target.id).map(endFrame))
    void edit([{ op: 'add', trackId: target.id, assetId: chosen.id, startFrame, sourceOutFrame: duration }])
  }

  function swap(left: Clip, right: Clip) {
    if (locked) return
    const gap = right.startFrame - endFrame(left)
    void edit([
      { op: 'move', clipId: right.id, startFrame: left.startFrame },
      { op: 'move', clipId: left.id, startFrame: left.startFrame + right.sourceOutFrame - right.sourceInFrame + gap },
    ])
  }

  return <section className="workspace-panel simple-montage" aria-label="Montagem">
    <h2>Junte seus arquivos</h2>
    <p>Escolha um arquivo do computador ou use um que já está no projeto.</p>
    <div className="workspace-actions">
      <input hidden ref={input} type="file" aria-label="Arquivo para a montagem" accept=".mp4,.png,.jpeg,.jpg,.webp,.wav,.mp3"
        onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; void importFile(file) }} />
      <button className="workspace-button" type="button" disabled={locked} onClick={() => input.current?.click()}>
        {upload.busy ? 'Importando…' : 'Escolher arquivo'}
      </button>
      <select aria-label="Arquivos do projeto" disabled={locked} value={chosen?.id ?? ''} onChange={event => setChoice(event.target.value)}>
        <option value="">Arquivos do projeto</option>
        {available.map(file => <option key={file.id} value={file.id}>{file.filename}</option>)}
      </select>
      {first && <button type="button" className="text-button" disabled={locked} onClick={first}>Primeiros arquivos</button>}
      {next && <button type="button" className="text-button" disabled={locked} onClick={next}>Mais arquivos</button>}
      <button type="button" className="btn-primary" disabled={locked || !chosen || !duration || !target} onClick={append}>Adicionar clipe</button>
    </div>
    <Feedback error={upload.error?.message} />
    <p className="item-meta">{chosen?.kind === 'audio' ? 'O áudio será acrescentado à faixa de voz.'
      : chosen?.kind === 'image' ? 'Esta imagem ficará na tela por 2 segundos.' : 'Vídeos e fotos entram no fim da sequência. Até 256 MiB por arquivo.'}</p>
    {!!clips.length && <h2>Ordem dos clipes · {formatTime(timeline.durationFrames, fps)}</h2>}
    {tracks.map(track => {
      const list = clips.filter(clip => clip.trackId === track.id).sort((a,b) => a.startFrame - b.startFrame)
      return !!list.length && <ol key={track.id} aria-label={track.name}>
        {list.map((clip, index) => {
          const file = timeline.assets.find(item => item.id === clip.assetId)
          return <li key={clip.id}>
            <button type="button" className="montage-clip" aria-pressed={clip.id === selected?.id} onClick={() => select(clip.id)}>
              {file?.thumbnailUrl && <img src={file.thumbnailUrl} alt="" />}
              <span>{index + 1}. {file?.filename ?? track.name}<small>{file?.kind === 'image' ? 'Foto' : track.name} · {formatTime(endFrame(clip) - clip.startFrame, fps)}</small></span>
            </button>
            {list.length > 1 && <div className="workspace-actions">
              <button type="button" className="workspace-button" disabled={locked || !index} onClick={() => swap(list[index - 1], clip)}>Antes</button>
              <button type="button" className="workspace-button" disabled={locked || index === list.length - 1} onClick={() => swap(clip, list[index + 1])}>Depois</button>
            </div>}
          </li>
        })}
      </ol>
    })}
    {clips.length > 0 && !selected && <p>Selecione um clipe para pedir uma alteração.</p>}
  </section>
}
