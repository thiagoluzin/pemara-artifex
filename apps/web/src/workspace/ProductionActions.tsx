import { useState } from 'react'
import { apiRequest, apiUrl, extractVideoFrame, useWorkspaceAction, useWorkspaceResource } from './api'
import { Feedback } from './Shared'
import type { Asset, Page, ProjectCard } from './types'

async function derive(url: string, payload: object, requestId: string) {
  return apiRequest<Asset>(url, { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...payload, requestId }) })
}

export function CopyToProject({ assetId }: { assetId: string }) {
  const [open, setOpen] = useState(false)
  const [destination, setDestination] = useState('')
  const [search, setSearch] = useState('')
  const [saved, setSaved] = useState<Asset>()
  const projects = useWorkspaceResource<Page<ProjectCard>>(open ? apiUrl('/v1/projects', {limit:100, search}) : null)
  const action = useWorkspaceAction()
  return <div className="cinema-selection">
    <button className="workspace-button" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>Adicionar a um projeto</button>
    {open && <fieldset className="cinema-form" disabled={action.busy}>
      <legend>Copiar da galeria</legend>
      <label className="field">Buscar projeto<input value={search} onChange={e => {setSearch(e.target.value); setDestination(''); setSaved(undefined)}} /></label>
      <label className="field">Projeto de destino<select value={destination} onChange={e => { setDestination(e.target.value); setSaved(undefined) }}>
        <option value="">Selecione</option>{projects.data?.items.map(({project}) => <option key={project.id} value={project.id}>{project.name}</option>)}
      </select></label>
      <button className="workspace-button" disabled={!destination} type="button" onClick={async () => {
        setSaved(await action.run(assetId + destination, id => derive('/v1/assets/' + assetId + '/copy-to-project', { projectId: destination }, id)))
      }}>Salvar cópia no projeto</button>
      <Feedback error={action.error?.message ?? projects.error} />
      {saved && <a href={'#biblioteca/' + saved.projectId}>Abrir mídia do projeto</a>}
    </fieldset>}
  </div>
}

export function ContinueFrame({ video, displayedFrame }: { video: Asset; displayedFrame?: number }) {
  const [frame, setFrame] = useState('0')
  const [anchor, setAnchor] = useState<Asset>()
  const action = useWorkspaceAction()
  return <fieldset className="cinema-form" disabled={action.busy}>
    <legend>Continuar deste quadro</legend>
    {displayedFrame !== undefined && <button type="button" className="workspace-button" onClick={() => { setFrame(String(displayedFrame)); setAnchor(undefined) }}>Usar quadro exibido ({displayedFrame})</button>}
    <label className="field">Quadro de partida (a partir de 0)<input type="number" min="0" step="1" value={frame}
      onChange={e => { setFrame(e.target.value); setAnchor(undefined) }} /></label>
    <button type="button" className="workspace-button" disabled={!/^\d+$/.test(frame)} onClick={async () => {
      setAnchor(await action.run(video.id + '/' + frame, id => extractVideoFrame(video.id, Number(frame), id, video.projectId)))
    }}>Preparar âncora</button>
    <Feedback error={action.error?.message} />
    {anchor && <><img width="160" src={anchor.thumbnailUrl ?? undefined} alt={'Quadro de partida ' + frame} />
      <a className="workspace-button" href={'#cinema/' + video.projectId + '/' + anchor.id}>Continuar no Cinema</a></>}
  </fieldset>
}

