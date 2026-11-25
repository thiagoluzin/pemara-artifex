import { useState } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource, WorkspaceApiError } from '../workspace/api'
import type { Asset, Page } from '../workspace/types'
import { Feedback } from '../workspace/Shared'

export function ReferencePicker({ projectId, label, value, onChange, exclude = [] }: {
  projectId: string; label: string; value: string; onChange: (id: string) => void; exclude?: string[]
}) {
  const images = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId, kind: 'image', limit: 100 }))
  const [imported, setImported] = useState<Asset>()
  const action = useWorkspaceAction()
  const rows = [...(images.data?.items ?? [])]
  if (imported?.projectId === projectId && !rows.some(a => a.id === imported.id)) rows.unshift(imported)
  const missing = value && !rows.some(asset => asset.id === value)
  const linked = useWorkspaceResource<Asset>(missing ? '/v1/assets/' + encodeURIComponent(value) : null)
  if (missing && linked.data?.id === value && linked.data.kind === 'image' && linked.data.projectId === projectId) rows.unshift(linked.data)
  const selected = rows.find(a => a.id === value)
  async function upload(file?: File) {
    if (!file) return
    const asset = await action.run<Asset>([projectId, file.name, file.size, file.lastModified].join('/'), async requestId => {
      try {
        return await apiRequest(apiUrl('/v1/assets', { projectId, requestId, filename: file.name }), {
          method: 'POST', body: file, headers: { 'Content-Type': file.type || 'application/octet-stream' },
        })
      } catch (err) {
        if (err instanceof WorkspaceApiError && err.code === 'ASSET_DUPLICATE' && err.details?.assetId) {
          const existing = await apiRequest<Asset>('/v1/assets/' + err.details.assetId)
          if (existing.projectId === projectId && existing.kind === 'image') return existing
        }
        throw err
      }
    })
    if (asset) {
      setImported(asset)
      if (!exclude.includes(asset.id)) onChange(asset.id)
      images.reload()
    }
  }
  return <div className="reference-picker">
    <label className="field">{label}<select aria-label={label} value={value} disabled={action.busy} onChange={e => onChange(e.target.value)}>
      <option value="">Escolher da biblioteca</option>
      {rows.map(a => <option key={a.id} value={a.id} disabled={exclude.includes(a.id)}>{a.filename}</option>)}
    </select></label>
    <label className="field">Importar {label.toLocaleLowerCase('pt-BR')}
      <input type="file" accept="image/png,image/jpeg,image/webp" disabled={action.busy} onChange={e => {
        const file = e.target.files?.[0]; e.target.value = ''; void upload(file)
      }} /></label>
    {selected?.thumbnailUrl && <img src={selected.thumbnailUrl} width="144" alt={label + ' selecionada'} />}
    <Feedback loading={action.busy} error={action.error?.message ?? images.error} onRetry={images.reload} />
  </div>
}
