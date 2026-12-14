import { importMedia, additions } from './importMedia'
import { useEffect, useRef, useState } from 'react'
import { apiRequest, extractVideoFrame, useWorkspaceAction } from './api'
import type { Asset, Project } from './types'
import type { Timeline } from './timelineTypes'
import { Feedback } from './Shared'

interface Entry { file: File; id: string }
function Preview({ file }: { file: File }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    const src = URL.createObjectURL(file)
    setUrl(src)
    return () => URL.revokeObjectURL(src)
  }, [file])
  return file.type.startsWith('image/') ? <img alt="" src={url || undefined} />
    : file.type.startsWith('video/') ? <video muted playsInline preload="metadata" src={url || undefined} /> : <span>Áudio</span>
}

function write<T>(path: string, requestId: string, data: object, method = 'POST') {
  return apiRequest<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...data, requestId }) })
}

export function StartWithFiles({ task, onChange, source }: {
  task: 'continue' | 'movie' | 'sound'; onChange: () => void; source?: Asset
}) {
  const movie = task === 'movie'
  const [files, setFiles] = useState<Entry[]>([])
  const [title, setTitle] = useState(source?.filename.replace(/\.[^.]+$/, '').slice(0, 150) ?? '')
  const [notice, setNotice] = useState('')
  const [step, setStep] = useState('')
  const chooser = useRef<HTMLInputElement>(null)
  const action = useWorkspaceAction()
  const [ids] = useState(() => Array.from({length: 5}, () => crypto.randomUUID()))
  const [project, setProject] = useState<Project>()
  const [locked, setLocked] = useState(false)
  const [vertical, setVertical] = useState(false)
  function choose(input: FileList | null) {
    if (!input?.length) return
    const next = Array.from(input)
    if (next.length + (movie ? files.length : 0) > 20) return setNotice('Selecione até 20 arquivos por vez.')
    if (next.some(file => !file.size || file.size > 256 * 1024 * 1024 ||
      !(movie ? /\.(mp4|png|jpe?g|webp|wav|mp3)$/i : /\.mp4$/i).test(file.name))) {
      return setNotice('Confira o formato e o tamanho dos arquivos antes de incluir a seleção.')
    }
    const rows = next.map(file => ({ file, id: crypto.randomUUID() }))
    setNotice('')
    if (!title) setTitle(next[0].name.replace(/\.[^.]+$/, '').slice(0, 150))
    setFiles(movie ? files.concat(rows) : rows)
  }
  async function start() {
    const route = location.hash
    const done = await action.run(task, async () => {
      setStep('Preparando o projeto…')
      const created = project ?? await write<Project>('/v1/projects', ids[0], {
        name: title.trim(), kind: 'film', aspectRatio: vertical ? '9:16' : '16:9',
      })
      setProject(created)
      onChange()
      const items: Asset[] = []
      if (source) {
        items.push(await write<Asset>('/v1/assets/' + source.id + '/copy-to-project', ids[1], { projectId: created.id }))
      }
      for (const {file, id} of files) {
        setStep('Importando ' + (items.length + 1) + ' de ' + files.length + ' · ' + file.name)
        items.push(await importMedia(created.id, file, id))
      }
      if (task === 'continue') {
        setStep('Preparando o último quadro…')
        const anchor = await extractVideoFrame(items[0].id, 'last', ids[2], created.id)
        return '#cinema/' + created.id + '/' + anchor.id + '/continuar/' + (anchor.height && anchor.width && anchor.height > anchor.width ? 'vertical' : 'horizontal')
      }
      if (task === 'sound') return '#sonus/' + created.id + '/som/' + items[0].id
      setLocked(true)
      const path = '/v1/projects/' + created.id + '/timeline'
      const timeline = await write<Timeline>(path, ids[3], {width: vertical ? 1080 : 1920, height: vertical ? 1920 : 1080})
      await write(path, ids[4], { expectedRevision: timeline.revision, operations: additions(timeline, items) }, 'PATCH')
      return '#flow/' + created.id
    })
    if (done && route === location.hash) location.hash = done
  }
  return <section className="workspace-panel file-start" aria-label="Começar por arquivo">
    {!source && <>
      <input hidden ref={chooser} type="file" multiple={movie} aria-label="Arquivos para começar" accept={movie ? '.mp4,.png,.jpg,.jpeg,.webp,.wav,.mp3' : '.mp4'}
        onChange={e => { choose(e.target.files); e.target.value = '' }} />
      <button className={files.length ? 'workspace-button' : 'btn-primary'} disabled={action.busy || locked}
        onClick={() => chooser.current?.click()} type="button">{movie ? 'Escolher fotos e vídeos' : 'Escolher vídeo do computador'}</button>
      <p>{movie ? 'Até 20 fotos, vídeos MP4 H.264 ou áudios WAV e MP3. Fotos ficam 2 s cada.' : 'MP4 H.264.'} Até 256 MiB por arquivo.</p>
    </>}
    {notice && <p role="alert">{notice}</p>}
    {(!!source || !!files.length) && <>
      {source && <h2>Juntar com outro vídeo</h2>}
      {source && <p>Uma cópia de {source.filename} vai iniciar a montagem. O original continua na Galeria.</p>}
      <ol className="file-order">{files.map(({ file, id }, i) => <li key={id}>
        <Preview file={file} /><span>{i+1}. {file.name}</span>
        <button type="button" className="workspace-button" disabled={action.busy || locked} onClick={() => setFiles(files.filter(row => row.id !== id))}>Retirar</button>
      </li>)}</ol>
      <label className="field">Salvar em um novo projeto<input value={title} maxLength={160} disabled={action.busy || !!project} onChange={e => setTitle(e.target.value)} /></label>
      {movie && <label className="field">Formato do filme<select value={vertical ? 'v' : 'h'} disabled={action.busy || !!project} onChange={e => setVertical(e.target.value === 'v')}>
        <option value="h">Horizontal · TV e computador</option><option value="v">Vertical · celular</option>
      </select></label>}
      <p>{movie ? 'Os arquivos serão incluídos na ordem acima. Vídeos podem passar pela análise de fundo do estúdio.' : 'O original será preservado. A geração exige outra confirmação.'}</p>
      <button type="button" className="btn-primary" disabled={!title.trim() || action.busy} onClick={() => void start()}>
        {action.busy ? step : movie ? 'Incluir na montagem' : task === 'sound' ? 'Preparar som do vídeo' : 'Preparar continuação'}</button>
    </>}
    <Feedback error={action.error?.message} />
    {project && action.error && <a href={'#projetos/' + project.id}>Abrir o projeto já criado</a>}
  </section>
}
