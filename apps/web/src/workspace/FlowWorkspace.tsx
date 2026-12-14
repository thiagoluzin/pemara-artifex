import { useState } from 'react'
import type { FormEvent } from 'react'
import { useWorkspaceAction, useWorkspaceResource } from './api'
import { CodexDrafts } from './CodexDrafts'
import { Feedback } from './Shared'
import { StartWithFiles } from './StartWithFiles'
import { TimelinePanel } from './TimelinePanel'
import { ProjectFields } from './ProjectsView'
import { ProjectStorageActions } from './ProjectStorageActions'
import { PROJECT_STORAGE_RESULT } from './types'
import type { Page, Project, ProjectCard, ProjectDetail, ProjectStorageOperation } from './types'

export function FlowWorkspace({ projectId, onChange, sourceId }: { sourceId?: string; projectId?: string; onChange: () => void }) {
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?limit=100')
  const action = useWorkspaceAction()
  const [creating, setCreating] = useState(false)
  const [notice, setNotice] = useState('')
  const items = projects.data?.items ?? []
  const quick = useWorkspaceResource<{collectionId: string}>(sourceId ? '/v1/quick' : null)
  const source = useWorkspaceResource<import('./types').Asset>(sourceId ? '/v1/assets/' + sourceId : null)
  const fromGallery = !!sourceId && projectId === quick.data?.collectionId
  const activeId = sourceId && (!quick.data || fromGallery) ? undefined : projectId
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

  if (sourceId && (!source.data || !quick.data)) return <Feedback loading={source.loading || quick.loading}
    error={source.error ?? quick.error} onRetry={() => { source.reload(); quick.reload() }} />
  if (sourceId && (source.data?.projectId !== projectId || source.data?.archivedAt)) return <p role="alert">Arquivo indisponível neste projeto.</p>
  if (fromGallery) return <StartWithFiles key={sourceId} task="movie" source={source.data} onChange={onChange} />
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
            {<button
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
      {!activeId && !creating && <StartWithFiles task="movie" onChange={onChange} />}
      {!activeId && !creating && items.length > 0 && <p className="workspace-empty">
        Escolha o projeto que deseja editar ou crie um para reunir seus clipes.
      </p>}

      <Feedback
        loading={projects.loading}
        error={projects.error}
        onRetry={projects.reload}
      />

      {creating && (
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
                detail={detail.data} initialFile={source.data}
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
