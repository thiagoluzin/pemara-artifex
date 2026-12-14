import { draftKey as scoped } from '../drafts'
import { useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useWorkspaceAction } from './api'
import { Feedback } from './Shared'
import type { Project, ProjectStorageOperation } from './types'

const WORKING = {
  archive: 'Copiando e conferindo os arquivos no G:…',
  restore: 'Restaurando os arquivos do projeto…',
  delete: 'Apagando os dados do projeto…',
}

export function ProjectStorageActions({ project, compact, disabled, onFinish, onRefresh }: {
  project: Project; compact?: boolean; disabled?: boolean
  onFinish: (operation: ProjectStorageOperation) => void; onRefresh: () => void
}) {
  const action = useWorkspaceAction()
  const dialog = useRef<HTMLDialogElement>(null)
  const dialogId = useId()
  const [confirmName, setConfirmName] = useState('')
  const [running, setRunning] = useState<ProjectStorageOperation>()
  const [finishedRevision, setFinishedRevision] = useState<number>()
  const pending = project.storageOperation
  const locked = disabled || action.busy || finishedRevision === project.revision

  async function execute(operation: ProjectStorageOperation) {
    setRunning(operation)
    const url = `/v1/projects/${project.id}`
    const expectedRevision = project.revision
    const result = operation === 'delete'
      ? await action.json<{ deleted: true }>(`${url}/delete`, 'POST', { expectedRevision, confirmName })
      : await action.json(url, 'PATCH', { expectedRevision, archived: operation === 'archive' })
    if (result) {
      setFinishedRevision(project.revision)
      if (operation === 'delete') {
        dialog.current?.close()
        try { localStorage.removeItem(scoped('voz:' + project.id)) } catch { /* Uma sessão sem armazenamento segue operável. */ }
      }
      onFinish(operation)
    } else {
      onRefresh()
    }
  }

  function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!locked && confirmName.trim() === project.name) void execute('delete')
  }

  const archiveLabel = pending === 'archive' ? 'Concluir arquivamento'
    : project.archivedAt ? 'Mover para o G:' : compact ? 'Arquivar no G:' : 'Arquivar projeto'

  if (project.archivedOnDisk === undefined) return null

  return <div className="project-storage-actions">
    <div className="workspace-actions">
      {!compact && !project.archivedAt && !pending && <a className="workspace-button"
        href={`/v1/projects/${project.id}/package`} download>Baixar ZIP do projeto</a>}
      {((!pending && !project.archivedOnDisk) || pending === 'archive') && <button type="button" className="workspace-button" disabled={locked}
        onClick={() => void execute('archive')}>{archiveLabel}</button>}
      {((!pending && project.archivedAt) || pending === 'restore') && <button type="button" className="workspace-button" disabled={locked}
        onClick={() => void execute('restore')}>{pending ? 'Concluir restauração' : compact ? 'Restaurar' : 'Restaurar projeto'}</button>}
      {(!pending || pending === 'delete') && <button type="button" className="workspace-button project-delete" disabled={locked}
        onClick={() => { setConfirmName(''); dialog.current?.showModal() }}>
        {pending ? 'Concluir exclusão' : compact ? 'Apagar' : 'Apagar projeto'}
      </button>}
    </div>
    {action.busy && running !== 'delete' && running && <p role="status" className="item-meta">{WORKING[running]}</p>}
    {running !== 'delete' && <Feedback error={action.error?.message} />}
    <dialog ref={dialog} className="workspace-panel project-storage-dialog" aria-labelledby={dialogId} onCancel={event => {
      if (action.busy) event.preventDefault()
    }}>
      <form className="workspace-form" onSubmit={event => confirm(event)}>
        <fieldset disabled={action.busy}>
          <h2 id={dialogId}>Apagar projeto definitivamente</h2>
          <p>Todos os arquivos, gerações, backups e o histórico de <strong>{project.name}</strong> serão apagados, inclusive o pacote do G: se estiver arquivado. Esta ação é permanente.</p>
          <label className="field">Digite o nome do projeto<input value={confirmName} maxLength={160}
            onChange={event => setConfirmName(event.target.value)} autoComplete="off" autoFocus /></label>
          <div className="workspace-actions">
            <button type="button" className="workspace-button" onClick={() => dialog.current?.close()}>Cancelar</button>
            <button type="submit" className="workspace-button project-delete" disabled={locked || confirmName.trim() !== project.name}>Apagar definitivamente</button>
          </div>
        </fieldset>
        {action.busy && running === 'delete' && <p role="status" className="item-meta">{WORKING.delete}</p>}
        {running === 'delete' && <Feedback error={action.error?.message} />}
      </form>
    </dialog>
  </div>
}
