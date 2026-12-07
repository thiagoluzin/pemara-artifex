import { SceneLighting } from './SceneLighting'
import { MotionStudio } from './MotionStudio'
import { useRef, useState } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { ContinueFrame } from './ProductionActions'
import { ReferencePicker } from '../components/ReferencePicker'
import { Feedback } from './Shared'
import { endFrame } from './timelineTypes'
import type { Character, CinemaBoardData, TakeVersion, TimelineResponse } from './timelineTypes'
import type { Asset, Page, ProjectDetail } from './types'

const STATUS = { PENDING: 'Aguardando revisão', APPROVED: 'Aprovada', REJECTED: 'Rejeitada' }

function SceneWardrobe({url, projectId, character, sceneId, changed}: {
  url: string; projectId: string; character: Character; sceneId: string; changed: () => void
}) {
  const saved = character.sceneLooks?.[sceneId]
  const [wardrobe, setWardrobe] = useState(saved?.wardrobe ?? '')
  const [refs, setRefs] = useState<string[]>(saved?.referenceAssetIds ?? (character.referenceAssetIds.length ? character.referenceAssetIds.slice(0, 3) : ['']))
  const action = useWorkspaceAction()
  const dirty = !saved || saved.wardrobe !== wardrobe || refs.join() !== saved.referenceAssetIds.join()
  return <form className="cinema-request" onSubmit={async event => {
    event.preventDefault()
    if (await action.json(url + '/characters/' + character.id, 'PATCH', {
      name: character.name, appearance: character.appearance, referenceAssetIds: character.referenceAssetIds,
      expectedRevision: character.revision, sceneLook: {sceneId, wardrobe, referenceAssetIds: refs},
    })) changed()
  }}>
    <label className="field">Figurino da cena<textarea maxLength={2000} value={wardrobe} onChange={e => setWardrobe(e.target.value)} /></label>
    {refs.map((id, i) => <ReferencePicker key={`scene-ref-${sceneId}-${i}`} projectId={projectId} label={'Imagem da cena ' + (i+1)} value={id}
      exclude={refs.filter((_, n) => n !== i)} onChange={next => setRefs(refs.map((old,n) => n === i ? next : old))} />)}
    <div className="workspace-actions">
      {refs.length < 3 && <button type="button" onClick={() => setRefs([...refs, ''])}>Adicionar imagem da cena</button>}
      {refs.length > 1 && <button type="button" onClick={() => setRefs(refs.slice(0,-1))}>Remover última imagem</button>}
      <button type="submit" disabled={action.busy || !dirty || !refs.every(Boolean)}>Salvar ficha da cena</button>
      {!dirty && <a className="workspace-button" href={`#cinema/${projectId}/elenco/${sceneId}/${character.id}`}>Abrir cena com {character.name} no Cinema</a>}
    </div><Feedback error={action.error?.message} />
  </form>
}

