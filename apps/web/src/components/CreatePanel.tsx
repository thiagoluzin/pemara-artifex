import { useLayoutEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { ModuleId } from '../types'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import type { ConversationTurn, Preferences } from '../useCodexConversation'
import { AdvancedPreferences } from './AdvancedPreferences'
import { useWorkspaceResource } from '../workspace/api'
import type { Page, ProjectCard } from '../workspace/types'
import { ActiveGeneration } from '../workspace/GenerationJobs'
import { CinemaGenerationFields, EMPTY_CINEMA } from './CinemaGenerationFields'
import type { GenerationConsent, ImageProfile } from '../workspace/generation'

interface CreatePanelProps {
  module: ModuleId
  onModuleChange: (id: ModuleId) => void
  headingRef: Ref<HTMLHeadingElement>
}

const MODES = [
  { id: 'cinema', label: 'Vídeo', example: 'Crie uma cena curta de um farol acendendo ao anoitecer.' },
  { id: 'imago', label: 'Imagem', example: 'Quero uma imagem do mesmo farol visto do mar.' },
  { id: 'sonus', label: 'Áudio', example: 'Crie uma trilha instrumental calma, com piano e som do mar.' },
] as const

const MESSAGES: Record<string, string> = {
  CODEX_BRIDGE_NOT_CONFIGURED: 'A conversa com o Codex está desativada nesta sessão do ARTIFEX.',
  CODEX_EXECUTABLE_MISSING: 'O executável do Codex não foi encontrado neste computador.',
  CODEX_LOGIN_REQUIRED: 'Entre no Codex com a sua conta ChatGPT e verifique a conexão novamente.',
  CODEX_ACCOUNT_UNSUPPORTED: 'A conversa requer uma sessão ChatGPT no Codex.',
  CODEX_CONFIG_UNSUPPORTED: 'O ARTIFEX não conseguiu iniciar o Codex com as permissões da conversa.',
  CODEX_CONNECTION_LOST: 'A conexão local com o Codex foi interrompida.',
  CODEX_FORBIDDEN: 'A conversa exige uma sessão local autorizada do ARTIFEX.',
  CODEX_INVALID_REQUEST: 'Confira o pedido e as preferências selecionadas.',
  CODEX_TIMEOUT: 'O Codex excedeu o tempo de resposta da ponte.',
  CODEX_USAGE_LIMIT: 'O Codex atingiu um limite de uso da conta.',
  CODEX_TURN_FAILED: 'O Codex não concluiu o pedido.',
  CODEX_EMPTY_REPLY: 'O Codex concluiu o pedido sem uma resposta em texto.',
  CODEX_BUSY: 'Há um pedido em andamento em outra sessão do ARTIFEX.',
  CODEX_RATE_LIMIT: 'Aguarde um minuto para enviar outro pedido.',
  CODEX_REQUEST_UNKNOWN: 'O ARTIFEX não conseguiu localizar esse pedido. O rascunho foi preservado.',
  CODEX_REQUEST_TOO_LARGE: 'O pedido excede o tamanho permitido.',
  CODEX_REQUEST_CONFLICT: 'O pedido entrou em conflito com o estado da conversa.',
  CODEX_STATUS_UNCONFIRMED: 'A conexão caiu durante o pedido. Consulte o estado para retomar a conversa.',
  GENERATION_NOT_QUEUED: 'O Codex encerrou a resposta sem registrar a geração. O rascunho foi preservado.',
  GENERATION_UNAVAILABLE: 'A geração local está indisponível.',
  ENGINE_UNAVAILABLE: 'O motor de imagem selecionado está indisponível. Confira o estado em Modelos.',
  GENERATION_WORKER_UNAVAILABLE: 'O worker local de geração está indisponível.',
  PROJECT_NOT_FOUND: 'O projeto selecionado não está mais disponível.',
  ITEM_ARCHIVED: 'Restaure o projeto antes de gerar uma imagem.',
  CINEMA_INPUT_INVALID: 'Escolha dois quadros alinhados 16:9 do mesmo plano de câmera fixa.',
  CINEMA_CANDIDATE_INVALID: 'O take para revisão precisa ser MP4 H.264 em 1088 × 608.',
  VIDEO_RUNTIME_NOT_CONFIGURED: 'O worker de vídeo do ARTIFEX está indisponível nesta sessão.',
}

const TURN_MESSAGES = {
  pending: 'Enviando ao Codex…', running: 'Codex está respondendo…',
  cancelling: 'Aguardando o cancelamento…', completed: 'Resposta concluída.',
  canceled: 'Pedido cancelado. O rascunho foi preservado.', failed: 'O pedido falhou.',
  unconfirmed: 'Aguardando confirmação do pedido.',
}

function Transcript({ entries, module }: { entries: ConversationTurn[]; module: ModuleId }) {
  const log = useRef<HTMLOListElement>(null)
  const pinned = useRef(true)

  useLayoutEffect(() => {
    if (pinned.current && log.current) log.current.scrollTop = log.current.scrollHeight
  }, [entries])

  if (entries.length === 0) return null
  return (
    <ol className="transcript" aria-label={`Conversa de ${module}`} ref={log} tabIndex={0}
      onScroll={(event) => {
        const { scrollHeight, scrollTop, clientHeight } = event.currentTarget
        pinned.current = scrollHeight - scrollTop - clientHeight < 32
      }}>
      {entries.map((entry) => (
        <li key={entry.requestId}>
          {entry.contextReset && <p className="panel-note">Nova sessão do Codex. As mensagens anteriores ficaram no painel.</p>}
          <p className="conversation-message"><strong>Você</strong>{entry.prompt}</p>
          {entry.text && <p className="conversation-message"><strong>Codex</strong>{entry.text}</p>}
        </li>
      ))}
    </ol>
  )
}

export function CreatePanel({ module, onModuleChange, headingRef }: CreatePanelProps) {
  const [drafts, setDrafts] = useState<Record<ModuleId, string>>({ cinema: '', imago: '', sonus: '' })
  const [preferences, setPreferences] = useState<Record<ModuleId, Preferences>>({ cinema: {}, imago: {}, sonus: {} })
  const [imageEngine, setImageEngine] = useState('')
  const [imageRatio, setImageRatio] = useState<ImageProfile['aspectRatio']>('16:9')
  const [imageTier, setImageTier] = useState('2K')
  const [imageApproved, setImageApproved] = useState(false)
  const [videoApproved, setVideoApproved] = useState(false)
  const [cinema, setCinema] = useState(EMPTY_CINEMA)
  const [projectId, setProjectId] = useState('')
  const { state, retry, markUnavailable } = useCapabilities()
  const chat = useCodexConversation((turn) => {
    setDrafts((current) => current[turn.module].trim() === turn.prompt
      ? { ...current, [turn.module]: '' } : current)
  }, markUnavailable)
  const mode = MODES.find(({ id }) => id === module)
  const draft = drafts[module]
  const latest = chat.turns[module].at(-1)
  const busyHere = chat.active === module
  const imageProfiles = 'imageProfiles' in state ? state.imageProfiles ?? [] : []
  const engines = ('imageEngines' in state && state.imageEngines) || [
    { id: 'minimax_h3_image', name: 'MiniMax H3 Image', available: imageProfiles.some(p => p.engineId === 'minimax_h3_image') },
    { id: 'qwen_image_21', name: 'Qwen-Image 2.1', available: false },
  ]
  const chosenEngine = imageEngine || engines.find(e => e.available)?.id || engines[0]?.id
  const outputs = imageProfiles.filter(p => p.engineId === chosenEngine)
  const profile = module === 'imago' ? outputs.find(p => p.aspectRatio === imageRatio && (p.tier ?? '2K') === imageTier) : undefined
  const cinemaProfile = module === 'cinema' && 'cinemaProfile' in state ? state.cinemaProfile : undefined
  const guideReady = 'cinemaGuideReady' in state && state.cinemaGuideReady === true
  const wantsVideo = module === 'cinema' && videoApproved
  const canGenerateVideo = wantsVideo && cinemaProfile && cinema.projectId && cinema.firstFrameAssetId && cinema.lastFrameAssetId && cinema.firstFrameAssetId !== cinema.lastFrameAssetId
    && (!cinema.guide || guideReady)
  const approveImage = !!profile && imageApproved
  const wantsImage = module === 'imago' && imageApproved
  const projectChoices = useWorkspaceResource<Page<ProjectCard>>(approveImage ? '/v1/projects?limit=100' : null)
  const canGenerate = approveImage && projectChoices.data?.items.some(({ project }) => project.id === projectId)
  const canSend = state.status === 'available' && !chat.active && !!draft.trim() && latest?.status !== 'unconfirmed'
    && (!wantsImage || !!canGenerate) && (!wantsVideo || !!canGenerateVideo)
  const statusMessage = state.status === 'checking' ? 'Consultando a API local…'
    : state.status === 'error' ? 'Não foi possível consultar a API local do ARTIFEX.'
      : state.status === 'available' ? 'Codex conectado.'
        : MESSAGES[state.reason] ?? 'A conversa com o Codex está indisponível.'
  const turnMessage = latest && (
    busyHere && latest.status === 'unconfirmed' ? 'Consultando o pedido…'
      : latest.error ? MESSAGES[latest.error] ?? TURN_MESSAGES.failed : TURN_MESSAGES[latest.status]
  )

  return (
    <aside className="panel" id="create-panel" aria-labelledby="panel-title">
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>Nova criação</h2>

      <div className="panel-tabs" role="group" aria-label="Tipo de criação">
        {MODES.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-pressed={module === id}
            className={`panel-tab${module === id ? ' active' : ''}`}
            onClick={() => onModuleChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <Transcript key={module} entries={chat.turns[module]} module={module} />
      {module === 'sonus' && <a className="text-button" href="#sonus">Abrir estúdio Sonus</a>}
      <form className="creation-form" onSubmit={(event) => {
        event.preventDefault()
        if (!canSend) return
        const consent: GenerationConsent | undefined = canGenerateVideo ? {
          ...cinema, automaticRetakes: 1, userApproval: true,
        } : canGenerate && profile ? {
          projectId, profileId: profile.id, aspectRatio: profile.aspectRatio,
          engineSelection: { mode: 'manual', engineId: profile.engineId }, userApproval: true as const,
        } : undefined
        const selected: Preferences = consent && 'firstFrameAssetId' in consent ? {} : preferences[module]
        chat.send(module, draft.trim(), { ...selected, style: selected.style?.trim() || undefined, ...(module === 'imago' ? {format: imageRatio} : {}) }, consent)
        if (consent) {
          setImageApproved(false)
          setVideoApproved(false)
        }
      }}>
        <div className="field">
          <label htmlFor="creation-request">O que você quer pedir ao Codex?</label>
          <textarea
            id="creation-request"
            value={draft}
            onChange={(event) => setDrafts((current) => ({ ...current, [module]: event.target.value }))}
            placeholder={mode?.example}
            maxLength={24000}
            rows={4}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
          />
        </div>

        {module === 'imago' && <fieldset className="generation-options" disabled={!!chat.active}>
          <legend>Configuração da imagem</legend>
          <label className="field">Gerador de imagem<select aria-label="Gerador de imagem" value={chosenEngine} onChange={e => { setImageEngine(e.target.value); setImageApproved(false) }}>
            {engines.map(engine => <option key={engine.id} value={engine.id} disabled={!engine.available}>{engine.name}{engine.available ? '' : ' · indisponível'}</option>)}
          </select></label>
          <label className="field">Orientação<select aria-label="Orientação" value={imageRatio} onChange={e => { setImageRatio(e.target.value as ImageProfile['aspectRatio']); setImageApproved(false) }}>
            <option value="16:9">Horizontal · 16:9</option><option value="9:16">Vertical · 9:16</option>
          </select></label>
          <label className="field">Resolução de saída<select aria-label="Resolução de saída" value={imageTier} onChange={e => { setImageTier(e.target.value); setImageApproved(false) }}>
            {['720p', '1080p', '2K', '4K'].map(tier => {
              const match = outputs.find(p => p.aspectRatio === imageRatio && (p.tier ?? '2K') === tier)
              return <option key={tier} value={tier} disabled={!match}>{tier}{match ? ` · ${match.width} × ${match.height}` : ' · indisponível'}</option>
            })}
          </select></label>
          {profile && <p className="panel-note">{profile.resize === 'lanczos'
            ? `Geração em ${profile.nativeWidth} × ${profile.nativeHeight}. Saída em ${profile.width} × ${profile.height} com Lanczos.`
            : `Geração nativa em ${profile.width} × ${profile.height}.`}</p>}
          <label className="archive-filter"><input type="checkbox" disabled={!profile} checked={imageApproved} onChange={(event) => setImageApproved(event.target.checked)} /> Autorizar uma imagem local</label>
          {approveImage && <>
            <p className="panel-note">O render pode ocupar quase toda a VRAM disponível.</p>
            <label className="field">Projeto da imagem<select required value={projectId} onChange={(event) => setProjectId(event.target.value)} disabled={!projectChoices.data?.items.length}>
              <option value="">Selecione um projeto</option>
              {projectChoices.data?.items.map(({ project }) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select></label>
            {projectChoices.loading && <p className="panel-note">Carregando projetos…</p>}
            {projectChoices.error && <button type="button" className="text-button" onClick={projectChoices.reload}>Recarregar projetos</button>}
            {projectChoices.data?.items.length === 0 && <a className="text-button" href="#projetos">Criar projeto</a>}
          </>}
        </fieldset>}
        {wantsImage && !profile && <button type="button" className="text-button" onClick={() => setImageApproved(false)}>Retirar autorização de imagem</button>}
        {cinemaProfile && <fieldset className="generation-options" disabled={!!chat.active}>
          <label className="archive-filter"><input type="checkbox" checked={videoApproved} onChange={(event) => setVideoApproved(event.target.checked)} /> Autorizar vídeo e até uma nova tentativa local</label>
          {wantsVideo && <>
            <p className="panel-note">Câmera fixa com dois quadros do mesmo plano. O Cinema verifica movimento, luz e cor antes de liberar a prévia.</p>
            {'cinemaReady' in state && !state.cinemaReady && <p className="panel-note">O pedido pode aguardar o runtime H3 de vídeo.</p>}
            <CinemaGenerationFields value={cinema} onChange={setCinema} guideReady={guideReady} />
          </>}
        </fieldset>}
        {wantsVideo && !cinemaProfile && <button type="button" className="text-button" onClick={() => setVideoApproved(false)}>Retirar autorização de vídeo</button>}

        <button type="submit" className="btn-primary" disabled={!canSend}
          aria-describedby={state.status === 'available' ? 'codex-usage' : 'assistant-status'}
          aria-keyshortcuts="Control+Enter Meta+Enter">Enviar ao Codex</button>
        {state.status === 'available' && <p className="panel-note" id="codex-usage">O envio usa a conta ChatGPT deste computador e pode consumir sua cota.</p>}

        <div className="creation-status">
          <p className="panel-note" id="assistant-status" role="status">{statusMessage}</p>
          {module !== 'sonus' && (state.status === 'available' || state.status === 'unavailable') && (
            <p className="panel-note" id="engine-status">{state.generationReady ? 'Geração de imagem local disponível em Imago.' : 'Motores de geração indisponíveis.'}</p>
          )}
          {(state.status === 'error' || (state.status === 'unavailable' && state.reason !== 'CODEX_BRIDGE_NOT_CONFIGURED')) && (
            <button type="button" className="text-button" onClick={retry}>Verificar conexão</button>
          )}
          {(turnMessage || chat.active) && (
            <p className="panel-note" role="status" aria-label="Estado do pedido">
              {chat.active && !busyHere ? 'Há um pedido em andamento em outro módulo.' : turnMessage}
            </p>
          )}
          {busyHere && latest && ['pending', 'running', 'cancelling'].includes(latest.status) && (
            <button type="button" className="text-button" disabled={chat.canceling || latest.status === 'cancelling'}
              onClick={() => void chat.cancel(latest)}>{chat.canceling ? 'Solicitando cancelamento…' : 'Cancelar pedido'}</button>
          )}
          {busyHere && chat.cancelError && <p className="panel-note" role="alert">O cancelamento não foi confirmado. Tente novamente.</p>}
          {latest?.status === 'unconfirmed' && (
            <button type="button" className="text-button" disabled={!!chat.active} onClick={() => chat.recover(latest)}>Consultar pedido</button>
          )}
          {module === 'imago' && 'generationReason' in state && state.generationReason && state.generationReason !== 'ADAPTERS_NOT_CONFIGURED' && !profile && (
            <button type="button" className="text-button" onClick={retry}>Verificar motor local</button>
          )}
        </div>

        {!wantsVideo && <AdvancedPreferences module={module} value={preferences[module]}
          onChange={(value) => setPreferences((current) => ({ ...current, [module]: value }))} />}
      </form>
      {latest?.jobId && <ActiveGeneration key={latest.jobId} jobId={latest.jobId} />}
    </aside>
  )
}
