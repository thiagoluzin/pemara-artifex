import { lazy, Suspense, useLayoutEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { ModuleId } from '../types'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import type { ConversationTurn, Preferences } from '../useCodexConversation'
import { AdvancedPreferences } from './AdvancedPreferences'
import { extractVideoFrame, useWorkspaceAction, useWorkspaceResource } from '../workspace/api'
import type { CameraPlan, CameraPose, Page, ProjectCard } from '../workspace/types'
import { ActiveGeneration } from '../workspace/GenerationJobs'
import { CinemaResults } from '../workspace/CinemaResults'
import type { VideoContinuation } from '../workspace/CinemaResults'
import { emptyAnchors } from '../workspace/generation'
import { CameraDirection } from './CameraDirection'
import { CinemaControls, type CinemaOptions, type ShotDraft } from './CinemaControls'
import { ReferencePicker } from './ReferencePicker'
import type { ImageMode, Margins } from '../workspace/generation'
import { CinemaGenerationFields, EMPTY_CINEMA } from './CinemaGenerationFields'
import type { GenerationConsent, ImageProfile } from '../workspace/generation'

const ImageMaskEditor = lazy(() => import('./ImageMaskEditor').then(module => ({ default: module.ImageMaskEditor })))
const sides = { left: 'Esquerda', right: 'Direita', top: 'Superior', bottom: 'Inferior' } as const
const REQUEST_LIMIT = 24000
const CAMERA_NUMBER = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })

function describePose(pose: CameraPose) {
  const format = (value: number) => CAMERA_NUMBER.format(value)
  return `ângulo horizontal ${format(pose.azimuthDeg)}°, elevação ${format(pose.elevationDeg)}°, distância ${format(pose.distanceM)} m, lente ${format(pose.lensMm)} mm, altura da mira ${format(pose.targetHeightM)} m`
}

interface CreatePanelProps {
  initialBrief?: { scene: string; direction: string; name?: string; appearance?: string; wardrobe?: string; referenceAssetIds?: string[] }
  sceneId?: string
  cameraPlan?: CameraPlan | null
  initialOrientation?: ShotDraft['orientation']
  module: ModuleId
  initialProject?: string
  initialMask?: string
  initialAsset?: string
  direct: boolean
  setDirect: (value: boolean) => void
  headingRef: Ref<HTMLHeadingElement>
}

const MODES = [
  { id: 'cinema', label: 'Vídeo', example: 'Crie uma cena curta de um farol acendendo ao anoitecer.' },
  { id: 'imago', label: 'Imagem', example: 'Quero uma imagem do mesmo farol visto do mar.' },
  { id: 'sonus', label: 'Áudio', example: 'Crie uma narração calma para a abertura do filme.' },
] as const

