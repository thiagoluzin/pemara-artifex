import { useEffect, useState } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import type { GenerationJob, ImageProfile } from './generation'
import { STAGE_MESSAGES, STATUS_MESSAGES, TERMINAL_JOBS } from './generation'
import { Feedback } from './Shared'

export function GenerationJobCard({ job }: { job: GenerationJob }) {
  const action = useWorkspaceAction()
  const [changed, setChanged] = useState<GenerationJob>()
  const current = changed && TERMINAL_JOBS.has(changed.status) && !TERMINAL_JOBS.has(job.status) ? changed : job
  const thumbnail = current.receipt
  const canCancel = !TERMINAL_JOBS.has(current.status) && current.status !== 'VERIFYING' && !current.cancellationRequested && !changed?.cancellationRequested

  async function cancel() {
    const receipt = await action.run(`cancel ${job.jobId}`, () => apiRequest<GenerationJob>(`/v1/generations/${job.jobId}/cancel`, { method: 'POST' }))
    if (receipt) setChanged(receipt)
  }

  return (
    <article className="generation-job" aria-label="Geração H3 Image">
      <p className="panel-note" role="status" aria-label="Estado da geração">{STATUS_MESSAGES[current.status] ?? current.status}</p>
      {current.stage && STAGE_MESSAGES[current.stage] && <p className="panel-note">{STAGE_MESSAGES[current.stage]}</p>}
      {current.error && <p className="panel-note">{current.error.message}</p>}
      {canCancel && <button type="button" className="text-button" disabled={action.busy} onClick={() => void cancel()}>Cancelar geração</button>}
      {action.error && <Feedback error={action.error.message} />}
      {thumbnail && <>
        <a href={`#biblioteca/${current.projectId}`} className="generation-preview" aria-label="Abrir imagem na biblioteca">
          <img src={thumbnail.thumbnailUrl} alt="Prévia da imagem gerada pelo H3" width="384" height="216" />
        </a>
        <details className="generation-receipt">
          <summary>Recibo de geração</summary>
          <dl className="asset-metadata">
            <dt>Imagem nativa</dt><dd>{thumbnail.width} × {thumbnail.height}</dd>
            <dt>Seed</dt><dd>{thumbnail.seed}</dd>
            <dt>ComfyUI</dt><dd>{thumbnail.engineVersion}</dd>
            <dt>SHA-256</dt><dd><code>{thumbnail.sha256}</code></dd>
            <dt>Workflow</dt><dd><code>{thumbnail.workflowHash}</code></dd>
          </dl>
        </details>
      </>}
    </article>
  )
}

export function ActiveGeneration({ jobId }: { jobId: string }) {
  const url = `/v1/generations/${jobId}`
  const { data, error, loading, reload } = useWorkspaceResource<GenerationJob>(url)
  useEffect(() => {
    if (!data || error || TERMINAL_JOBS.has(data.status)) return
    const timer = window.setTimeout(reload, 1250)
    return () => window.clearTimeout(timer)
  }, [data, error, reload])
  return data ? <GenerationJobCard job={data} /> : <Feedback loading={loading} error={error} onRetry={reload} />
}

export function ProjectGenerations({ projectId }: { projectId: string }) {
  const { data, error, loading, reload } = useWorkspaceResource<{ items: GenerationJob[] }>(apiUrl('/v1/generations', { projectId }))
  useEffect(() => {
    if (!data?.items.some(({ status }) => !TERMINAL_JOBS.has(status))) return
    const timer = window.setTimeout(reload, 1500)
    return () => window.clearTimeout(timer)
  }, [data, reload])
  return <section className="workspace-panel" aria-label="Gerações do projeto">
    <Feedback loading={loading} error={error} onRetry={reload} />
    {data && (data.items.length ? data.items.map((job) => <GenerationJobCard key={job.jobId} job={job} />)
      : <p className="workspace-empty">Nenhuma geração neste projeto. Autorize uma imagem em Imago para começar.</p>)}
  </section>
}

interface Engine {
  id: string
  displayName: string
  status: string
  reasons: string[]
  capabilities: { nativeResolutions: { width: number; height: number }[]; supportsLora: boolean }
}

interface Lora {
  id: string
  filename: string
  baseFamily: string | null
  compatibility: 'unknown' | 'unsupported_profile' | 'incompatible'
}

const ENGINE_STATES: Record<string, string> = {
  available: 'Disponível', missing_model: 'Pesos ausentes', missing_nodes: 'Nós ausentes',
  incompatible_runtime: 'Runtime incompatível', disabled: 'Desativado', unknown: 'Indisponível',
}

const LORA_STATES = {
  unknown: 'Compatibilidade sem confirmação', unsupported_profile: 'Perfil sem suporte a LoRA', incompatible: 'Família ou revisão incompatível',
}

export function ModelsView() {
  const engines = useWorkspaceResource<{ items: Engine[] }>('/v1/engines')
  const profiles = useWorkspaceResource<{ items: ImageProfile[] }>('/v1/profiles')
  const [showLoras, setShowLoras] = useState(false)
  const loras = useWorkspaceResource<{ items: Lora[] }>(showLoras ? '/v1/loras' : null)
  return <>
    <header className="workspace-header"><h1>Modelos</h1><button type="button" className="workspace-button" onClick={engines.reload}>Verificar disponibilidade</button></header>
    <Feedback loading={engines.loading} error={engines.error} onRetry={engines.reload} />
    {engines.data?.items.map((engine) => <section className="workspace-panel" key={engine.id}>
      <h2>{engine.displayName}</h2>
      <p className="item-meta">{ENGINE_STATES[engine.status] ?? engine.status}</p>
      <p className="item-meta">Texto em imagem · {engine.capabilities.nativeResolutions.map(({ width, height }) => `${width} × ${height}`).join(', ')} nativo</p>
      {profiles.data?.items.filter((profile) => profile.engineId === engine.id).map((profile) => <p key={profile.id} className="item-meta">Perfil {profile.name}</p>)}
      {engine.reasons.length > 0 && <p className="item-meta">{engine.reasons.join(' · ')}</p>}
    </section>)}
    <details className="workspace-panel" onToggle={(event) => setShowLoras(event.currentTarget.open)}>
      <summary>LoRAs locais</summary>
      <Feedback loading={loras.loading} error={loras.error} onRetry={loras.reload} />
      {loras.data?.items.length === 0 && <p className="workspace-empty">Nenhuma LoRA no catálogo dedicado.</p>}
      {loras.data?.items.map((lora) => <p className="item-meta" key={lora.filename}>{lora.filename} · {LORA_STATES[lora.compatibility]}</p>)}
    </details>
  </>
}
