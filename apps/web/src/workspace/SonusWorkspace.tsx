import { useState } from 'react'
import type { FormEvent } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import type { NarrationConsent } from './generation'
import { ProjectGenerations } from './GenerationJobs'
import { Feedback } from './Shared'
import type { Asset, Page, Project, ProjectCard, ProjectDetail } from './types'
import './sonus.css'

const MODES = [
  ['narration', 'Narração'], ['music', 'Música'], ['sfx', 'Efeitos sonoros'],
  ['clone', 'Clonar voz'], ['convert', 'Converter voz'], ['video_sound', 'Sonorizar vídeo'],
] as const

type Mode = typeof MODES[number][0]
type VoiceScope = Extract<Mode, 'clone' | 'convert'>

interface NarrationCapability {
  status: 'available' | 'unavailable'
  reason: string
  profile: { id: NarrationConsent['profileId']; maxTextCharacters: number; speakingRate: { min: number; max: number; default: number } }
  voices: { id: string; label: string; locale: string }[]
}

const MESSAGES: Record<string, string> = {
  SONUS_VOICE_UNAVAILABLE: 'A voz selecionada está indisponível no Windows.',
  SONUS_MEDIA_TOOLS_UNAVAILABLE: 'A Biblioteca precisa de FFmpeg e ffprobe para validar o áudio.',
  GENERATION_WORKER_UNAVAILABLE: 'O worker local de áudio está indisponível.',
  CODEX_USAGE_LIMIT: 'O Codex atingiu o limite de uso da conta.',
  CODEX_BUSY: 'Já existe um pedido em andamento na ponte do Codex.',
  CODEX_RATE_LIMIT: 'Aguarde um minuto para enviar outro pedido ao Codex.',
  GENERATION_NOT_QUEUED: 'O Codex encerrou sem registrar a geração. O texto foi preservado.',
}

function Narration({ project, capability }: { project?: Project; capability?: NarrationCapability }) {
  const [text, setText] = useState('')
  const [voice, setVoice] = useState('')
  const [rate, setRate] = useState(1)
  const bridge = useCapabilities()
  const chat = useCodexConversation(() => {}, bridge.markUnavailable)
  const latest = chat.turns.sonus.at(-1)
  const selected = voice ? capability?.voices.find(item => item.id === voice) : capability?.voices[0]
  const ready = !!project && !project.archivedAt && !!selected && capability?.status === 'available'
    && bridge.state.status === 'available' && !chat.active && latest?.status !== 'unconfirmed'
  const canSend = ready && !!text.trim() && Number.isFinite(rate)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSend || !project || !selected || !capability) return
    chat.send('sonus', 'Gere uma narração local com o texto e a voz confirmados no Sonus.', {}, {
      projectId: project.id, profileId: capability.profile.id, voiceId: selected.id,
      text: text.trim(), rate, userApproval: true,
    })
  }

  return <div className={project ? 'sonus-narration-grid' : undefined}>
    <form className="workspace-panel workspace-form sonus-form" aria-label="Narração" onSubmit={submit}>
      <h2>Narração</h2>
      <p className="item-meta">Vozes do Windows · Português do Brasil · WAV</p>
      {capability?.status === 'unavailable' && <Feedback error={MESSAGES[capability.reason] ?? 'Narração local indisponível.'} />}
      {capability?.status === 'available' && bridge.state.status !== 'available' && <Feedback
        loading={bridge.state.status === 'checking'}
        error={bridge.state.status === 'checking' ? undefined : 'A ponte do Codex está indisponível.'}
        onRetry={bridge.retry} />}
      <fieldset disabled={!project || !!project.archivedAt || !!chat.active}>
        <label className="field">Texto da narração<textarea value={text} onChange={event => setText(event.target.value)}
          maxLength={capability?.profile.maxTextCharacters ?? 600} rows={5} required /></label>
        <label className="field">Voz<select value={selected?.id ?? ''} onChange={event => setVoice(event.target.value)} disabled={!capability?.voices.length}>
          {!selected && <option value="">{capability?.voices.length ? 'Selecione uma voz' : 'Voz indisponível'}</option>}
          {capability?.voices.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select></label>
        <details className="sonus-advanced">
          <summary>Avançado</summary>
          <label className="field">Velocidade<input type="number" min={capability?.profile.speakingRate.min ?? 0.75}
            max={capability?.profile.speakingRate.max ?? 1.25} step={0.05} required value={Number.isFinite(rate) ? rate : ''}
            onChange={event => setRate(event.target.valueAsNumber)} /></label>
        </details>
        <button type="submit" className="btn-primary" disabled={!canSend}>Gerar narração</button>
      </fieldset>
      {ready && <p className="item-meta">O texto fica no computador. O envio do pedido ao Codex pode consumir cota da conta.</p>}
      {chat.active && <p className="item-meta" role="status">Enviando o pedido de narração ao Codex…</p>}
      {latest?.error && <Feedback error={MESSAGES[latest.error] ?? 'Não foi possível confirmar o pedido de narração.'} />}
      {latest?.status === 'unconfirmed' && <button type="button" className="text-button" disabled={!!chat.active}
        onClick={() => chat.recover(latest)}>Consultar pedido</button>}
      {chat.active && latest && latest.status !== 'unconfirmed' && <button type="button" className="text-button" disabled={chat.canceling}
        onClick={() => void chat.cancel(latest)}>Cancelar pedido</button>}
      {chat.cancelError && <Feedback error="O cancelamento do pedido não foi confirmado." />}
    </form>
    {project && <ProjectGenerations key={latest?.jobId ?? project.id} projectId={project.id} mediaType="audio" />}
  </div>
}

