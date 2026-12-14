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
  const activeId = projectId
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
          {activeId && <a className="workspace-back" href={`#projetos/${activeId}`}>Voltar ao projeto</a>}
          <h1>Montagem do projeto</h1>
        </div>

        <div className="flow-workspace-controls">
          {items.length > 0 && (
            <label className="field hf-compact-field">Projeto
              <select
                aria-label="Projeto"
                value={activeId ?? ''}
                onChange={(event) => {
                  const next = event.target.value
                  window.location.hash = next ? `#flow/${next}` : '#flow'
                }}
              >
                <option value="">Selecione um projeto</option>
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
              <details className="studio-disclosure"><summary>Ferramentas do projeto</summary>
                <div className="workspace-actions"><a className="workspace-button" href={`#cinema/${activeId}`}>Criar vídeo</a>
                <a className="workspace-button" href={`#imago/${activeId}`}>Criar imagem</a>
                <a className="workspace-button" href={`#projetos/${activeId}/estrutura`}>Estrutura</a>
                <a className="workspace-button" href={`#biblioteca/${activeId}`}>Biblioteca</a>
                </div>
                {detail.data && (
                  <ProjectStorageActions
                    compact
                    project={detail.data.project}
                    onFinish={storageChanged}
                    onRefresh={detail.reload}
                  />
                )}
              </details>
            )}
            {(items.length > 0 || activeId) && <button
              type="button"
              className="workspace-button"
              aria-expanded={creating}
              onClick={() => setCreating((open) => !open)}
            >
              {creating ? 'Fechar' : 'Novo projeto'}
            </button>}

          </div>
        </div>
      </header>
      {notice && <p className="item-meta" role="status">{notice}</p>}
      {!activeId && !creating && items.length > 0 && <p className="workspace-empty">
        Escolha o projeto que deseja editar ou crie um para reunir seus clipes.
      </p>}

      <Feedback
        loading={projects.loading}
        error={projects.error}
        onRetry={projects.reload}
      />

      {(creating || (projects.data && items.length === 0 && !projectId)) && (
        <form className="workspace-panel workspace-form" onSubmit={(event) => void createProject(event)} aria-label="Criar projeto para montagem">
          <h2>Criar projeto para montagem</h2>
          <fieldset disabled={action.busy}>
            <ProjectFields />
            <button className="btn-primary" type="submit">{action.busy ? 'Criando…' : 'Criar projeto'}</button>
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
