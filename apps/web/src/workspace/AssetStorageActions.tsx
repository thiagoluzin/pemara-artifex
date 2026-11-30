import { useId, useRef, useState } from 'react'
import { useWorkspaceAction } from './api'
import { Feedback } from './Shared'
import type { Asset } from './types'

export type AssetStorageOperation = 'archive' | 'restore' | 'delete'

const WORKING: Record<AssetStorageOperation, string> = {
  archive: 'Arquivando mídia na biblioteca…',
  restore: 'Restaurando mídia…',
  delete: 'Apagando mídia definitivamente…',
}

export function AssetStorageActions({ asset, compact, disabled, onFinish, onRefresh }: {
  asset: Asset; compact?: boolean; disabled?: boolean
  onFinish: (operation: AssetStorageOperation, assetId: string) => void; onRefresh: () => void
}) {
  const action = useWorkspaceAction()
  const dialog = useRef<HTMLDialogElement>(null)
  const dialogId = useId()
  const [running, setRunning] = useState<AssetStorageOperation>()
  const archived = !!asset.archivedAt
  const locked = disabled || action.busy

  async function execute(operation: AssetStorageOperation) {
    setRunning(operation)
    const url = `/v1/assets/${asset.id}`
    const result = operation === 'delete'
      ? await action.json<{ assetId: string; deleted: true }>(`${url}/delete`, 'POST', {})
      : await action.json<Asset>(url, 'PATCH', { archived: operation === 'archive' })
    if (result) {
      if (operation === 'delete') dialog.current?.close()
      onFinish(operation, asset.id)
    } else {
      onRefresh()
    }
  }

  return (
    <div className="project-storage-actions asset-storage-actions">
      <div className="workspace-actions">
        <button
          type="button"
          className="workspace-button"
          disabled={locked}
          onClick={() => void execute(archived ? 'restore' : 'archive')}
        >
          {archived ? (compact ? 'Restaurar' : 'Restaurar mídia') : (compact ? 'Arquivar' : 'Arquivar mídia')}
        </button>
        <button
          type="button"
          className="workspace-button project-delete"
          disabled={locked}
          onClick={() => dialog.current?.showModal()}
        >
          {compact ? 'Apagar' : 'Apagar mídia'}
        </button>
      </div>
      {action.busy && running !== 'delete' && running && <p role="status" className="item-meta">{WORKING[running]}</p>}
      {running !== 'delete' && <Feedback error={action.error?.message} />}
      <dialog
        ref={dialog}
        className="workspace-panel project-storage-dialog"
        aria-labelledby={dialogId}
        onCancel={(event) => {
          if (action.busy) event.preventDefault()
        }}
      >
        <form
          className="workspace-form"
          onSubmit={(event) => {
            event.preventDefault()
            if (!locked) void execute('delete')
          }}
        >
          <fieldset disabled={action.busy}>
            <h2 id={dialogId}>Apagar mídia definitivamente</h2>
            <p>
              O arquivo <strong>{asset.filename}</strong> e sua miniatura serão apagados permanentemente da biblioteca e do armazenamento local. Esta ação não pode ser desfeita.
            </p>
            <div className="workspace-actions">
              <button type="button" className="workspace-button" onClick={() => dialog.current?.close()}>Cancelar</button>
              <button type="submit" className="workspace-button project-delete" disabled={locked}>Apagar definitivamente</button>
            </div>
          </fieldset>
          {action.busy && running === 'delete' && <p role="status" className="item-meta">{WORKING.delete}</p>}
          {running === 'delete' && <Feedback error={action.error?.message} />}
        </form>
      </dialog>
    </div>
  )
}