const MESSAGES: Record<string, string> = {
  EXPANSION_UNAVAILABLE: 'O Qwen e os nós de expansão precisam estar disponíveis no runtime local.',
  EXPANSION_TOO_LARGE: 'Reduza as margens para manter a tela em até 40 megapixels.',
  CODEX_BRIDGE_NOT_CONFIGURED: 'A conversa com o Codex está desativada nesta sessão do ARTIFEX.',
  CODEX_EXECUTABLE_MISSING: 'O executável do Codex não foi encontrado neste computador.',
  CODEX_LOGIN_REQUIRED: 'Entre no Codex com a sua conta ChatGPT e verifique a conexão novamente.',
  CODEX_ACCOUNT_UNSUPPORTED: 'A conversa requer uma sessão ChatGPT no Codex.',
  CODEX_CONFIG_UNSUPPORTED: 'O ARTIFEX não conseguiu iniciar o Codex com as permissões da conversa.',
  CODEX_CONNECTION_LOST: 'A conexão local com o Codex foi interrompida.',
  CODEX_FORBIDDEN: 'A conversa exige uma sessão local autorizada do ARTIFEX.',
  CODEX_INVALID_REQUEST: 'Confira o pedido e as preferências selecionadas.',
  CODEX_TIMEOUT: 'O Codex excedeu o tempo de resposta da ponte.',
  CODEX_TURN_INTERRUPTED: 'O ARTIFEX foi reiniciado durante este pedido. Confira a Galeria ou Gerações para ver os resultados.',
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

export function CreatePanel({ module, headingRef, direct, setDirect, initialProject, initialAsset, initialMask, initialBrief, sceneId, cameraPlan, initialOrientation = 'landscape' }: CreatePanelProps) {
  const [drafts, setDrafts] = useState<Record<ModuleId, string>>({ cinema: initialBrief ? [
    initialBrief.scene, initialBrief.direction, initialBrief.name, initialBrief.appearance,
    initialBrief.wardrobe && 'Figurino da cena: ' + initialBrief.wardrobe,
  ].filter(Boolean).join('\n') : '', imago: '', sonus: '' })
  const [preferences, setPreferences] = useState<Record<ModuleId, Preferences>>({ cinema: {}, imago: {}, sonus: {} })
  const [imageEngine, setImageEngine] = useState('')
  const [imageRatio, setImageRatio] = useState<ImageProfile['aspectRatio']>('16:9')
  const [imageTier, setImageTier] = useState('2K')
  const [imageLook, setImageLook] = useState('')
  const [cinemaLook, setCinemaLook] = useState('')
  const [camera, setCamera] = useState<string>()
  const [imageApproved, setImageApproved] = useState(false)
  const [videoApproved, setVideoApproved] = useState(false)
  const [cinema, setCinema] = useState(EMPTY_CINEMA)
  const [continued, setContinued] = useState<{ anchor: string; frame: number }>()
  const continuation = useWorkspaceAction()
  const continuationScope = useRef<{ destination: string }>()
  const promptField = useRef<HTMLTextAreaElement>(null)
  const resultsHeading = useRef<HTMLHeadingElement>(null)
  const [projectId, setProjectId] = useState('')
  const { state, retry, markUnavailable } = useCapabilities()
  const submitted = useRef<{ prompt: string; draft: string } | null>(null)
  const chat = useCodexConversation((turn) => {
    const original = submitted.current?.prompt === turn.prompt ? submitted.current.draft : turn.prompt
    setDrafts((current) => turn.module !== 'music' && current[turn.module].trim() === original
      ? { ...current, [turn.module]: '' } : current)
  }, markUnavailable, `criar-${initialProject ?? 'home'}-${initialAsset ?? 'sem-referencia'}${sceneId ? `-${sceneId}` : ''}`)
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
  const quick = useWorkspaceResource<{ collectionId: string; videoReady: boolean }>('/v1/quick')
  const catalog = useWorkspaceResource<CinemaOptions>(direct && module === 'cinema' ? '/v1/cinema/options' : null)
  const [shot, setShot] = useState<ShotDraft>({
    profileId: 'h3_base_native_v1',
    mode: initialBrief?.referenceAssetIds ? 'reference' : initialAsset ? 'first' : 'text',
    tier: 'production', orientation: initialOrientation,
    refs: initialBrief?.referenceAssetIds ?? (initialAsset ? [initialAsset] : []), guide: '', contentKind: '',
  })
  const [imageMode, setImageMode] = useState<ImageMode>(initialMask ? 'mask' : initialAsset ? 'reference' : 'text')
  const [maskId, setMaskId] = useState('')
  const [reference, setReference] = useState(initialAsset ?? '')
  const [margins, setMargins] = useState<Margins>({ left: 64, top: 0, right: 64, bottom: 0 })
  const expanding = direct && module === 'imago' && imageMode === 'expand'
  const source = useWorkspaceResource<{ id: string; width: number; height: number }>(expanding && reference ? '/v1/assets/' + reference : null)
  const original = source.data?.id === reference ? source.data : undefined
  const width = (original?.width ?? 0) + margins.left + margins.right
  const height = (original?.height ?? 0) + margins.top + margins.bottom
  const expansionEngine = engines.find(engine => engine.available && engine.supportsExpansion)
  const validExpansion = !!original && expansionEngine?.id === chosenEngine && width * height <= 40_000_000
    && Object.values(margins).every(v => Number.isInteger(v) && v >= 0 && v <= 2048) && Object.values(margins).some(v => v > 0)
  const [destinationProject, setDestinationProject] = useState(initialProject ?? '')
  const destination = destinationProject || quick.data?.collectionId || ''
  const sources = useWorkspaceResource<Page<ProjectCard>>(direct ? '/v1/projects?limit=100' : null)
  const fixed = shot.mode === 'fixed'
  const savedDirection = cameraPlan && destination === initialProject
    ? `Plano de câmera da cena. Abertura com ${describePose(cameraPlan.opening)}. Encerramento com ${describePose(cameraPlan.closing)}.`
    : undefined
  const direction = camera ?? savedDirection ?? ''
  const shotEngine = catalog.data?.engines.find(engine => engine.profileId === shot.profileId)
  const shotMode = shotEngine?.modes[shot.mode]
  const countReady = shot.mode === 'reference'
    ? shotMode?.referenceCounts?.includes(shot.refs.length)
    : shot.refs.length === emptyAnchors(shot.mode).length
  const motionReady = shot.profileId !== 'h3_choreography_v1' || !!shot.motion && shot.motion.contact < shot.motion.release
  const shotReady = catalog.data?.workerReady && (fixed ? guideReady && !!shot.guide : shotMode?.available)
    && (!shot.cameraProfile || shotEngine?.cameraProfiles?.[shot.cameraProfile]?.available)
    && countReady && motionReady
    && shot.refs.every(Boolean) && new Set(shot.refs).size === shot.refs.length && !!shot.contentKind
  const refSupport = (engines.find(e => e.id === chosenEngine)?.maxReferences ?? 0) > 0
  const standalone = direct && module !== 'sonus'
  const standaloneCinema = standalone && module === 'cinema'
  useLayoutEffect(() => {
    continuationScope.current = standaloneCinema ? { destination } : undefined
    return () => { continuationScope.current = undefined }
  }, [standaloneCinema, destination])

  async function continueVideo({ video, frame, profileId }: VideoContinuation) {
    const scope = continuationScope.current
    if (!scope || chat.active) return
    const anchor = await continuation.run(`${video.artifactId}/${frame}`, id => extractVideoFrame(video.artifactId, frame, id, scope.destination))
    if (!anchor || scope !== continuationScope.current) return
    setShot(current => ({
      ...current, profileId, mode: 'first', refs: [anchor.id], guide: '', motion: undefined, cameraProfile: undefined,
      contentKind: video.contentKind ?? '',
      orientation: video.width && video.height ? (video.height > video.width ? 'portrait' : 'landscape') : current.orientation,
    }))
    setContinued({ anchor: anchor.id, frame })
    promptField.current?.focus()
  }
  const look = standalone ? module === 'imago' ? imageLook : cinemaLook : ''
  const prompt = [draft.trim(), look, standalone && module === 'cinema' && !fixed && !shot.cameraProfile ? direction : ''].filter(Boolean).join('\n')
  const wantsVideo = module === 'cinema' && videoApproved
  const canGenerateVideo = wantsVideo && cinemaProfile && cinema.projectId && cinema.firstFrameAssetId && cinema.lastFrameAssetId && cinema.firstFrameAssetId !== cinema.lastFrameAssetId
    && (!cinema.guide || guideReady)
  const approveImage = !!profile && imageApproved
  const wantsImage = module === 'imago' && imageApproved
  const projectChoices = useWorkspaceResource<Page<ProjectCard>>(approveImage ? '/v1/projects?limit=100' : null)
  const canGenerate = approveImage && projectChoices.data?.items.some(({ project }) => project.id === projectId)
  const canSend = state.status === 'available' && !chat.active && !!draft.trim() && prompt.length <= REQUEST_LIMIT && latest?.status !== 'unconfirmed'
    && (!standaloneCinema || !continuation.busy)
    && (!expanding || validExpansion)
    && (standalone ? !!destination && (module === 'imago' ? !!profile && (imageMode === 'text' || (refSupport && !!reference && (imageMode !== 'mask' || !!maskId))) : shotReady)
      : (!wantsImage || !!canGenerate) && (!wantsVideo || !!canGenerateVideo))
  const statusMessage = state.status === 'checking' ? 'Consultando a API local…'
    : state.status === 'error' ? 'Não foi possível consultar a API local do ARTIFEX.'
      : state.status === 'available' ? 'Codex conectado.'
        : MESSAGES[state.reason] ?? 'A conversa com o Codex está indisponível.'
  const turnMessage = latest && (
    busyHere && latest.status === 'unconfirmed' ? 'Consultando o pedido…'
      : latest.error ? MESSAGES[latest.error] ?? TURN_MESSAGES.failed : TURN_MESSAGES[latest.status]
  )
  const destinationField = <label className="field">Salvar em<select aria-label="Salvar em" disabled={standaloneCinema && continuation.busy} value={destinationProject === quick.data?.collectionId ? '' : destinationProject} onChange={e => {
    setDestinationProject(e.target.value); setReference(''); setMaskId(''); setShot({...shot,refs:shot.refs.map(()=>''),guide:''})
  }}><option value="">Galeria avulsa · sem projeto</option>
    {sources.data?.items.map(({project}) => <option key={project.id} value={project.id}>{project.name}</option>)}
  </select></label>

  return (
    <aside className={`panel${standaloneCinema ? ' cinema-flow' : ''}`} id="create-panel" aria-labelledby="panel-title">
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>{standalone ? (module === 'imago' ? 'Imago' : 'Cinema') : 'Conversa com o Codex'}</h2>

      {module !== 'sonus' && <div className="workspace-actions">
        <button type="button" className="text-button" onClick={() => setDirect(!standalone)}>{standaloneCinema ? 'Conversar com o Codex' : standalone ? 'Conversar ou usar um projeto' : 'Criar sem projeto'}</button>
        {standaloneCinema && destination && <button type="button" className="workspace-button cinema-results-jump"
          onClick={() => resultsHeading.current?.focus()}>Ver resultados</button>}
        {!standaloneCinema && <a className="text-button" href="#avulsos">Galeria avulsa</a>}
      </div>}
      {!standaloneCinema && <Transcript key={module} entries={chat.turns[module]} module={module} />}
      {module === 'sonus' && <a className="text-button" href="#sonus">Abrir estúdio Sonus</a>}
      <form className="creation-form" onSubmit={(event) => {
        event.preventDefault()
        if (!canSend) return
        const consent: GenerationConsent | undefined = standalone ? (module === 'cinema' && shot.contentKind ? fixed ? {
          projectId: destination, firstFrameAssetId:shot.refs[0], lastFrameAssetId:shot.refs[1], guide:{assetId:shot.guide,frame:62},
          automaticRetakes:0, contentKind:shot.contentKind, userApproval:true,
        } : { projectId:destination, profileId:shot.profileId, clipMode:shot.mode as Exclude<ShotDraft['mode'],'fixed'>,
          referenceAssetIds:shot.refs, orientation:shot.orientation, videoTier:shot.tier, contentKind:shot.contentKind, ...(shot.motion ? {motion:shot.motion} : {}), ...(shot.cameraProfile ? { cameraProfile: shot.cameraProfile } : {}),userApproval:true }
        : profile ? { projectId:destination, profileId:profile.id, aspectRatio:profile.aspectRatio, imageMode, ...(imageMode === 'mask' ? { maskAssetId: maskId } : {}),
          ...(expanding ? { expansion: margins } : {}),
          referenceAssetIds:imageMode === 'text' ? [] : [reference], engineSelection:{mode:'manual',engineId:profile.engineId}, userApproval:true } : undefined) : canGenerateVideo ? {
          ...cinema, automaticRetakes: 1, userApproval: true,
        } : canGenerate && profile ? {
          projectId, profileId: profile.id, aspectRatio: profile.aspectRatio,
          engineSelection: { mode: 'manual', engineId: profile.engineId }, userApproval: true as const,
        } : undefined
        const selected: Preferences = standalone || (consent && 'firstFrameAssetId' in consent) ? {} : preferences[module]
        submitted.current = { prompt, draft: draft.trim() }
        chat.send(module, prompt, { ...selected, style: selected.style?.trim() || undefined, ...(module === 'imago' ? {format: imageRatio} : {}) }, consent)
        if (consent) {
          setImageApproved(false)
          setVideoApproved(false)
        }
      }}>
        {standalone && !standaloneCinema && destinationField}
        <div className="field">
          <label htmlFor="creation-request">O que você quer pedir ao Codex?</label>
          <textarea
            ref={promptField}
            id="creation-request"
            value={draft}
            onChange={(event) => setDrafts((current) => ({ ...current, [module]: event.target.value }))}
            placeholder={mode?.example}
            maxLength={REQUEST_LIMIT}
            rows={4}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
          />
          {standaloneCinema && continued && shot.refs[0] === continued.anchor && <p className="panel-note" role="status">Quadro {continued.frame + 1} como âncora inicial. Descreva o que acontece a seguir.</p>}
          {prompt.length > REQUEST_LIMIT && <p className="panel-note" role="status">Encurte o pedido para incluir as opções de direção.</p>}
        </div>
        {standaloneCinema && destinationField}

        {module === 'imago' && <fieldset className="generation-options" disabled={!!chat.active}>
          <legend>Configuração da imagem</legend>
          <label className="field">Gerador de imagem<select aria-label="Gerador de imagem" value={chosenEngine} onChange={e => { setImageEngine(e.target.value); setImageApproved(false); const engine = engines.find(item => item.id === e.target.value); if (!engine?.maxReferences) setImageMode('text'); else if (expanding && !engine.supportsExpansion) setImageMode('reference') }}>
            {engines.map(engine => <option key={engine.id} value={engine.id} disabled={!engine.available}>{engine.name}{engine.available ? '' : ' · indisponível'}</option>)}
          </select></label>
          {standalone && <><label className="field">Modo de imagem<select aria-label="Modo de imagem" value={imageMode} onChange={e => { setMaskId(''); setImageMode(e.target.value as ImageMode); if (e.target.value === 'expand' && expansionEngine) setImageEngine(expansionEngine.id) }}>
            <option value="text">Texto para imagem</option><option value="reference" disabled={!refSupport}>Foto por referência</option>
            <option value="expand" disabled={!expansionEngine}>Expandir bordas · Qwen</option>
            <option value="mask">Editar por máscara</option><option value="avatar" disabled={!refSupport}>Clonar avatar por referência</option><option value="person" disabled={!refSupport}>Recriar pessoa por referência</option>
          </select></label>
          {imageMode !== 'text' && destination && <ReferencePicker key={destination} projectId={destination} label="Imagem de referência" value={reference} onChange={id => { setMaskId(''); setReference(id) }} />}
          {expanding && <fieldset><legend>Margens em pixels</legend>
            <div className="expansion-margins">{(Object.keys(sides) as (keyof Margins)[]).map(side =>
              <label className="field" key={side}>{sides[side]}<input type="number" min={0} max={2048} step={1}
                value={Number.isNaN(margins[side]) ? '' : margins[side]} onChange={e => setMargins({ ...margins, [side]: e.target.valueAsNumber })} /></label>)}</div>
            {source.error && <button type="button" onClick={source.reload}>Recarregar dimensões do original</button>}
            {original && <p className="panel-note" role="status">{validExpansion
              ? `Original ${original.width} × ${original.height} · Tela final ${width} × ${height} px`
              : 'Informe margens de 0 a 2.048 px, com pelo menos uma borda positiva e até 40 megapixels no total.'}</p>}
          </fieldset>}
          {imageMode === 'mask' && reference && <Suspense fallback={<p role="status">Abrindo editor de máscara…</p>}><ImageMaskEditor key={destination + reference} sourceId={reference}
            initialMask={reference === initialAsset ? initialMask : undefined} onSaved={setMaskId} /></Suspense>}</>}
          <label className="field">Orientação<select aria-label="Orientação" value={imageRatio} onChange={e => { setImageRatio(e.target.value as ImageProfile['aspectRatio']); setImageApproved(false) }}>
            <option value="16:9">Horizontal · 16:9</option><option value="9:16">Vertical · 9:16</option>
          </select></label>
          <label className="field">{expanding ? 'Resolução do perfil' : 'Resolução de saída'}<select aria-label={expanding ? 'Resolução do perfil' : 'Resolução de saída'} value={imageTier} onChange={e => { setImageTier(e.target.value); setImageApproved(false) }}>
            {['720p', '1080p', '2K', '4K'].map(tier => {
              const match = outputs.find(p => p.aspectRatio === imageRatio && (p.tier ?? '2K') === tier)
              return <option key={tier} value={tier} disabled={!match}>{tier}{match ? ` · ${match.width} × ${match.height}` : ' · indisponível'}</option>
            })}
          </select></label>
          {standalone && <label className="field">Perfil visual<select aria-label="Perfil visual" value={imageLook} onChange={e => setImageLook(e.target.value)}>
            <option value="">Livre</option>
            <option value="Tratamento fotorrealista, materiais e iluminação naturais.">Realismo</option>
            <option value="Desenho animado em 2D, contornos definidos e cor plana.">Desenho</option>
            <option value="Visual de videogame 3D, personagens e cenários estilizados em tempo real.">Videogame</option>
            <option value="Luz suave de estúdio, fundo neutro e textura fotográfica.">Fotografia de estúdio</option>
            <option value="Retrato editorial, luz lateral natural, textura de pele preservada.">Retrato editorial</option>
            <option value="Plano cinematográfico, iluminação motivada e profundidade de campo seletiva.">Cinema</option>
            <option value="Ilustração com contornos definidos e cores chapadas.">Ilustração</option>
          </select></label>}
          {imageMode === 'mask' && <p className="panel-note">A resolução do perfil se aplica à região gerada. A versão salva mantém as dimensões do original.</p>}
          {profile && imageMode !== 'mask' && !expanding && <p className="panel-note">{profile.resize === 'lanczos'
            ? `Geração em ${profile.nativeWidth} × ${profile.nativeHeight}. Saída em ${profile.width} × ${profile.height} com Lanczos.`
            : `Geração nativa em ${profile.width} × ${profile.height}.`}</p>}
          {!standalone && <label className="archive-filter"><input type="checkbox" disabled={!profile} checked={imageApproved} onChange={(event) => setImageApproved(event.target.checked)} /> Autorizar uma imagem local</label>}
          {!standalone && approveImage && <>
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
        {standaloneCinema && <fieldset className="generation-options" disabled={!!chat.active || continuation.busy}>
          <legend>Configuração do vídeo</legend>
          {savedDirection && !fixed && !shot.cameraProfile && direction === savedDirection && <p className="panel-note">O plano de câmera da cena está selecionado.</p>}
          {catalog.data && destination && <CinemaControls options={catalog.data} draft={shot} change={setShot} destination={destination} fixedReady={guideReady} direction={<>
          <label className="field">Estilo do take<select aria-label="Estilo do take" value={cinemaLook} onChange={e => setCinemaLook(e.target.value)}>
            <option value="">Livre</option>
            <option value="Tratamento fotorrealista, materiais e iluminação naturais.">Realismo</option>
            <option value="Desenho animado em 2D, contornos definidos e cor plana.">Desenho</option>
            <option value="Visual de videogame 3D, personagens e cenários estilizados em tempo real.">Videogame</option>
          </select></label>
          {!fixed && !shot.cameraProfile && <CameraDirection reference={shot.refs[0]} value={direction}
            onChange={value => setCamera(value === savedDirection ? undefined : value)} savedDirection={savedDirection}
            guidedZoom={shot.mode === 'first' && !!catalog.data?.engines.find(e=>e.profileId === shot.profileId)?.cameraProfiles?.center_zoom_125?.available} />}
          {(fixed || !!shot.cameraProfile) && savedDirection && <p className="panel-note">Este modo usa os quadros de referência para o enquadramento.</p>}
          </>} />}
          {catalog.loading && <p role="status">Consultando os motores de vídeo…</p>}
          {catalog.error && <button type="button" onClick={catalog.reload}>Recarregar motores de vídeo</button>}
        </fieldset>}
        {standalone && !standaloneCinema && <p className="panel-note">A geração usa a GPU local e salva o resultado {destinationProject && destinationProject !== quick.data?.collectionId ? 'no projeto selecionado' : 'na Galeria avulsa'}.</p>}
        {standalone && quick.error && <button type="button" className="text-button" onClick={quick.reload}>Reconectar gerador</button>}
        {!standalone && cinemaProfile && <fieldset className="generation-options" disabled={!!chat.active}>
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
          aria-keyshortcuts="Control+Enter Meta+Enter">{standalone ? (module === 'imago' ? 'Gerar imagem' : 'Gerar vídeo') : 'Enviar ao Codex'}</button>
        {state.status === 'available' && <p className="panel-note" id="codex-usage">O envio usa a conta ChatGPT deste computador e pode consumir sua cota.</p>}

        <div className="creation-status">
          <p className="panel-note" id="assistant-status" role="status">{statusMessage}</p>
          {module !== 'sonus' && !(standalone && module === 'cinema') && (state.status === 'available' || state.status === 'unavailable') && (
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

        {!standalone && !wantsVideo && <AdvancedPreferences module={module} value={preferences[module]}
          onChange={(value) => setPreferences((current) => ({ ...current, [module]: value }))} />}
        {standaloneCinema && chat.turns.cinema.length > 0 && <details className="cinema-options"><summary>Conversa do pedido</summary>
          <Transcript entries={chat.turns.cinema} module="cinema" />
        </details>}
      </form>
      {standaloneCinema && destination ? <CinemaResults key={destination} projectId={destination} latestJobId={latest?.jobId}
        catalog={catalog.data} profileId={shot.profileId} working={continuation.busy} pending={!!chat.active}
        error={continuation.error?.message} headingRef={resultsHeading} onContinue={draft => void continueVideo(draft)} />
        : latest?.jobId && <ActiveGeneration key={latest.jobId} jobId={latest.jobId} />}
    </aside>
  )
}
