import { StartWithFiles } from './StartWithFiles'
import { draftKey as scoped } from '../drafts'
import { useRef, useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { SimpleRequest } from '../components/SimpleRequest'
import { BackToSimple } from '../components/BackToSimple'
import { useCodexConversation } from '../useCodexConversation'
import { apiUrl, useWorkspaceResource } from './api'
import type { ConversionConsent, FoleyConsent, GenerationJob, NarrationConsent, SonusPreset } from './generation'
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
  const draftKey = scoped('voz:' + project.id)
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

function SonusProject({ project, capability, sound, sourceId }: { sound?: boolean; sourceId?: string; project: Project; capability?: SonusCapabilities }) {
  const [mode, setMode] = useState<Mode>(sound ? 'video_sound' : 'narration')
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
      <FoleyForm initialVideo={sourceId} project={project} capability={capability?.sfx} ready={ready} submit={submit} />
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

function QuickNarration({ destination, projectName, capability, advanced, reload }: {
  destination: string; projectName?: string; capability?: NarrationCapability; advanced: () => void; reload: () => void
}) {
  const key = scoped('voz:' + destination)
  const [draft, setDraft] = useState(() => loadDraft(key))
  const bridge = useCapabilities()
  const chat = useCodexConversation(() => {}, bridge.markUnavailable, 'sonus-' + destination)
  const history = useWorkspaceResource<{items: GenerationJob[]}>(apiUrl('/v1/generations', {projectId: destination, mediaType: 'audio'}))
  const presets = (capability?.presets ?? []).map(preset => {
    const sample = history.data?.items?.find(job => job.projectId === destination && job.status === 'COMPLETED' &&
      job.mediaType === 'audio' && job.intent === 'narration' && job.receipt?.audio?.presetId === preset.id)
    return { ...preset, sampleUrl: sample?.receipt?.previewUrl }
  })
  const limit = capability?.profile.maxTextCharacters ?? 600
  function update(changes: Partial<ScriptDraft>) {
    const next = { ...draft, ...changes }
    setDraft(next)
    try { localStorage.setItem(key, JSON.stringify(next)) } catch { /* Sessão sem armazenamento. */ }
  }
  function submit() {
    if (!capability || capability.status !== 'available' || !draft.text.trim()) return
    chat.send('sonus', 'Gere a narração local com o texto e a interpretação confirmados no Sonus.', {}, {
      projectId: destination, profileId: capability.profile.id, presetId: draft.preset,
      title: draft.title.trim() || EMPTY_DRAFT.title, text: draft.text.trim(), userApproval: true,
    })
  }
  const issue = bridge.state.status === 'checking' ? 'Conectando…'
    : bridge.state.status !== 'available' || capability?.status !== 'available'
      ? 'Não foi possível acessar a narração. Seu texto continua aqui.' : undefined
  return <SimpleRequest destination={destination} projectName={projectName}
    settings={{ kind: 'audio', presets, preset: draft.preset, choosePreset: preset => update({ preset }) }}
    text={draft.text} limit={limit} changeText={text => update({ text })} chat={chat}
    canSend={presets.some(item => item.id === draft.preset)} submit={submit} advanced={advanced}
    issue={issue} retry={() => { bridge.retry(); reload() }} />
}

export function SonusWorkspace({ projectId, sound, sourceId }: { projectId?: string; sound?: boolean; sourceId?: string }) {
  const [advanced, setAdvanced] = useState(!!sound)
  const quick = useWorkspaceResource<{collectionId: string}>(!projectId ? '/v1/quick' : null)
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?status=all&limit=100')
  const selected = useWorkspaceResource<ProjectDetail>(projectId ? '/v1/projects/' + projectId : null)
  const capability = useWorkspaceResource<SonusCapabilities>('/v1/sonus')
  const project = selected.data?.project
  const choiceMissing = project && !projects.data?.items.some(item => item.project.id === project.id)
  const destination = projectId ? project?.id : quick.data?.collectionId
  if (!advanced && !project?.archivedAt && !project?.archivedOnDisk && !project?.storageOperation) {
    return <>
      <a className="workspace-back" href={projectId ? '#projetos/' + projectId : '#inicio'}>
        {projectId ? 'Voltar ao projeto' : 'Voltar ao início'}
      </a>
      <Feedback loading={quick.loading || selected.loading || capability.loading}
        error={quick.error ?? selected.error ?? capability.error} onRetry={() => { quick.reload(); selected.reload(); capability.reload() }} />
      {destination && <QuickNarration key={destination} destination={destination} projectName={project?.name}
        capability={capability.data?.narration} advanced={() => setAdvanced(true)} reload={capability.reload} />}
    </>
  }

  return <>
    <header className="workspace-header">
      <div>{projectId && <a className="workspace-back" href={'#projetos/' + projectId}>Voltar ao projeto</a>}<h1>Estúdio de áudio</h1></div>
      {!project?.archivedAt && !project?.archivedOnDisk && !project?.storageOperation &&
        <BackToSimple onClick={() => setAdvanced(false)} />}
      {projectId && <a className="workspace-button" href={'#biblioteca/' + projectId + '/audio'}>Biblioteca de áudio</a>}
    </header>
    {sound && !projectId && <StartWithFiles task="sound" onChange={projects.reload} />}
    <div className="workspace-panel sonus-project">
      <label className="field">Projeto<select value={projectId ?? ''} onChange={event => {
        window.location.hash = (event.target.value ? '#sonus/' + event.target.value : '#sonus') + (sound ? '/som' : '')
      }}>
        <option value="">Selecione um projeto</option>
        {choiceMissing && <option value={project.id}>{project.name}</option>}
        {projects.data?.items.map(({ project: item }) => <option key={item.id} value={item.id}>{item.name}{item.archivedAt ? ' · Arquivado' : ''}</option>)}
      </select></label>
      <a className="workspace-back" href="#projetos/novo">Criar projeto</a>
    </div>
    <Feedback loading={projects.loading || selected.loading || capability.loading} error={selected.error ?? projects.error ?? capability.error}
      onRetry={() => { selected.reload(); projects.reload(); capability.reload() }} />
    {project ? <SonusProject sound={sound} sourceId={sourceId} key={project.id} project={project} capability={capability.data} /> : (
      <p className="workspace-empty">Para trocar voz ou sonorizar, escolha um projeto. Para narrar sem projeto, volte ao modo simples.</p>
    )}
  </>
}