interface VoiceProfile {
  id: string
  sourceAssetId: string | null
  scope: VoiceScope
  consentStatus: 'ACTIVE' | 'REVOKED'
}

function VoiceReferences({ project, scope }: { project: Project; scope: VoiceScope }) {
  const [assetId, setAsset] = useState('')
  const [consent, setConsent] = useState(false)
  const url = `/v1/projects/${project.id}/sonus/voice-profiles`
  const profiles = useWorkspaceResource<{ items: VoiceProfile[] }>(url)
  const assets = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: project.id, kind: 'audio', limit: 100 }))
  const action = useWorkspaceAction()
  const active = profiles.data?.items.filter(item => item.scope === scope && item.consentStatus === 'ACTIVE') ?? []
  const revoked = profiles.data?.items.filter(item => item.scope === scope && item.consentStatus === 'REVOKED') ?? []
  const available = assets.data?.items.filter(asset => !active.some(item => item.sourceAssetId === asset.id)) ?? []
  const selected = available.some(item => item.id === assetId)
  const usage = scope === 'clone' ? 'clonagem' : 'conversão'

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || !consent || project.archivedAt) return
    const profile = await action.json<VoiceProfile>(url, 'POST', { sourceAssetId: assetId, ownerReference: 'self', scope, consent })
    if (profile) { setAsset(''); setConsent(false); profiles.reload() }
  }

  async function revoke(profile: VoiceProfile) {
    if (await action.run(`revoke ${profile.id}`, () => apiRequest(`${url}/${profile.id}/revoke`, { method: 'POST' }))) profiles.reload()
  }

  return <section className="workspace-panel workspace-form" aria-label="Consentimento de voz">
    <h2>Consentimento de voz</h2>
    <Feedback loading={profiles.loading || assets.loading} error={profiles.error ?? assets.error} onRetry={() => { profiles.reload(); assets.reload() }} />
    {!project.archivedAt && <form className="sonus-consent" onSubmit={event => void register(event)}>
      <fieldset disabled={action.busy || !profiles.data || !available.length}>
        <label className="field">Gravação da sua voz<select value={selected ? assetId : ''} required
          onChange={event => { setAsset(event.target.value); setConsent(false) }}>
          <option value="">Selecione um áudio da Biblioteca</option>
          {available.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
        </select></label>
        <label className="archive-filter"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} required />
          Confirmo que a gravação é da minha voz e autorizo seu uso para {usage} neste projeto.</label>
        <button type="submit" className="workspace-button" disabled={!selected || !consent}>Registrar consentimento</button>
      </fieldset>
    </form>}
    {active.length > 0 && <ul className="workspace-list">
      {active.map(item => <li key={item.id} className="workspace-actions">
        <span>{assets.data?.items.find(asset => asset.id === item.sourceAssetId)?.filename ?? 'Áudio da biblioteca'}</span>
        <button type="button" className="workspace-button" disabled={action.busy} onClick={() => void revoke(item)}>Revogar consentimento</button>
      </li>)}
    </ul>}
    {revoked.length > 0 && <p className="item-meta" role="status">Autorizações revogadas para {usage} · {revoked.length}</p>}
    {action.error && <Feedback error={action.error.message} />}
  </section>
}

