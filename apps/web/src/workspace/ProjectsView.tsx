import { useState } from 'react'
import type { FormEvent } from 'react'
import { apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import type { Page, Project, ProjectCard, ProjectStorageOperation } from './types'
import { PROJECT_KINDS, PROJECT_STORAGE_RESULT, SHORT_DATE } from './types'
import { Feedback, PageControls } from './Shared'
import { ProjectStorageActions } from './ProjectStorageActions'
import { ProjectPackageImport } from './ProjectPackageImport'

export function ProjectFields({ project }: { project?: Project }) {
  return (
    <>
      <label className="field">Nome do projeto<input name="name" required maxLength={160} defaultValue={project?.name} /></label>
      <div className="workspace-form-row">
        <label className="field">Tipo de projeto<select name="kind" defaultValue={project?.kind ?? 'film'}>
          {Object.entries(PROJECT_KINDS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <label className="field">Proporção<select name="aspectRatio" defaultValue={project?.aspectRatio ?? '16:9'}>
          {[...new Set(['16:9', '9:16', '1:1', '4:3', '2.39:1', project?.aspectRatio ?? '16:9'])].map((ratio) => <option key={ratio}>{ratio}</option>)}
        </select></label>
      </div>
      <label className="field">Resumo<textarea name="summary" rows={2} maxLength={4000} defaultValue={project?.summary} /></label>
    </>
  )
}

function ProjectTileCover({ name, coverUrl }: { name: string; coverUrl?: string | null }) {
  const [failed, setFailed] = useState(false)
  const hue = Array.from(name).reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 360, 200)
  const initials = name.split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase()
  return coverUrl && !failed ? <img className="flow-tile-cover" src={coverUrl} alt="" loading="lazy" onError={() => setFailed(true)} />
    : <span aria-hidden="true" className="project-monogram" style={{ background: 'hsl(' + hue + ' 38% 26%)' }}>{initials}</span>
}

export function ProjectLinks({ items, gallery = false, onFinish, onRefresh }: {
  items: ProjectCard[]; gallery?: boolean; onFinish?: (operation: ProjectStorageOperation) => void; onRefresh?: () => void
}) {
  if (gallery) {
    return (
      <div className="flow-projects-gallery">
        <ul className="flow-gallery-list">
          {items.map(({ project, sceneCount, coverUrl }) => (
            <li key={project.id} className="flow-project-tile">
              <a className="flow-project-tile-link" href={`#projetos/${project.id}`}>
                <ProjectTileCover name={project.name} coverUrl={coverUrl} />
                <div className="flow-tile-stage" aria-hidden="true">
                  <span className="flow-tile-badge">{project.aspectRatio}</span>
                </div>
                <div className="flow-tile-scrim">
                  <strong>{project.name}</strong>
                  <span>{PROJECT_KINDS[project.kind]} · {sceneCount} {sceneCount === 1 ? 'cena' : 'cenas'} · {project.archivedOnDisk ? 'No G:' : project.archivedAt ? 'Arquivado' : SHORT_DATE.format(new Date(project.updatedAt))}</span>
                </div>
              </a>
              {onFinish && onRefresh ? (
                <div className="flow-project-manage-footer">
                  {!project.archivedAt && !project.archivedOnDisk && !project.storageOperation && (
                    <a className="workspace-button flow-project-flow-btn" href={`#projetos/${project.id}/timeline`}>Continuar edição</a>
                  )}
                  {project.archivedOnDisk !== undefined && <details className="studio-disclosure" open={project.storageOperation ? true : undefined}>
                    <summary>Gerenciar projeto</summary>
                    <ProjectStorageActions compact project={project} onFinish={onFinish} onRefresh={onRefresh} />
                  </details>}
                </div>
              ) : (
                <a className="flow-tile-open" href={`#flow/${project.id}`}>Flow →</a>
              )}
            </li>
          ))}
        </ul>
      </div>
    )
  }
  if (onFinish && onRefresh) {
    return (
      <ul className="flow-projects-manage-grid">
        {items.map(({ project, sceneCount, coverUrl }) => (
          <li key={project.id} className="flow-project-manage-card">
            <a className="flow-project-tile-link" href={`#projetos/${project.id}`}>
              <ProjectTileCover name={project.name} coverUrl={coverUrl} />
              <div className="flow-tile-stage">
                <span className="flow-tile-badge">{project.aspectRatio}</span>
                <span className="flow-tile-status">
                  {project.archivedOnDisk ? 'No G:' : project.archivedAt ? 'Arquivado' : SHORT_DATE.format(new Date(project.updatedAt))}
                </span>
              </div>
              <div className="flow-tile-scrim">
                <strong>{project.name}</strong>
                <span>{PROJECT_KINDS[project.kind]} · {sceneCount} {sceneCount === 1 ? 'cena' : 'cenas'}</span>
              </div>
            </a>
            <div className="flow-project-manage-footer">
              {!project.archivedAt && !project.archivedOnDisk && (
                <a className="workspace-button flow-project-flow-btn" href={`#flow/${project.id}`}>Abrir montagem</a>
              )}
              {project.archivedOnDisk !== undefined && <details className="studio-disclosure" open={project.archivedAt || project.storageOperation ? true : undefined}>
                <summary>Gerenciar projeto</summary>
                <ProjectStorageActions compact project={project} onFinish={onFinish} onRefresh={onRefresh} />
              </details>}
            </div>
          </li>
        ))}
      </ul>
    )
  }
  return (
    <ul className="workspace-list">
      {items.map(({ project, sceneCount }) => (
        <li key={project.id}>
          <a className="workspace-item-link" href={`#projetos/${project.id}`}>
            <strong>{project.name}</strong>
            <span className="item-meta">{PROJECT_KINDS[project.kind]} · {sceneCount} {sceneCount === 1 ? 'cena' : 'cenas'}</span>
            <span className="item-date">{project.archivedOnDisk ? 'No G:' : project.archivedAt ? 'Arquivado' : SHORT_DATE.format(new Date(project.updatedAt))}</span>
          </a>
        </li>
      ))}
    </ul>
  )
}

export function ProjectsView({ search, onChange, initialCreate = false, continuing }: {
  initialCreate?: boolean; continuing?: boolean; search: string; onChange: () => void
}) {
  const [archived, setArchived] = useState(false)
  const [creating, setCreating] = useState(initialCreate)
  const [page, setPage] = useState<{ search: string; cursor: string }>()
  const [notice, setNotice] = useState('')
  const cursor = page?.search === search ? page.cursor : undefined
  const resource = useWorkspaceResource<Page<ProjectCard>>(apiUrl('/v1/projects', { search, cursor, status: archived ? 'archived' : 'active' }))
  const action = useWorkspaceAction()

  function stored(operation: ProjectStorageOperation) {
    setNotice(PROJECT_STORAGE_RESULT[operation])
    setPage(undefined)
    resource.reload()
    onChange()
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    const project = await action.json<Project>('/v1/projects', 'POST', data)
    if (project) {
      onChange()
      window.location.hash = continuing ? `#biblioteca/${project.id}/continuar` : `#projetos/${project.id}`
    }
  }

  return (
    <>
      <header className="workspace-header">
        <h1>Projetos</h1>
        <button className={creating ? 'workspace-button' : 'btn-primary'} type="button" aria-expanded={creating} onClick={() => setCreating(!creating)}>{creating ? 'Fechar formulário' : 'Novo projeto'}</button>
      </header>
      {creating && <form className="workspace-panel workspace-form" onSubmit={(event) => void create(event)} aria-label="Novo projeto">
        {continuing && <p className="item-meta">Depois de criar o projeto, você poderá importar o vídeo para continuar a cena.</p>}
        <fieldset disabled={action.busy}>
          <ProjectFields />
          <button className="btn-primary" type="submit">{action.busy ? 'Salvando…' : 'Criar projeto'}</button>
        </fieldset>
        <Feedback error={action.error?.message} />
      </form>}
      <ProjectPackageImport onRestored={(projectId) => {
        onChange()
        window.location.hash = `#projetos/${projectId}`
      }} />

      <section className="workspace-panel" aria-label="Lista de projetos">
        <div className="workspace-tabs" role="group" aria-label="Estado dos projetos">
          <button type="button" className="workspace-tab" aria-pressed={!archived} onClick={() => { setArchived(false); setPage(undefined) }}>Ativos</button>
          <button type="button" className="workspace-tab" aria-pressed={archived} onClick={() => { setArchived(true); setPage(undefined) }}>Arquivados</button>
        </div>
        {notice && <p className="item-meta" role="status">{notice}</p>}
        <Feedback loading={resource.loading} error={resource.error} onRetry={resource.reload} />
        {resource.data && (resource.data.items.length
          ? <ProjectLinks items={resource.data.items} onFinish={stored} onRefresh={resource.reload} />
          : <p className="workspace-empty">{search ? 'Nenhum projeto encontrado para esta busca.' : archived ? 'Nenhum projeto arquivado.' : 'Crie um projeto para organizar suas cenas e mídias.'}</p>)}
        <PageControls back={cursor ? () => setPage(undefined) : undefined} next={resource.data?.nextCursor ? () => {
          const nextCursor = resource.data?.nextCursor
          if (nextCursor) setPage({ search, cursor: nextCursor })
        } : undefined} />
      </section>
    </>
  )
}
