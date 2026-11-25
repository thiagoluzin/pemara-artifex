import { useEffect, useRef, useState } from 'react'
import { Feedback } from './Shared'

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
      const response = await fetch('/v1/projects/package/restore', {
        method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file, signal: controller.signal,
      })
      const result = await response.json()
      if (!response.ok || typeof result.projectId !== 'string') {
        setError(result.error?.message ?? 'O ARTIFEX não conseguiu restaurar o projeto.')
        return
      }
      onRestored(result.projectId)
    } catch {
      if (!controller.signal.aborted) setError('A transferência foi interrompida. Confira a lista de projetos.')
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
