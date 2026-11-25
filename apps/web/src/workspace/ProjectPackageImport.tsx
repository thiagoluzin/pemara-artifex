import { useEffect, useRef, useState } from 'react'
import { Feedback } from './Shared'
import { apiRequest, WorkspaceApiError } from './api'

export function ProjectPackageImport({ onRestored }: { onRestored: (id: string) => void }) {
  const [file, setFile] = useState<File>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const request = useRef<AbortController | null>(null)

  useEffect(() => () => request.current?.abort(), [])

  async function restore() {
    if (!file || request.current) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setError('')
    try {
      const result = await apiRequest<{ projectId: string }>('/v1/projects/package/restore', {
        method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file, signal: controller.signal,
      })
      if (typeof result.projectId !== 'string') {
        setError('O ARTIFEX não conseguiu confirmar a restauração. Confira a lista de projetos.')
        return
      }
      onRestored(result.projectId)
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof WorkspaceApiError ? failure.message
        : 'A transferência foi interrompida. Confira a lista de projetos.')
    } finally {
      request.current = null
      setBusy(false)
    }
  }

  return <details className="workspace-panel">
    <summary>Restaurar projeto de um ZIP</summary>
    <form className="workspace-form" onSubmit={(event) => { event.preventDefault(); void restore() }}>
      <label className="field">ZIP do projeto
        <input type="file" accept=".zip,application/zip" required disabled={busy} onChange={(event) => {
          setFile(event.target.files?.[0])
          setError('')
        }} />
      </label>
      <div className="workspace-actions">
        <button type="submit" className="workspace-button" disabled={busy || !file}>Restaurar projeto</button>
        {busy && <button type="button" className="workspace-button" onClick={() => request.current?.abort()}>Parar espera</button>}
      </div>
      {busy && <p role="status" className="item-meta">Copiando e conferindo o ZIP…</p>}
      <Feedback error={error} />
    </form>
  </details>
}