export function SonusWorkspace({ projectId }: { projectId?: string }) {
  const [mode, setMode] = useState<Mode>('narration')
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?status=all&limit=100')
  const selected = useWorkspaceResource<ProjectDetail>(projectId ? `/v1/projects/${projectId}` : null)
  const capability = useWorkspaceResource<{ narration: NarrationCapability }>('/v1/sonus')
  const project = selected.data?.project
  const choiceMissing = project && !projects.data?.items.some(item => item.project.id === project.id)

  return <>
    <header className="workspace-header">
      <div>
        {projectId && <a className="workspace-back" href={`#projetos/${projectId}`}>Voltar ao projeto</a>}
        <h1>Sonus</h1>
      </div>
      {projectId && <a className="workspace-button" href={`#biblioteca/${projectId}/audio`}>Biblioteca de áudio</a>}
    </header>
    <div className="workspace-panel sonus-project">
      <label className="field">Projeto<select value={projectId ?? ''} onChange={event => {
        window.location.hash = event.target.value ? `#sonus/${event.target.value}` : '#sonus'
      }}>
        <option value="">Selecione um projeto</option>
        {choiceMissing && <option value={project.id}>{project.name}</option>}
        {projects.data?.items.map(({ project: item }) => <option key={item.id} value={item.id}>{item.name}{item.archivedAt ? ' · Arquivado' : ''}</option>)}
      </select></label>
      {projects.data?.items.length === 0 && <a className="workspace-back" href="#projetos">Criar projeto</a>}
    </div>
    <Feedback loading={projects.loading || selected.loading} error={selected.error ?? projects.error} onRetry={() => { selected.reload(); projects.reload() }} />
    <div className="workspace-tabs" role="group" aria-label="Modos do Sonus">
      {MODES.map(([id, label]) => <button key={id} type="button" className="workspace-tab" aria-pressed={mode === id} onClick={() => setMode(id)}>{label}</button>)}
    </div>
    {mode === 'narration' ? <>
      <Feedback loading={capability.loading} error={capability.error} onRetry={capability.reload} />
      <Narration key={projectId ?? 'empty'} project={project} capability={capability.data?.narration} />
    </> : <>
      <section className="workspace-panel">
        <h2>{MODES.find(([id]) => id === mode)?.[1]}</h2>
        {mode === 'video_sound' ? <>
          <p className="item-meta">Posicione voz, música e efeitos por quadro na montagem. A exportação mixa as trilhas com FFmpeg.</p>
          {project ? <div><a className="workspace-button" href={`#projetos/${project.id}/timeline`}>Abrir montagem e trilhas</a></div>
            : <p className="workspace-empty">Selecione o projeto do vídeo.</p>}
        </> : <p className="workspace-empty">Indisponível nesta fase. A operação exige um motor qualificado no ARTIFEX.</p>}
      </section>
      {project && (mode === 'clone' || mode === 'convert') && <VoiceReferences key={`${project.id}/${mode}`} project={project} scope={mode} />}
    </>}
  </>
}
