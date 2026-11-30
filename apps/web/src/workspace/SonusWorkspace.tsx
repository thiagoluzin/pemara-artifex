import { useRef, useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import { useWorkspaceResource } from './api'
import type { ConversionConsent, FoleyConsent, NarrationConsent, SonusPreset } from './generation'
import { ActiveGeneration, ProjectGenerations } from './GenerationJobs'
import { Feedback } from './Shared'
import { ConversionForm, FoleyForm, VoiceLibrary } from './SonusMedia'
import type { ConversionCapability, FoleyCapability, VoiceProfile } from './SonusMedia'
import type { Page, Project, ProjectCard, ProjectDetail } from './types'
import './sonus.css'

const MODES = [
  ['narration', 'Texto para voz'], ['convert', 'Trocar voz de vídeo'],
  ['library', 'Minhas vozes'], ['history', 'Histórico'], ['video_sound', 'Sonorizar vídeo'],
] as const
const CUES = [['Sussurro', '[whispering]'], ['Alegria', '[happy]'], ['Tristeza', '[sad]'], ['Riso', '[laughs]']] as const

type Mode = typeof MODES[number][0]

interface NarrationCapability {
  status: 'available' | 'unavailable'
  reason: string
  profile: { id: NarrationConsent['profileId']; maxTextCharacters: number }
  presets: { id: SonusPreset; label: string; description: string }[]
}

interface SonusCapabilities { narration: NarrationCapability; convert: ConversionCapability; sfx?: FoleyCapability }
interface ScriptDraft { title: string; text: string; preset: SonusPreset }

const EMPTY_DRAFT: ScriptDraft = { title: 'Nova narração', text: '', preset: 'narrador' }
const MESSAGES: Record<string, string> = {
  SONUS_RUNTIME_NOT_CONFIGURED: 'Configure o runtime local do Drama 3 para gerar.',
  SONUS_RUNTIME_MISSING: 'O ARTIFEX não encontrou os arquivos do Drama 3.',
  SONUS_TOOLS_UNAVAILABLE: 'As ferramentas locais de GPU ou áudio estão indisponíveis.',
  GENERATION_WORKER_UNAVAILABLE: 'O worker local de áudio está indisponível.',
  CODEX_USAGE_LIMIT: 'O Codex atingiu o limite de uso da conta.',
  CODEX_BUSY: 'Já existe um pedido em andamento na ponte do Codex.',
  CODEX_RATE_LIMIT: 'Aguarde um minuto para enviar outro pedido ao Codex.',
  VOICE_CONSENT_REQUIRED: 'Escolha uma referência com autorização ativa para esta operação.',
  GENERATION_NOT_QUEUED: 'O Codex encerrou sem registrar a geração. O roteiro foi preservado.',
  SEEDVC_SEPARATOR_UNAVAILABLE: 'O separador local de voz e fundo está indisponível.',
  VOICE_TRACK_INVALID: 'Escolha uma faixa de áudio presente na mídia.',
}

function loadDraft(key: string): ScriptDraft {
  try {
    const stored = JSON.parse(localStorage.getItem(key) ?? 'null')
    if (stored && typeof stored.title === 'string' && typeof stored.text === 'string'
        && ['narrador', 'locutor', 'grave', 'entusiasmado'].includes(stored.preset)) return stored
  } catch { /* A navegação continua mesmo sem armazenamento de rascunho. */ }
  return EMPTY_DRAFT
}

function ScriptForm({ project, capability, profiles, voice, selectVoice, addVoice, submit, ready }: {
  project: Project; capability?: NarrationCapability; profiles: VoiceProfile[]; voice: string
  selectVoice: (id: string) => void; addVoice: () => void; submit: (value: NarrationConsent) => void; ready: boolean
}) {
  const draftKey = 'artifex-sonus-roteiro:' + project.id
  const [draft, setDraft] = useState(() => loadDraft(draftKey))
  const script = useRef<HTMLTextAreaElement>(null)
  const voices = profiles.filter(item => item.readyForClone)
  const selected = voices.find(item => item.id === voice)
  const preset = capability?.presets?.find(item => item.id === draft.preset)
  const limit = capability?.profile.maxTextCharacters ?? 600
  const canSubmit = ready && capability?.status === 'available' && !!draft.title.trim()
    && !!draft.text.trim() && draft.text.length <= limit && !!preset && (!voice || !!selected)

  function update(changes: Partial<ScriptDraft>) {
    const next = { ...draft, ...changes }
    setDraft(next)
    try { localStorage.setItem(draftKey, JSON.stringify(next)) } catch { /* O campo continua editável. */ }
  }

  function cue(mark: string) {
    const element = script.current
    if (!element) return
    const first = element.selectionStart
    const newText = draft.text.slice(0, first) + mark + ' ' + draft.text.slice(first)
    if (newText.length > limit) return
    update({ text: newText })
    window.requestAnimationFrame(() => {
      element.focus()
      element.setSelectionRange(first + mark.length + 1, first + mark.length + 1)
    })
  }

  return <form className="sonus-editor-grid" aria-label="Texto para voz" onSubmit={event => {
    event.preventDefault()
    if (canSubmit) submit({
      projectId: project.id, profileId: 'sonus_drama3_ptbr_v1', presetId: draft.preset,
      voiceProfileId: selected?.id, title: draft.title.trim(), text: draft.text.trim(), userApproval: true,
    })
  }}>
    <section className="workspace-panel sonus-script">
      <h2>Seu roteiro</h2>
      <label className="field">Nome da narração<input value={draft.title} maxLength={120} required onChange={event => update({ title: event.target.value })} /></label>
      <label className="field">Texto da narração<textarea ref={script} rows={10} value={draft.text} maxLength={limit} required
        onChange={event => update({ text: event.target.value })} placeholder="Digite ou cole a fala que o Drama 3 deve interpretar." /></label>
      <div className="workspace-header"><span className="item-meta">{draft.text.length} / {limit} caracteres</span><span className="item-meta">Rascunho neste navegador</span></div>
      <div className="workspace-actions" aria-label="Marcações de interpretação">
        {CUES.map(([label, mark]) => <button key={label} type="button" className="workspace-button" onClick={() => cue(mark)}>{label}</button>)}
      </div>
      <div className="workspace-actions">
        <button type="button" className="workspace-button" onClick={() => update(EMPTY_DRAFT)}>Novo roteiro</button>
        <button type="submit" className="btn-primary" disabled={!canSubmit}>Gerar narração</button>
      </div>
    </section>
    <aside className="workspace-panel sonus-settings" aria-label="Voz e interpretação">
      <h2>Voz e interpretação</h2>
      <label className="field">Voz<select value={voice} onChange={event => selectVoice(event.target.value)}>
        <option value="">Voz livre do modelo</option>
        {voice && !selected && <option value={voice} disabled>Referência indisponível</option>}
        {voices.map(item => <option key={item.id} value={item.id}>{item.label ?? 'Voz autorizada'}</option>)}
      </select></label>
      {selected?.sourceAssetId && <audio controls preload="none" className="sonus-player" aria-label="Ouvir referência selecionada"
        src={'/v1/assets/' + selected.sourceAssetId + '/preview'} />}
      <div><button type="button" className="workspace-button" onClick={addVoice}>Abrir minhas vozes</button></div>
      <label className="field">Perfil de interpretação<select value={draft.preset} onChange={event => update({ preset: event.target.value as SonusPreset })}>
        {capability?.presets?.map(item => <option value={item.id} key={item.id}>{item.label}</option>)}
      </select></label>
      {preset && <p className="item-meta">{preset.description}</p>}
      <div className="sonus-engine"><strong>Drama 3 local</strong><span>Português do Brasil · WAV</span></div>
      {capability?.status === 'unavailable' && <Feedback error={MESSAGES[capability.reason] ?? 'Drama 3 indisponível nesta sessão.'} />}
    </aside>
  </form>
}

function SonusProject({ project, capability }: { project: Project; capability?: SonusCapabilities }) {
  const [mode, setMode] = useState<Mode>('narration')
  const [voice, setVoice] = useState('')
  const bridge = useCapabilities()
  const chat = useCodexConversation(() => {}, bridge.markUnavailable, `sonus-${project.id}`)
  const latest = chat.turns.sonus.at(-1)
  const profiles = useWorkspaceResource<{ items: VoiceProfile[] }>('/v1/projects/' + project.id + '/sonus/voice-profiles')
  const voices = profiles.data?.items ?? []
  const ready = !project.archivedAt && bridge.state.status === 'available' && !chat.active && latest?.status !== 'unconfirmed'

  function submit(value: NarrationConsent | ConversionConsent | FoleyConsent) {
    const prompt = 'audioTrack' in value
      ? 'Troque a voz da gravação confirmada no Sonus e preserve o tempo da fala.'
      : 'durationSeconds' in value
        ? (value.sourceAssetId ? 'Gere o áudio Foley sincronizado ao vídeo confirmado no Sonus.' : 'Gere o efeito sonoro SFX confirmado no Sonus.')
        : 'Gere a narração local com o texto e a interpretação confirmados no Sonus.'
    chat.send('sonus', prompt, {}, value)
  }

  return <>
    <div className="workspace-tabs" role="group" aria-label="Modos do Sonus">
      {MODES.map(([id, label]) => <button key={id} type="button" className="workspace-tab" aria-pressed={mode === id} onClick={() => setMode(id)}>{label}</button>)}
    </div>
    <Feedback error={profiles.error} onRetry={profiles.reload} />
    {mode === 'narration' && <ScriptForm project={project} capability={capability?.narration}
      profiles={voices} voice={voice} selectVoice={setVoice} addVoice={() => setMode('library')} submit={submit} ready={ready} />}
    {mode === 'convert' && <ConversionForm project={project} capability={capability?.convert} profiles={voices} ready={ready} submit={submit} />}
    {mode === 'library' && <VoiceLibrary project={project} profiles={voices} reload={profiles.reload} onUseVoice={id => {
      setVoice(id); setMode('narration')
    }} />}
    {mode === 'history' && <ProjectGenerations key={latest?.jobId ?? project.id} projectId={project.id} mediaType="audio" />}
    {mode === 'video_sound' && <>
      <FoleyForm project={project} capability={capability?.sfx} ready={ready} submit={submit} />
      <section className="workspace-panel">
        <h2>Montagem e trilhas</h2><p className="item-meta">Posicione voz, música e efeitos gerados por quadro. A exportação mixa as trilhas.</p>
        <div><a className="workspace-button" href={'#projetos/' + project.id + '/timeline'}>Abrir montagem e trilhas</a></div>
      </section>
    </>}
    {(mode === 'narration' || mode === 'convert' || mode === 'video_sound') && <>
      <Feedback loading={bridge.state.status === 'checking'} error={['unavailable', 'error'].includes(bridge.state.status) ? 'A ponte do Codex está indisponível.' : undefined} onRetry={bridge.retry} />
      {bridge.state.status === 'available' && <p className="item-meta">Texto e mídia ficam no computador. A autorização enviada ao Codex pode consumir cota da conta.</p>}
      {chat.active && <p className="item-meta" role="status">Registrando o pedido no Codex…</p>}
      {latest?.error && <Feedback error={MESSAGES[latest.error] ?? 'Não foi possível confirmar o pedido.'} />}
      {latest?.status === 'unconfirmed' && <button type="button" className="text-button" disabled={!!chat.active}
        onClick={() => chat.recover(latest)}>Consultar pedido</button>}
      {chat.active && latest && latest.status !== 'unconfirmed' && <button type="button" className="text-button" disabled={chat.canceling}
        onClick={() => void chat.cancel(latest)}>Cancelar pedido</button>}
      {chat.cancelError && <Feedback error="O cancelamento do pedido não foi confirmado." />}
      {latest?.jobId && <section className="workspace-panel" aria-label="Resultado de áudio"><h2>Resultado</h2><ActiveGeneration jobId={latest.jobId} /></section>}
    </>}
  </>
}

export function SonusWorkspace({ projectId }: { projectId?: string }) {
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?status=all&limit=100')
  const selected = useWorkspaceResource<ProjectDetail>(projectId ? '/v1/projects/' + projectId : null)
  const capability = useWorkspaceResource<SonusCapabilities>('/v1/sonus')
  const project = selected.data?.project
  const choiceMissing = project && !projects.data?.items.some(item => item.project.id === project.id)

  return <>
    <header className="workspace-header">
      <div>{projectId && <a className="workspace-back" href={'#projetos/' + projectId}>Voltar ao projeto</a>}<h1>Sonus</h1></div>
      {projectId && <a className="workspace-button" href={'#biblioteca/' + projectId + '/audio'}>Biblioteca de áudio</a>}
    </header>
    <div className="workspace-panel sonus-project">
      <label className="field">Projeto<select value={projectId ?? ''} onChange={event => {
        window.location.hash = event.target.value ? '#sonus/' + event.target.value : '#sonus'
      }}>
        <option value="">Selecione um projeto</option>
        {choiceMissing && <option value={project.id}>{project.name}</option>}
        {projects.data?.items.map(({ project: item }) => <option key={item.id} value={item.id}>{item.name}{item.archivedAt ? ' · Arquivado' : ''}</option>)}
      </select></label>
      {projects.data?.items.length === 0 && <a className="workspace-back" href="#projetos">Criar projeto</a>}
    </div>
    <Feedback loading={projects.loading || selected.loading || capability.loading} error={selected.error ?? projects.error ?? capability.error}
      onRetry={() => { selected.reload(); projects.reload(); capability.reload() }} />
    {project ? <SonusProject key={project.id} project={project} capability={capability.data} /> : (
      <>
        <p className="workspace-empty">Escolha o projeto onde deseja salvar vozes, narrações e conversões.</p>
        <section className="flow-sonus-overview" aria-label="Recursos do estúdio Sonus">
          <div className="flow-bento-grid">
            <article className="workspace-panel flow-engine-card">
              <div className="flow-engine-head"><h2>Texto para voz · Drama 3</h2><span className="flow-engine-tag">Narração</span></div>
              <p className="item-meta">Interpretação em português do Brasil com marcações de sussurro, alegria, tristeza e riso.</p>
            </article>
            <article className="workspace-panel flow-engine-card">
              <div className="flow-engine-head"><h2>Trocar voz de vídeo · Seed-VC</h2><span className="flow-engine-tag">Conversão</span></div>
              <p className="item-meta">Preserva cadência e ambiente ao aplicar uma nova voz com comparação sincronizada.</p>
            </article>
            <article className="workspace-panel flow-engine-card">
              <div className="flow-engine-head"><h2>Minhas vozes · Clonagem autorizada</h2><span className="flow-engine-tag">Consentimento</span></div>
              <p className="item-meta">Biblioteca local por projeto com registro explícito de autorização para cada referência.</p>
            </article>
            <article className="workspace-panel flow-engine-card">
              <div className="flow-engine-head"><h2>Sonorizar vídeo · Foley e SFX</h2><span className="flow-engine-tag">MMAudio</span></div>
              <p className="item-meta">Gera efeitos sonoros e Foley sincronizado com MMAudio local e posiciona trilhas a 24 fps.</p>
            </article>
          </div>
          {!!projects.data?.items.some(item => !item.project.archivedAt) && (
            <div className="workspace-panel flow-sonus-shortcuts">
              <strong>Atalhos rápidos de projeto</strong>
              <div className="workspace-actions">
                {projects.data.items.filter(item => !item.project.archivedAt).slice(0, 4).map(({ project: item }) => (
                  <a key={item.id} className="workspace-button" href={`#sonus/${item.id}`}>{item.name} →</a>
                ))}
              </div>
            </div>
          )}
        </section>
      </>
    )}
  </>
}
