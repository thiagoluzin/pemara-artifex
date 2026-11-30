import { useState } from 'react'
import type { FormEvent } from 'react'
import { useWorkspaceAction, useWorkspaceResource } from './api'
import { CodexDrafts } from './CodexDrafts'
import { Feedback } from './Shared'
import { TimelinePanel } from './TimelinePanel'
import { ProjectFields } from './ProjectsView'
import { ProjectStorageActions } from './ProjectStorageActions'
import { PROJECT_STORAGE_RESULT } from './types'
import type { Page, Project, ProjectCard, ProjectDetail, ProjectStorageOperation } from './types'

export function FlowWorkspace({ projectId, onChange }: { projectId?: string; onChange: () => void }) {
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?limit=100')
  const action = useWorkspaceAction()
  const [creating, setCreating] = useState(false)
  const [notice, setNotice] = useState('')
  const items = projects.data?.items ?? []
  const activeId = projectId ?? items[0]?.project.id
  const detail = useWorkspaceResource<ProjectDetail>(activeId ? `/v1/projects/${activeId}` : null)

  function storageChanged(operation: ProjectStorageOperation) {
    onChange()
    if (operation === 'delete') {
      window.location.hash = '#projetos'
    } else {
      setNotice(PROJECT_STORAGE_RESULT[operation])
      projects.reload()
      detail.reload()
    }
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    const created = await action.json<Project>('/v1/projects', 'POST', data)
    if (created) {
      setCreating(false)
      projects.reload()
      onChange()
      window.location.hash = `#flow/${created.id}`
    }
  }

  return (
    <div className="flow-workspace">
      <header className="flow-workspace-header">
        <div>
          <div className="hf-hero-kicker">
            <span className="flow-pill-dot" aria-hidden="true" />
            <span>ARTIFEX · SCENEBUILDER</span>
          </div>
          <h1>Flow Scenebuilder</h1>
          <p className="item-meta">Monte, encadeie e exporte cenas contínuas em 24 fps com prévia em sequência.</p>
        </div>

        <div className="flow-workspace-controls">
          {items.length > 0 && (
            <label className="field hf-compact-field">Projeto no Flow
              <select
                aria-label="Projeto no Flow"
                value={activeId ?? ''}
                onChange={(event) => {
                  const next = event.target.value
                  window.location.hash = next ? `#flow/${next}` : '#flow'
                }}
              >
                {projectId && !items.some((entry) => entry.project.id === projectId) && (
                  <option value={projectId}>{detail.data?.project.name ?? 'Projeto selecionado'}</option>
                )}
                {items.map(({ project }) => (
                  <option key={project.id} value={project.id}>{project.name}</option>
                ))}
              </select>
            </label>
          )}
          <div className="workspace-actions">
            {activeId && (
              <>
                <a className="workspace-button hf-action-accent" href={`#cinema/${activeId}`}>Shots · Cinema</a>
                <a className="workspace-button" href={`#imago/${activeId}`}>Stills · Imago</a>
                <a className="workspace-button" href={`#projetos/${activeId}`}>Estrutura</a>
                <a className="workspace-button" href={`#biblioteca/${activeId}`}>Biblioteca</a>
              </>
            )}
            <button
              type="button"
              className="workspace-button"
              aria-expanded={creating}
              onClick={() => setCreating((open) => !open)}
            >
              {creating ? 'Fechar' : 'Novo projeto Flow'}
            </button>
            {detail.data && (
              <ProjectStorageActions
                compact
                project={detail.data.project}
                onFinish={storageChanged}
                onRefresh={detail.reload}
              />
            )}
          </div>
        </div>
      </header>
      {notice && <p className="item-meta" role="status">{notice}</p>}

      <Feedback
        loading={projects.loading}
        error={projects.error}
        onRetry={projects.reload}
      />

      {(creating || (projects.data && items.length === 0 && !projectId)) && (
        <form className="workspace-panel workspace-form" onSubmit={(event) => void createProject(event)} aria-label="Criar projeto Flow">
          <h2>Criar projeto Flow</h2>
          <fieldset disabled={action.busy}>
            <ProjectFields />
            <button className="btn-primary" type="submit">{action.busy ? 'Criando…' : 'Criar projeto Flow'}</button>
          </fieldset>
          <Feedback error={action.error?.message} />
        </form>
      )}

      {activeId && (
        <>
          <Feedback loading={detail.loading} error={detail.error} onRetry={detail.reload} />
          {detail.data && (
            <>
              <TimelinePanel
                key={activeId}
                detail={detail.data}
                onChange={() => {
                  detail.reload()
                  onChange()
                }}
              />
              <CodexDrafts detail={detail.data} />
            </>
          )}
        </>
      )}
    </div>
  )
}
