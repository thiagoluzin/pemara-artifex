import { useState } from 'react'
import type { FormEvent } from 'react'
import { apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { Feedback, PageControls } from './Shared'
import { OutlineColumn } from './OutlineColumn'
import { ProjectStart } from './ProjectStart'
import type { OutlineValues } from './OutlineColumn'
import { ProjectFields } from './ProjectsView'
import { ProjectGenerations } from './GenerationJobs'
import { CinemaBoard } from './CinemaBoard'
import { CameraStage } from './CameraStage'
import { TimelinePanel } from './TimelinePanel'
import { CodexDrafts } from './CodexDrafts'
import { PROJECT_KINDS, PROJECT_STORAGE_RESULT, SHORT_DATE } from './types'
import type { BackupReceipt, ChangeReceipt, HistoryEntry, HistoryPage, OutlineItem, ProjectDetail, ProjectStorageOperation } from './types'
import { ProjectStorageActions } from './ProjectStorageActions'

const EVENTS: Record<string, string> = {
  'project.created': 'Projeto criado', 'project.updated': 'Projeto alterado',
  'episode.created': 'Episódio criado', 'episode.updated': 'Episódio alterado',
  'scene.created': 'Cena criada', 'scene.updated': 'Cena alterada',
  'take.created': 'Take criado', 'take.updated': 'Take alterado',
  'asset.registered': 'Mídia importada', 'asset.archived': 'Mídia arquivada',
  'asset.restored': 'Mídia restaurada', 'asset.deleted': 'Mídia apagada',
}

function changeDescription(entry: HistoryEntry) {
  const { before, after, positions } = entry.changes
  const prior = before?.title ?? before?.name
  const current = after?.title ?? after?.name ?? after?.filename
  const values = []
  if (typeof current === 'string') values.push(typeof prior === 'string' && prior !== current ? `${prior} → ${current}` : current)
  if (before && before.archivedAt !== after?.archivedAt) values.push(after?.archivedAt ? 'Arquivado' : 'Restaurado')
  if (after?.cameraPlan && JSON.stringify(before?.cameraPlan) !== JSON.stringify(after.cameraPlan)) values.push('Plano de câmera 3D')
  if (positions?.length) values.push('Ordem alterada')
  return values.join(' · ')
}

function History({ projectId, revision }: { projectId: string; revision: number }) {
  const [before, setBefore] = useState<number>()
  const [backup, setBackup] = useState<BackupReceipt>()
  const resource = useWorkspaceResource<HistoryPage>(apiUrl(`/v1/projects/${projectId}/history`, { beforeRevision: before }))
  const action = useWorkspaceAction()

  async function createBackup() {
    const receipt = await action.json<BackupReceipt>(`/v1/projects/${projectId}/backups`, 'POST', { expectedRevision: revision })
    if (receipt) setBackup(receipt)
  }

  return (
    <section className="workspace-panel history-panel" aria-label="Histórico e backup">
      <div className="workspace-header">
        <h2>Histórico e backup</h2>
        <button type="button" className="workspace-button" disabled={action.busy} onClick={() => void createBackup()}>{action.busy ? 'Verificando e copiando…' : 'Criar backup local'}</button>
      </div>
      <Feedback error={action.error?.message} />
      {backup && <p className="item-meta" role="status">Cópia da revisão {backup.projectRevision} com {backup.assetCount} {backup.assetCount === 1 ? 'arquivo verificado' : 'arquivos verificados'}. <a href={backup.manifestUrl}>Baixar manifesto</a></p>}
      <Feedback loading={resource.loading} error={resource.error} onRetry={resource.reload} />
      {resource.data && <ol className="workspace-list history-list">
        {resource.data.items.map((entry) => <li key={entry.revision}>
          <strong>{EVENTS[entry.action] ?? entry.action}</strong>
          {changeDescription(entry) && <span>{changeDescription(entry)}</span>}
          <span className="item-meta">Revisão {entry.revision} · {SHORT_DATE.format(new Date(entry.createdAt))}</span>
        </li>)}
      </ol>}
      <PageControls back={before ? () => setBefore(undefined) : undefined}
        next={resource.data?.nextBeforeRevision ? () => setBefore(resource.data?.nextBeforeRevision ?? undefined) : undefined} />
    </section>
  )
}

export function ProjectWorkspace({ projectId, initialScene, initialOutline, initialTimeline, initialRepair, initialClipId, onChange }: {
  projectId: string; initialScene?: string; initialOutline?: boolean; initialTimeline?: boolean; initialRepair?: boolean; initialClipId?: string; onChange: () => void
}) {
  const url = `/v1/projects/${projectId}`
  const resource = useWorkspaceResource<ProjectDetail>(url)
  const action = useWorkspaceAction()
  const [episodeId, setEpisode] = useState<string>()
  const [sceneId, setScene] = useState<string | undefined>(initialScene)
  const [takeId, setTake] = useState<string>()
  const [showArchived, setShowArchived] = useState(false)
  const [selectedTab, setTab] = useState<'start' | 'outline' | 'history' | 'generation' | 'cinema' | 'timeline'>(
    initialRepair || initialTimeline ? 'timeline' : initialScene || initialOutline ? 'outline' : 'start',
  )
  const [editing, setEditing] = useState(false)
  const [savedRevision, setSavedRevision] = useState(0)
  const [notice, setNotice] = useState('')
  const detail = resource.data
  if (!detail) return <Feedback loading={resource.loading} error={resource.error} onRetry={resource.reload} />

  const { project } = detail
  const visible = (item: OutlineItem) => showArchived || !item.archivedAt
  const episodes = detail.episodes.filter(visible)
  const episode = episodes.find((item) => item.id === (episodeId ?? detail.scenes.find(s => s.id === sceneId)?.episodeId))
  const scenes = detail.scenes.filter((item) => item.episodeId === (episode?.id ?? null) && visible(item))
  const scene = scenes.find((item) => item.id === sceneId)
  const takes = detail.takes.filter((item) => item.sceneId === scene?.id && visible(item))
  const take = takes.find((item) => item.id === takeId)
  const stored = !!project.archivedOnDisk || !!project.storageOperation
  const canEdit = !project.archivedAt && !stored
  const tab = !canEdit && selectedTab === 'start' ? 'outline' : selectedTab
  const changing = action.busy || savedRevision > project.revision
  const canEditScenes = canEdit && !episode?.archivedAt
  const canEditTakes = canEditScenes && !!scene && !scene.archivedAt

  async function write(path: string, method: 'POST' | 'PATCH', values: object) {
    const updated = await action.json<ChangeReceipt>(path, method, { ...values, expectedRevision: project.revision })
    if (updated) {
      setSavedRevision(updated.projectRevision)
      resource.reload()
      onChange()
    }
    return updated
  }

  async function saveItem(collection: 'episodes' | 'scenes' | 'takes', values: OutlineValues, item?: OutlineItem) {
    if (item) return !!await write(`${url}/${collection}/${item.id}`, 'PATCH', values)
    const path = collection === 'takes' ? `${url}/scenes/${scene?.id}/takes` : `${url}/${collection}`
    const created = await write(path, 'POST', collection === 'scenes' ? { ...values, episodeId: episode?.id ?? null } : values)
    if (!created) return false
    if (collection === 'episodes') { setEpisode(created.entityId); setScene(undefined); setTake(undefined) }
    if (collection === 'scenes') { setScene(created.entityId); setTake(undefined) }
    if (collection === 'takes') setTake(created.entityId)
    return true
  }

  async function updateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (await write(url, 'PATCH', Object.fromEntries(new FormData(event.currentTarget)))) setEditing(false)
  }

  function storageChanged(operation: ProjectStorageOperation) {
    onChange()
    if (operation === 'delete') {
      window.location.hash = '#projetos'
    } else {
      setNotice(PROJECT_STORAGE_RESULT[operation])
      setEditing(false)
      resource.reload()
    }
  }

  return (
    <>
      <header className="workspace-header">
        <div>
          <a className="workspace-back" href="#projetos">Voltar aos projetos</a>
          <h1>{project.name}</h1>
          <p className="item-meta">{PROJECT_KINDS[project.kind]} · {project.aspectRatio}{project.archivedOnDisk ? ' · Arquivado no G:' : project.archivedAt ? ' · Arquivado' : ''}</p>
        </div>
        <div className="workspace-actions">
          {tab !== 'start' && !stored && <a className="workspace-button" href={`#biblioteca/${project.id}`}>Mídia do projeto</a>}
          <details className="studio-disclosure" key={stored ? 'stored' : 'active'} open={stored || undefined}><summary>Gerenciar projeto</summary>
          {canEdit && <button type="button" className="workspace-button" disabled={changing} aria-expanded={editing} onClick={() => setEditing(!editing)}>Editar projeto</button>}
          <ProjectStorageActions project={project} disabled={changing} onFinish={storageChanged} onRefresh={resource.reload} />
          </details>
        </div>
      </header>
      {project.summary && <p className="workspace-summary">{project.summary}</p>}
      {notice && <p className="item-meta" role="status">{notice}</p>}
      {editing && canEdit && <form className="workspace-panel workspace-form" aria-label="Editar projeto" onSubmit={(event) => void updateProject(event)}>
        <fieldset disabled={changing}><ProjectFields project={project} /><button type="submit" className="btn-primary">Salvar projeto</button></fieldset>
      </form>}
      <Feedback error={action.error?.message} onRetry={action.error?.code === 'PROJECT_REVISION_CONFLICT' ? resource.reload : undefined} />
      {changing && <p className="item-meta" role="status">Salvando projeto…</p>}
      {stored ? <section className="workspace-panel" aria-label="Armazenamento do projeto">
        <p className="workspace-empty">{project.storageOperation ? 'Conclua a operação para voltar a acessar o projeto.' : 'O pacote do projeto está no G:. Restaure o projeto para voltar a trabalhar nas mídias.'}</p>
      </section> : <>
      <details className="organize" open={tab !== 'start' || undefined}><summary>Organizar projeto</summary>
      <div className="workspace-tabs" role="group" aria-label="Área do projeto">
        {canEdit && <button type="button" className="workspace-tab" aria-pressed={tab === 'start'} onClick={() => setTab('start')}>Criar</button>}
        <button type="button" className="workspace-tab" aria-pressed={tab === 'outline'} onClick={() => setTab('outline')}>Estrutura</button>
        <button type="button" className="workspace-tab" aria-pressed={tab === 'cinema'} onClick={() => setTab('cinema')}>Cinema</button>
        <button type="button" className="workspace-tab" aria-pressed={tab === 'timeline'} onClick={() => setTab('timeline')}>Continuação e edição</button>
        <button type="button" className="workspace-tab" aria-pressed={tab === 'generation'} onClick={() => setTab('generation')}>Gerações</button>
        <button type="button" className="workspace-tab" aria-pressed={tab === 'history'} onClick={() => setTab('history')}>Histórico e backup</button>
      </div></details>
      {tab === 'start' ? <ProjectStart projectId={projectId} /> : tab === 'outline' ? (
        <>
          <label className="archive-filter"><input type="checkbox" checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} /> Mostrar itens arquivados</label>
          <div className="outline-grid">
            <OutlineColumn kind="episódio" title="Episódios" items={episodes} selected={episode} busy={changing} writable={canEdit}
              empty="Nenhum episódio neste projeto." select={(item) => { setEpisode(item?.id); setScene(undefined); setTake(undefined) }}
              save={(values, item) => saveItem('episodes', values, item)} patch={(item, data) => { void write(`${url}/episodes/${item.id}`, 'PATCH', data) }} />
            <OutlineColumn key={episode?.id ?? 'loose'} kind="cena" title="Cenas" items={scenes} selected={scene} busy={changing} writable={canEditScenes}
              empty={episode ? 'Nenhuma cena neste episódio.' : 'Nenhuma cena avulsa.'} select={(item) => { setScene(item?.id); setTake(undefined) }}
              save={(values, item) => saveItem('scenes', values, item)} patch={(item, data) => { void write(`${url}/scenes/${item.id}`, 'PATCH', data) }} />
            <OutlineColumn key={scene?.id ?? 'select-scene'} kind="take" title="Takes" items={takes} selected={take} busy={changing} writable={canEditTakes}
              empty={scene ? 'Nenhum take nesta cena.' : 'Selecione uma cena para abrir os takes.'} select={(item) => setTake(item?.id)}
              save={(values, item) => saveItem('takes', values, item)} patch={(item, data) => { void write(`${url}/takes/${item.id}`, 'PATCH', data) }} />
          </div>
          {scene && <CameraStage key={scene.id} saved={scene.cameraPlan} aspectRatio={project.aspectRatio} disabled={!canEditTakes || changing}
            cinemaHref={canEditTakes ? `#cinema/${projectId}/cena/${scene.id}` : undefined}
            onSave={async (cameraPlan) => !!await write(`${url}/scenes/${scene.id}`, 'PATCH', { cameraPlan })} />}
          {scene && <section className="workspace-panel"><h2>Produção de {scene.title}</h2><a href={'#projetos/' + projectId + '/cena/' + scene.id}>Link desta cena</a>
            <CinemaBoard key={scene.id + (take?.id ?? '')} detail={detail} sceneId={scene.id} initialTake={take?.id}
              onChange={() => { resource.reload(); onChange() }} /></section>}
        </>
      ) : tab === 'cinema' ? <CinemaBoard detail={detail} onChange={() => { resource.reload(); onChange() }} />
        : tab === 'timeline' ? <>
          <TimelinePanel detail={detail} initialRepair={initialRepair} initialClipId={initialClipId}
            onChange={() => { resource.reload(); onChange() }} />
          <CodexDrafts detail={detail} />
        </>
          : tab === 'generation' ? <ProjectGenerations projectId={projectId} /> : <History key={project.revision} projectId={projectId} revision={project.revision} />}
      </>}
    </>
  )
}