function Characters({ url, items, assets, writable, changed, scenes, sceneId, projectId }: {
  url: string; items: Character[]; assets: Asset[]; writable: boolean; changed: () => void
  scenes: ProjectDetail['scenes']; sceneId?: string; projectId: string
}) {
  const action = useWorkspaceAction()
  const [id, setId] = useState('')
  const [add, setAdd] = useState(false)
  const character = items.find((item) => item.id === id)
  const [selectedScene, setScene] = useState(sceneId ?? '')
  const scene = scenes.find(s => s.id === selectedScene) ?? scenes.find(s => s.id === sceneId) ?? scenes[0]
  return <section className="workspace-panel" aria-label="Personagens">
    <header className="outline-heading"><h2>Personagens e referências</h2>
      {writable && <button type="button" className="workspace-button" onClick={() => { setAdd(!add); setId('') }}>Novo personagem</button>}
    </header>
    {items.length === 0 && !add && <p className="item-meta">Cadastre os personagens e suas imagens de referência.</p>}
    <div className="workspace-actions">{items.map((item) => <button type="button" className="workspace-tab"
      aria-pressed={id === item.id} key={item.id} onClick={() => { setAdd(false); setId(item.id) }}>{item.name}</button>)}</div>
    {character && !writable && <p>{character.appearance}</p>}
    {writable && (add || character) && <form className="cinema-request" key={`${id}-${character?.revision}`} onSubmit={async (event) => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      const result = await action.json<Character>(`${url}/characters${id ? `/${id}` : ''}`, id ? 'PATCH' : 'POST', {
        name: data.get('name'), appearance: data.get('appearance'), referenceAssetIds: data.getAll('references'),
        expectedRevision: character?.revision,
      })
      if (result) { setAdd(false); setId(result.id); changed() }
    }}>
      <label className="field">Nome do personagem<input name="name" required maxLength={120} defaultValue={character?.name} /></label>
      <label className="field">Descrição visual<textarea name="appearance" maxLength={2000} rows={3} defaultValue={character?.appearance} /></label>
      {assets.some((asset) => asset.kind === 'image') && <label className="field">Imagens de referência
        <select name="references" multiple defaultValue={character?.referenceAssetIds} size={Math.min(5, assets.filter((asset) => asset.kind === 'image').length)}>
          {assets.filter((asset) => asset.kind === 'image').map((asset) => <option key={asset.id} value={asset.id}>{asset.filename}</option>)}
        </select></label>}
      <button type="submit" className="workspace-button" disabled={action.busy}>Salvar personagem</button>
    </form>}
    {character && writable && scene && <><label className="field">Cena do figurino<select aria-label="Cena do figurino" value={scene.id} onChange={e=>setScene(e.target.value)}>
      {scenes.map(s => <option key={s.id} value={s.id}>{s.title}</option>)}
    </select></label><SceneWardrobe key={[scene.id,character.id,character.revision].join('/')} character={character} sceneId={scene.id} projectId={projectId} url={url} changed={changed} /></>}
    {character && <div className="cinema-references">
      {assets.filter((asset) => character.referenceAssetIds.includes(asset.id) && asset.thumbnailUrl).map((asset) =>
        <figure key={asset.id}><img src={asset.thumbnailUrl ?? ''} alt={asset.filename} />
          {writable && <figcaption><a href={'#cinema/' + asset.projectId + '/' + asset.id}>Gerar take com {character.name}</a></figcaption>}</figure>)}
    </div>}
    <Feedback error={action.error?.message} />
  </section>
}

function Compare({ first, second, writable }: { first: TakeVersion; second?: TakeVersion; writable: boolean }) {
  const left = useRef<HTMLVideoElement>(null)
  const right = useRef<HTMLVideoElement>(null)
  const [time, setTime] = useState(0)
  const max = Math.min(first.asset.durationSeconds ?? 0, second?.asset.durationSeconds ?? first.asset.durationSeconds ?? 0)
  function seek(seconds: number) {
    if (left.current?.readyState) left.current.currentTime = seconds
    if (right.current?.readyState) right.current.currentTime = seconds
    setTime(seconds)
  }
  const receipt = first.parameters.receipt
  const frame = receipt?.frames && receipt.fps ? Math.min(receipt.frames - 1, Math.floor(time * receipt.fps)) : undefined
  return <div className="cinema-selection">
    <div className="cinema-previews">
      <figure className="cinema-preview"><figcaption>{first.asset.filename}</figcaption>
        <video ref={left} src={first.asset.previewUrl ?? undefined} controls playsInline preload="metadata" aria-label="Versão selecionada"
          onTimeUpdate={(event) => {
            const video = event.currentTarget
            setTime(Math.min(video.currentTime, max))
            const other = right.current
            if (other?.readyState && Math.abs(other.currentTime - video.currentTime) > 0.12)
              other.currentTime = Math.min(video.currentTime, max)
            if (!video.paused && second && video.currentTime >= max) video.pause()
          }}
          onPlay={() => { if (right.current) void right.current.play().catch(() => undefined) }}
          onPause={() => right.current?.pause()} />
      </figure>
      {second && <figure className="cinema-preview"><figcaption>{second.asset.filename}</figcaption>
        <video ref={right} src={second.asset.previewUrl ?? undefined} muted playsInline preload="metadata" aria-label="Versão de comparação" />
      </figure>}
    </div>
    {max > 0 && <label className="field">Posição da comparação · {time.toFixed(2).replace('.', ',')} s
      <input type="range" min="0" max={max} step=".001" value={time} onChange={(event) => seek(Number(event.target.value))} />
    </label>}
    {writable && <ContinueFrame video={first.asset} displayedFrame={frame} />}
  </div>
}

