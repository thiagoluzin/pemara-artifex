import { importMedia, additions } from './importMedia'
import { useRef, useState } from 'react'
import { useWorkspaceAction } from './api'
import { Feedback } from './Shared'
import { endFrame, formatTime } from './timelineTypes'
import type { Clip, Timeline } from './timelineTypes'
import type { Asset } from './types'

interface Props {
  initialFile?: Asset
  timeline: Timeline
  files: Asset[]
  selected?: Clip
  select: (id: string) => void
  edit: (operations: object[]) => Promise<boolean>
  busy: boolean
  reload: () => void
  next?: () => void
  first?: () => void
}

export function SimpleMontage({ initialFile, timeline, files, selected, select, edit, busy, reload, next, first }: Props) {
  const { projectId, tracks, clips, fps } = timeline
  const [imported, setImported] = useState<Asset | undefined>(initialFile)
  const [choice, setChoice] = useState(initialFile?.id ?? '')
  const [batch, setBatch] = useState<Asset[]>([])
  const [warning, setWarning] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const upload = useWorkspaceAction()
  const available = files.filter(file => ['image', 'video', 'audio'].includes(file.kind))
  if (imported && choice === imported.id && !available.some(file => file.id === imported.id)) available.unshift(imported)
  const chosen = available.find(file => file.id === choice)
  const target = tracks.find(track => track.kind === (chosen?.kind === 'audio' ? 'voice' : 'video'))
  const duration = chosen?.kind === 'image' ? 2 * fps : Math.floor((chosen?.durationSeconds ?? 0) * fps + 0.001)
  const locked = busy || upload.busy

  async function importFiles(files: File[]) {
    if (!files.length || locked) return
    if (files.length > 20) { setWarning('Selecione até 20 arquivos por vez.'); return }
    setWarning('')
    setBatch([])
    setChoice('')
    const result = await upload.run(files.map(f => f.name + f.size + f.lastModified).join('/'), async () => {
      const rows: Asset[] = []
      for (const file of files) rows.push(await importMedia(projectId, file, crypto.randomUUID()))
      return rows
    })
    reload()
    if (!result || !input.current) return
    setImported(result[0])
    setChoice(result[0].id)
    if (result.length > 1) setBatch(result)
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
      <input hidden ref={input} type="file" aria-label="Arquivo para a montagem" multiple accept=".mp4,.png,.jpeg,.jpg,.webp,.wav,.mp3"
        onChange={event => { const files = Array.from(event.target.files ?? []); event.target.value = ''; void importFiles(files) }} />
      <button className="workspace-button" type="button" disabled={locked} onClick={() => input.current?.click()}>
        {upload.busy ? 'Importando…' : 'Escolher arquivo'}
      </button>
      {batch.length > 0 ? <div><strong>Importados · ainda fora do filme</strong>
        <ol className="file-order">{batch.map((file, i) => <li key={i}>
          {file.thumbnailUrl && <img src={file.thumbnailUrl} alt="" />}<span>{i+1}. {file.filename}</span>
          <button type="button" disabled={locked} className="workspace-button" onClick={() => {
            setBatch(batch.filter((_, n) => n !== i))
            setChoice('')
          }}>Retirar</button></li>)}</ol>
        <button type="button" className="btn-primary" disabled={locked} onClick={async () => {
          if (await edit(additions(timeline, batch))) { setBatch([]); setChoice('') }
        }}>Incluir na ordem acima</button>
      </div> : <><select aria-label="Arquivos do projeto" disabled={locked} value={chosen?.id ?? ''} onChange={event => setChoice(event.target.value)}>
        <option value="">Arquivos do projeto</option>
        {available.map(file => <option key={file.id} value={file.id}>{file.filename}</option>)}
      </select>
      {first && <button type="button" className="text-button" disabled={locked} onClick={first}>Primeiros arquivos</button>}
      {next && <button type="button" className="text-button" disabled={locked} onClick={next}>Mais arquivos</button>}
      <button type="button" className="btn-primary" disabled={locked || !chosen || !duration || !target} onClick={append}>Adicionar clipe</button></>}
    </div>
    {warning && <p role="alert">{warning}</p>}
    {chosen && !batch.length && <p>{available.some(file => file.id === chosen.id) ? 'Selecionado · ' + chosen.filename : ''} · use Adicionar clipe para inserir.</p>}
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
