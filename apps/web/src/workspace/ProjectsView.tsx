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

function ProjectTileArt({ kind }: { kind: Project['kind'] }) {
  if (kind === 'series' || kind === 'mixed') {
    return (
      <svg viewBox="0 0 400 225" className="flow-tile-svg" aria-hidden="true">
        <rect width="400" height="225" fill="#0d0b1a" />
        <rect x="28" y="42" width="46" height="128" fill="#14172b" />
        <rect x="92" y="24" width="62" height="146" fill="#181b33" />
        <rect x="180" y="54" width="54" height="116" fill="#121629" />
        <rect x="262" y="34" width="70" height="136" fill="#191b31" />
        <circle cx="305" cy="68" r="28" fill="#ff6a00" fillOpacity="0.22" />
        <rect x="106" y="60" width="32" height="6" rx="3" fill="#ff6a00" fillOpacity="0.85" />
        <rect x="276" y="84" width="42" height="5" rx="2.5" fill="#4fd1c5" fillOpacity="0.72" />
        <rect x="0" y="168" width="400" height="57" fill="#07080d" />
      </svg>
    )
  }
  if (kind === 'photo') {
    return (
      <svg viewBox="0 0 400 225" className="flow-tile-svg" aria-hidden="true">
        <rect width="400" height="225" fill="#0c0e14" />
        <circle cx="200" cy="92" r="56" fill="#ff6a00" fillOpacity="0.16" />
        <polygon points="182,46 218,46 226,174 174,174" fill="#232934" />
        <polygon points="182,46 200,46 200,174 174,174" fill="#2e3645" />
        <path d="M0 170 L130 144 L260 166 L400 140 L400 225 L0 225 Z" fill="#090b10" />
      </svg>
    )
  }
  if (kind === 'commercial' || kind === 'audio') {
    return (
      <svg viewBox="0 0 400 225" className="flow-tile-svg" aria-hidden="true">
        <rect width="400" height="225" fill="#0b0c10" />
        <circle cx="255" cy="74" r="44" fill="#ff6a00" fillOpacity="0.14" />
        <circle cx="200" cy="88" r="34" fill="#c79b7e" fillOpacity="0.6" />
        <path d="M130 225 C138 156 165 138 200 138 C235 138 262 156 270 225 Z" fill="#171a23" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 400 225" className="flow-tile-svg" aria-hidden="true">
      <rect width="400" height="225" fill="#0b1320" />
      <circle cx="310" cy="56" r="24" fill="#ffd9b3" fillOpacity="0.16" />
      <polygon points="168,74 396,28 396,104" fill="#ff7d29" fillOpacity="0.24" />
      <path d="M0 162 Q100 144 205 158 T400 150 L400 225 L0 225 Z" fill="#0d1826" />
      <polygon points="158,78 173,78 180,168 150,168" fill="#d9e2ec" />
      <rect x="156" y="66" width="18" height="12" rx="2" fill="#182230" />
      <circle cx="165" cy="72" r="4" fill="#ff9e44" />
    </svg>
  )
}

function ProjectTileCover({ kind, coverUrl }: { kind: Project['kind']; coverUrl?: string | null }) {
  const [failed, setFailed] = useState(false)
  return (
    <>
      <ProjectTileArt kind={kind} />
      {coverUrl && !failed && (
        <img className="flow-tile-cover" src={coverUrl} alt="" loading="lazy" onError={() => setFailed(true)} />
      )}
    </>
  )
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
                <ProjectTileCover kind={project.kind} coverUrl={coverUrl} />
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
              <ProjectTileCover kind={project.kind} coverUrl={coverUrl} />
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
        <button className="btn-primary" type="button" aria-expanded={creating} onClick={() => setCreating(!creating)}>{creating ? 'Fechar formulário' : 'Novo projeto'}</button>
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