export function CinemaBoard({ detail, sceneId, initialTake, onChange }: { detail: ProjectDetail; sceneId?: string; initialTake?: string; onChange: () => void }) {
  const projectId = detail.project.id
  const url = `/v1/projects/${projectId}/cinema`
  const board = useWorkspaceResource<CinemaBoardData>(url)
  const media = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId, limit: 100 }))
  const action = useWorkspaceAction()
  const [takeId, setTake] = useState(initialTake ?? '')
  const [versionId, setVersion] = useState('')
  const [comparison, setComparison] = useState('')
  const [added, setAdded] = useState('')
  const writable = !detail.project.archivedAt
  const assets = media.data?.items ?? []
  const takes = detail.takes.filter((take) => (!sceneId || sceneId === take.sceneId) && !take.archivedAt && detail.scenes.some((scene) => scene.id === take.sceneId && !scene.archivedAt))
  const take = takes.find((item) => item.id === takeId) ?? takes[0]
  const versions = board.data?.versions.filter((item) => item.takeId === take?.id && item.asset) ?? []
  const version = versions.find((item) => item.id === versionId) ?? versions[0]
  const other = versions.find((item) => item.id === comparison && item.id !== version?.id)
  const versionUrl = `${url}/takes/${take?.id}/versions`

  function refresh() { board.reload(); onChange() }

  async function addApproved() {
    if (!version) return
    const timelineUrl = `/v1/projects/${projectId}/timeline`
    const value = await action.run(`append-${version.id}`, async (requestId) => {
      const { timeline } = await apiRequest<TimelineResponse>(timelineUrl)
      const track = timeline?.tracks.find((item) => item.kind === 'video')
      if (!timeline || !track) return null
      const startFrame = Math.max(0, ...timeline.clips.filter((clip) => clip.trackId === track.id).map(endFrame))
      const sourceOutFrame = Math.floor((version.asset.durationSeconds ?? 0) * timeline.fps + 0.001)
      return apiRequest(timelineUrl, { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ requestId, expectedRevision: timeline.revision, operations: [
          { op: 'add', trackId: track.id, assetId: version.asset.id, takeVersionId: version.id, startFrame, sourceOutFrame },
        ] }) })
    })
    if (value) { setAdded('Versão adicionada à montagem.'); onChange() }
    else if (value === null) setAdded('Crie a montagem na aba Continuação e edição.')
  }

  return <>
    <Feedback loading={board.loading} error={board.error ?? media.error} onRetry={() => { board.reload(); media.reload() }} />
    {board.data && <SceneLighting key={projectId} projectId={projectId} assets={assets} writable={writable} />}
    {board.data && <Characters url={url} items={board.data.characters} assets={assets} writable={writable} changed={refresh}
      projectId={projectId} sceneId={sceneId} scenes={detail.scenes.filter(s=>!s.archivedAt && !detail.episodes.find(e=>e.id===s.episodeId)?.archivedAt)} />}
    <section className="workspace-panel" aria-label="Versões de takes">
      <h2>Versões de takes</h2>
      {!take ? <p className="item-meta">Crie uma cena e um take na aba Estrutura.</p> : <>
        <label className="field">Take<select aria-label="Take" value={take.id} onChange={(event) => { setTake(event.target.value); setVersion(''); setComparison(''); setAdded('') }}>
          {takes.map((item) => <option value={item.id} key={item.id}>{detail.scenes.find((scene) => scene.id === item.sceneId)?.title} · {item.title}</option>)}
        </select></label>
        {writable && <form className="cinema-form" onSubmit={async (event) => {
          event.preventDefault()
          const form = new FormData(event.currentTarget)
          const row = await action.json<TakeVersion>(versionUrl, 'POST', { assetId: form.get('asset'), style: form.get('style') })
          if (row) { setVersion(row.id); refresh() }
        }}>
          <label className="field">Vídeo do projeto<select name="asset" required>
            <option value="">Selecione</option>
            {assets.filter((asset) => asset.kind === 'video').map((asset) => <option value={asset.id} key={asset.id}>{asset.filename}</option>)}
          </select></label>
          <label className="field">Estilo (opcional)<input name="style" maxLength={120} /></label>
          <button type="submit" className="workspace-button" disabled={action.busy || !assets.some((asset) => asset.kind === 'video')}>Registrar versão</button>
        </form>}
      </>}
      {version && <div className="cinema-selection">
        <div className="cinema-form">
          <label className="field">Versão para revisão<select aria-label="Versão para revisão" value={version.id} onChange={(event) => { setVersion(event.target.value); setAdded('') }}>
            {versions.map((item, index) => <option value={item.id} key={item.id}>V{versions.length - index} · {item.asset.filename} · {STATUS[item.status]}</option>)}
          </select></label>
          <label className="field">Comparar com<select aria-label="Comparar com" value={other?.id ?? ''} onChange={(event) => setComparison(event.target.value)}>
            <option value="">Selecione outra versão</option>
            {versions.filter((item) => item.id !== version.id).map((item) => <option value={item.id} key={item.id}>V{versions.length - versions.indexOf(item)} · {item.asset.filename}</option>)}
          </select></label>
        </div>
        <Compare key={`${version.id}-${other?.id}`} first={version} second={other} writable={writable} />
        {version.asset.mime === 'video/mp4' && <details><summary>Direção e análise do movimento</summary>
          <MotionStudio key={version.id} refs={version.parameters.receipt?.motion ? version.parameters.referenceAssetIds : []}
            motion={version.parameters.receipt?.motion} video={version.asset} /></details>}
        {writable && version.parameters.referenceAssetIds?.length === 1 &&
          version.parameters.model === 'h3_base_native' && <a className="workspace-button"
            href={'#cinema/' + projectId + '/' + version.parameters.referenceAssetIds[0]}>Gerar variação com a mesma âncora</a>}
        <p className="item-meta">{STATUS[version.status]}{version.reviewNote ? ` · ${version.reviewNote}` : ''}</p>
        <details className="cinema-digest"><summary>Proveniência e SHA-256</summary>
          <p className="item-meta">{version.parameters.model ?? 'Importado'}{version.parameters.seed != null ? ` · Seed ${version.parameters.seed}` : ''}
            {version.parameters.style ? ` · ${version.parameters.style}` : ''}</p>
          <code>{version.asset.sha256}</code>
        </details>
        {writable && <form className="cinema-form" key={version.id} onSubmit={async (event) => {
          event.preventDefault()
          const fields = new FormData(event.currentTarget, (event.nativeEvent as SubmitEvent).submitter)
          const status = fields.get('decision')
          if (status && await action.json(`${versionUrl}/${version.id}/review`, 'POST', { sha256: version.asset.sha256, status, note: fields.get('note') })) refresh()
        }}>
          <label className="field">Nota de revisão<input name="note" maxLength={2000} defaultValue={version.reviewNote} /></label>
          <button type="submit" name="decision" value="APPROVED" className="workspace-button" disabled={action.busy}>Aprovar versão</button>
          <button type="submit" name="decision" value="REJECTED" className="workspace-button" disabled={action.busy}>Rejeitar versão</button>
        </form>}
        {writable && version.status === 'APPROVED' && <button type="button" className="workspace-button" disabled={action.busy} onClick={() => void addApproved()}>Adicionar versão aprovada à montagem</button>}
        {added && <p role="status" className="item-meta">{added}</p>}
        {writable && <form className="cinema-form" key={`marker-${version.id}`} onSubmit={async (event) => {
          event.preventDefault()
          const form = event.currentTarget
          const fields = new FormData(form)
          if (await action.json(`${versionUrl}/${version.id}/markers`, 'POST', {
            sha256: version.asset.sha256, frame: Number(fields.get('frame')), note: fields.get('note'),
          })) { form.reset(); refresh() }
        }}>
          <label className="field">Quadro (a partir de 0)<input type="number" name="frame" min="0" required /></label>
          <label className="field">Defeito observado<input name="note" required maxLength={500} /></label>
          <button type="submit" className="workspace-button" disabled={action.busy}>Marcar quadro</button>
        </form>}
        {version.markers.length > 0 && <ul className="cinema-markers">
          {version.markers.map((marker) => <li key={marker.id}><strong>Quadro {marker.frame}</strong> · {marker.note}</li>)}
        </ul>}
      </div>}
      <Feedback error={action.error?.message} />
    </section>
  </>
}
