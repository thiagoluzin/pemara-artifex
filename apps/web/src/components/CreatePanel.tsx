import { VideoStart } from './VideoStart'
import { useCreationDraft } from './useCreationDraft'
import { lazy, Suspense, useLayoutEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { ModuleId } from '../types'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import type { ConversationTurn, Preferences } from '../useCodexConversation'
import { AdvancedPreferences } from './AdvancedPreferences'
import { extractVideoFrame, useWorkspaceAction, useWorkspaceResource } from '../workspace/api'
import type { CameraPlan, CameraPose, Page, ProjectCard } from '../workspace/types'
import { ActiveGeneration, ImagoResults } from '../workspace/GenerationJobs'
import { CinemaResults } from '../workspace/CinemaResults'
import type { VideoContinuation } from '../workspace/CinemaResults'
import { EMPTY_CINEMA, emptyAnchors } from '../workspace/generation'
import type { GenerationConsent, ImageMode, ImageProfile, Margins } from '../workspace/generation'
import { CameraDirection } from './CameraDirection'
import { CinemaControls, type CinemaOptions, type ShotDraft } from './CinemaControls'
import { ReferencePicker } from './ReferencePicker'
import { CinemaGenerationFields } from './CinemaGenerationFields'
import { SimpleVideo } from './SimpleVideo'
import { SimpleRequest } from './SimpleRequest'
import { BackToSimple } from './BackToSimple'
import { StudioModeBar } from './StudioModeBar'
import { FlowIngredientsDrawer } from './FlowIngredientsDrawer'
import atlasThumb from '../assets/demo/atlas-boreal.webp'
import cidadeThumb from '../assets/demo/frequencia-da-cidade.webp'
import pedraThumb from '../assets/demo/jardim-de-pedra.webp'

const CAPSULE_CAMERA_PRESETS = [
  { id: 'free', label: 'Livre', badge: 'AUTO', motion: '', thumb: atlasThumb, prompt: '' },
  { id: 'push', label: 'Push-in', badge: 'IN', motion: 'push', thumb: atlasThumb, prompt: 'A câmera se aproxima lentamente do sujeito em uma trajetória contínua.' },
  { id: 'pull', label: 'Pull-out', badge: 'OUT', motion: 'pull', thumb: pedraThumb, prompt: 'Recue a câmera gradualmente para revelar o ambiente ao redor do sujeito.' },
  { id: 'orbit-r', label: 'Órbita D', badge: '↻', motion: 'orbit-right', thumb: cidadeThumb, prompt: 'Contorne o sujeito pela direita mantendo-o no centro do quadro.' },
  { id: 'orbit-l', label: 'Órbita E', badge: '↺', motion: 'orbit-left', thumb: atlasThumb, prompt: 'Contorne o sujeito pela esquerda mantendo-o no centro do quadro.' },
  { id: 'crane', label: 'Grua ↑', badge: 'CRN', motion: 'crane', thumb: pedraThumb, prompt: 'Eleve a câmera e incline-a para baixo para acompanhar o sujeito.' },
  { id: 'handheld', label: 'Handheld', badge: 'HND', motion: 'handheld', thumb: cidadeThumb, prompt: 'Filme com câmera na mão, com oscilações discretas de um operador.' },
  { id: 'focus', label: 'Rack focus', badge: 'DOF', motion: 'focus', thumb: atlasThumb, prompt: 'Transfira o foco do primeiro plano para o sujeito ao fundo.' },
] as const

const ImageMaskEditor = lazy(() => import('./ImageMaskEditor').then(module => ({ default: module.ImageMaskEditor })))
const sides = { left: 'Esquerda', right: 'Direita', top: 'Superior', bottom: 'Inferior' } as const
const REQUEST_LIMIT = 24000
const CAMERA_NUMBER = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })


function describePose(pose: CameraPose) {
  const format = (value: number) => CAMERA_NUMBER.format(value)
  return `ângulo horizontal ${format(pose.azimuthDeg)}°, elevação ${format(pose.elevationDeg)}°, distância ${format(pose.distanceM)} m, lente ${format(pose.lensMm)} mm, altura da mira ${format(pose.targetHeightM)} m`
}

interface CreatePanelProps {
  landing?: () => void
  fromVideo?: boolean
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
  CAMERA_PLAN_CHANGED: 'O plano de câmera mudou. Reabra a cena no Cinema.',
  SCENE_NOT_FOUND: 'A cena do plano de câmera está indisponível. Confira a estrutura do projeto.',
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

// An empty slot, a pair of keyframes or a guide is not a photo request.
// Keep the original setup intact for the next visit to advanced mode.
function basicShot(shot: ShotDraft): ShotDraft {
  const refs = shot.mode === 'first' || shot.mode === 'reference' ? shot.refs.filter(Boolean) : []
  return {
    profileId: shot.profileId, tier: shot.tier, orientation: shot.orientation, contentKind: shot.contentKind,
    mode: !refs.length ? 'text' : shot.mode, refs, guide: '',
  }
}

export function CreatePanel({ landing, module, headingRef, direct, setDirect, initialProject, initialAsset, initialMask, initialBrief, sceneId, cameraPlan, fromVideo, initialOrientation = 'landscape' }: CreatePanelProps) {
  const [destinationProject, setDestinationProject] = useState(initialProject ?? '')
  const { drafts, setDrafts, imageRatio, setImageRatio, studioReference, setReference, studioShot, setShot, stored } =
    useCreationDraft(['criar', initialProject || 'gallery', initialAsset, initialMask, sceneId, initialBrief ? location.hash : ''].join('/'), { cinema: initialBrief ? [
    initialBrief.scene, initialBrief.direction, initialBrief.name, initialBrief.appearance,
    initialBrief.wardrobe && 'Figurino da cena: ' + initialBrief.wardrobe,
  ].filter(Boolean).join('\n') : '', imago: '', sonus: '' }, {
    profileId: 'h3_base_native_v1',
    mode: initialBrief?.referenceAssetIds ? 'reference' : initialAsset ? 'first' : 'text',
    tier: 'production', orientation: initialOrientation,
    refs: initialBrief?.referenceAssetIds ?? (initialAsset ? [initialAsset] : []), guide: '', contentKind: '',
  }, initialAsset, destinationProject === (initialProject ?? ''))
  const [preferences, setPreferences] = useState<Record<ModuleId, Preferences>>({ cinema: {}, imago: {}, sonus: {} })
  const [imageEngine, setImageEngine] = useState('')
  const [imageTier, setImageTier] = useState('2K')
  const [imageLook, setImageLook] = useState('')
  const [cinemaLook, setCinemaLook] = useState('')
  const [camera, setCamera] = useState<string>()
  const [imageApproved, setImageApproved] = useState(false)
  const [videoApproved, setVideoApproved] = useState(false)
  const [advancedVideo, setAdvancedVideo] = useState(!!initialBrief || location.hash.endsWith('/advanced'))
  const [advancedImage, setAdvancedImage] = useState(!!initialMask || location.hash.endsWith('/advanced'))
  const [ingredientsOpen, setIngredientsOpen] = useState(false)
  const [cameraMenuOpen, setCameraMenuOpen] = useState(false)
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
  const [simpleTake, setSimpleTake] = useState<{ source: ShotDraft; draft: ShotDraft }>()
  const separateVideo = !advancedVideo && simpleTake?.source === studioShot
  const shot = separateVideo ? simpleTake.draft : studioShot
  const [studioImageMode, setImageMode] = useState<ImageMode>(initialMask ? 'mask' : studioReference ? 'reference' : 'text')
  const [maskId, setMaskId] = useState('')
  const [maskDirty, setMaskDirty] = useState(false)
  const [basicPhoto, setBasicPhoto] = useState<{ source: string; id: string }>()
  const separateImage = !advancedImage && basicPhoto?.source === studioReference
  const reference = separateImage ? basicPhoto.id : studioReference
  const imageMode = separateImage ? (reference ? 'reference' : 'text') : studioImageMode
  const [margins, setMargins] = useState<Margins>({ left: 64, top: 0, right: 64, bottom: 0 })
  const expanding = direct && module === 'imago' && imageMode === 'expand'
  const source = useWorkspaceResource<{ id: string; width: number; height: number }>(expanding && reference ? '/v1/assets/' + reference : null)
  const original = source.data?.id === reference ? source.data : undefined
  const width = (original?.width ?? 0) + margins.left + margins.right
  const height = (original?.height ?? 0) + margins.top + margins.bottom
  const expansionEngine = engines.find(engine => engine.available && engine.supportsExpansion)
  const validExpansion = !!original && expansionEngine?.id === chosenEngine && width * height <= 40_000_000
    && Object.values(margins).every(v => Number.isInteger(v) && v >= 0 && v <= 2048) && Object.values(margins).some(v => v > 0)
  const destination = destinationProject || quick.data?.collectionId || ''
  const isQuickDestination = !destinationProject || destinationProject === quick.data?.collectionId
  const approveImage = !!profile && imageApproved
  const projectList = useWorkspaceResource<Page<ProjectCard>>(direct || approveImage ? '/v1/projects?limit=100' : null)
  const fixed = shot.mode === 'fixed'
  const savedDirection = cameraPlan && destination === initialProject
    ? `Plano de câmera da cena. Abertura com ${describePose(cameraPlan.opening)}. Encerramento com ${describePose(cameraPlan.closing)}.`
    : undefined
  const direction = advancedVideo ? camera ?? savedDirection ?? '' : ''
  const shotEngine = catalog.data?.engines.find(engine => engine.profileId === shot.profileId)
  const shotMode = shotEngine?.modes[shot.mode]
  const zoomProfile = shotEngine?.cameraProfiles?.center_zoom_125
  const savedZoom = zoomProfile?.savedPlan
  const compatiblePlan = sceneId && savedDirection && cameraPlan && savedZoom
    && cameraPlan.closing.lensMm === cameraPlan.opening.lensMm * savedZoom.targetScale
    && cameraPlan.closing.azimuthDeg === cameraPlan.opening.azimuthDeg
    && cameraPlan.closing.elevationDeg === cameraPlan.opening.elevationDeg
    && cameraPlan.closing.distanceM === cameraPlan.opening.distanceM
    && cameraPlan.closing.targetHeightM === cameraPlan.opening.targetHeightM
    ? { sceneId, plan: cameraPlan } : undefined
  const savedZoomReady = !!compatiblePlan && !!zoomProfile?.available && savedZoom !== undefined
    && shot.tier === savedZoom.videoTier && shot.orientation === savedZoom.orientation && shot.contentKind === savedZoom.contentKind
  const countReady = shot.mode === 'reference'
    ? shotMode?.referenceCounts?.includes(shot.refs.length)
    : shot.refs.length === emptyAnchors(shot.mode).length
  const motionReady = shot.profileId !== 'h3_choreography_v1' || !!shot.motion && shot.motion.contact < shot.motion.release
  const shotReady = catalog.data?.workerReady && (fixed ? guideReady && !!shot.guide : shotMode?.available)
    && (!shot.cameraProfile || shotEngine?.cameraProfiles?.[shot.cameraProfile]?.available)
    && (!shot.useSavedCameraPlan || savedZoomReady)
    && countReady && motionReady
    && shot.refs.every(Boolean) && new Set(shot.refs).size === shot.refs.length && !!shot.contentKind
  const refSupport = (engines.find(e => e.id === chosenEngine)?.maxReferences ?? 0) > 0
  const standalone = direct && module !== 'sonus'
  const standaloneCinema = standalone && module === 'cinema'
  const standaloneImago = standalone && module === 'imago'
  const continuingVideo = standaloneCinema && fromVideo && shot.mode === 'first' && shot.refs[0] === initialAsset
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
      useSavedCameraPlan: false,
      contentKind: video.contentKind ?? '',
      orientation: video.width && video.height ? (video.height > video.width ? 'portrait' : 'landscape') : current.orientation,
    }))
    setContinued({ anchor: anchor.id, frame })
    promptField.current?.focus()
  }

  function insertIngredientMention(snippet: string) {
    setDrafts(current => {
      const existing = current[module]
      const separator = existing && !existing.endsWith('\n') && !existing.endsWith(' ') ? '\n' : ''
      return { ...current, [module]: `${existing}${separator}${snippet}` }
    })
    promptField.current?.focus()
  }

  function pickIngredientAsset(assetId: string) {
    if (standaloneCinema) {
      setShot(current => {
        if (current.mode === 'text') return { ...current, mode: 'first', refs: [assetId] }
        const emptyIdx = current.refs.findIndex(r => !r)
        const nextRefs = emptyIdx >= 0 ? current.refs.map((r, idx) => idx === emptyIdx ? assetId : r) : [assetId, ...current.refs.slice(1)]
        return { ...current, refs: nextRefs }
      })
    } else if (standaloneImago) {
      if (imageMode === 'text' && refSupport) setImageMode('reference')
      setMaskId('')
      setReference(assetId)
    }
  }

  const look = standaloneImago && advancedImage ? imageLook : standaloneCinema && advancedVideo ? cinemaLook : ''
  const prompt = [draft.trim(), look, standalone && module === 'cinema' && !fixed && !shot.cameraProfile ? direction : ''].filter(Boolean).join('\n')
  const wantsVideo = module === 'cinema' && videoApproved
  const canGenerateVideo = wantsVideo && cinemaProfile && cinema.projectId && cinema.firstFrameAssetId && cinema.lastFrameAssetId && cinema.firstFrameAssetId !== cinema.lastFrameAssetId
    && (!cinema.guide || guideReady)
  const wantsImage = module === 'imago' && imageApproved
  const canGenerate = approveImage && projectList.data?.items.some(({ project }) => project.id === projectId)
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
  const activeCapsuleCamera = CAPSULE_CAMERA_PRESETS.find(item => item.prompt === direction) ?? CAPSULE_CAMERA_PRESETS[0]

  const destinationField = (
    <label className="field hf-compact-field">Salvar em
      <select aria-label="Salvar em" disabled={standaloneCinema && continuation.busy} value={destinationProject === quick.data?.collectionId ? '' : destinationProject} onChange={e => {
        const nextProject = e.target.value
        if (initialBrief) {
          setDestinationProject(nextProject)
          setReference('')
          setMaskId('')
          setShot(current => ({ ...current, refs: current.refs.map(() => ''), guide: '',
            lightingAnchorAssetIds: undefined, cameraProfile: undefined, useSavedCameraPlan: false }))
          return
        }
        const studio = module === 'cinema' ? '#cinema' : '#imago'
        location.hash = studio + (nextProject ? '/' + nextProject : '') + '/advanced'
      }}>
        <option value="">Galeria de criações · sem projeto</option>
        {!isQuickDestination && !projectList.data?.items.some(({ project }) => project.id === destinationProject) &&
          <option value={destinationProject}>Projeto selecionado</option>}
        {projectList.data?.items.map(({ project }) => <option key={project.id} value={project.id}>{project.name}</option>)}
      </select>
    </label>
  )

  function submitRequest() {
    if (!canSend) return
    const consent: GenerationConsent | undefined = standalone ? (module === 'cinema' && shot.contentKind ? fixed ? {
      projectId: destination, firstFrameAssetId: shot.refs[0], lastFrameAssetId: shot.refs[1], guide: { assetId: shot.guide, frame: 62 },
      automaticRetakes: 0, contentKind: shot.contentKind, userApproval: true,
    } : { projectId: destination, profileId: shot.profileId, clipMode: shot.mode as Exclude<ShotDraft['mode'], 'fixed'>,
      ...(['h3_singularity_abiray_int8','h3_singularity_abiray_turbo4'].includes(shot.profileId) ? {fifteenSeconds:!!shot.fifteenSeconds,spectrum:shot.spectrum!==false} : {}),
      ...(shot.mode==='reference' && shot.lightingAnchorAssetIds?.length && shot.lightingAnchorAssetIds.every(id=>shot.refs.includes(id)) ? {lightingAnchorAssetIds:shot.lightingAnchorAssetIds} : {}),
      referenceAssetIds: shot.refs, orientation: shot.orientation, videoTier: shot.tier, contentKind: shot.contentKind, ...(shot.motion ? { motion: shot.motion } : {}), ...(shot.cameraProfile ? { cameraProfile: shot.cameraProfile } : {}),
      ...(shot.useSavedCameraPlan && compatiblePlan ? { cameraPlanSource: compatiblePlan } : {}), userApproval: true }
    : profile ? { projectId: destination, profileId: profile.id, aspectRatio: profile.aspectRatio, imageMode, ...(imageMode === 'mask' ? { maskAssetId: maskId } : {}),
      ...(expanding ? { expansion: margins } : {}),
      referenceAssetIds: imageMode === 'text' ? [] : [reference], engineSelection: { mode: 'manual', engineId: profile.engineId }, userApproval: true } : undefined) : canGenerateVideo ? {
      ...cinema, automaticRetakes: 1, userApproval: true,
    } : canGenerate && profile ? {
      projectId, profileId: profile.id, aspectRatio: profile.aspectRatio,
      engineSelection: { mode: 'manual', engineId: profile.engineId }, userApproval: true as const,
    } : undefined
    const selected: Preferences = standalone || (consent && 'firstFrameAssetId' in consent) ? {} : preferences[module]
    submitted.current = { prompt, draft: draft.trim() }
    chat.send(module, prompt, { ...selected, style: selected.style?.trim() || undefined, ...(module === 'imago' ? { format: imageRatio } : {}) }, consent)
    if (consent) {
      setImageApproved(false)
      setVideoApproved(false)
    }
  }

  if (landing) return <VideoStart draft={drafts.cinema} stored={stored} photos={studioShot.refs.filter(Boolean).length}
    setDraft={cinema => setDrafts(current => ({ ...current, cinema }))} start={() => { setAdvancedVideo(false); landing() }}
    destination={destination} attach={asset => {
      setSimpleTake(undefined)
      setShot(current => ({ ...basicShot(current), mode: 'first', refs: [asset.id],
        orientation: asset.height && asset.width && asset.height > asset.width ? 'portrait' : 'landscape' }))
    }} />

  function returnToSimple() {
    if (standaloneImago && maskDirty && !window.confirm('A seleção da máscara ainda não foi salva. Voltar ao modo simples e descartar essa seleção?')) return
    setIngredientsOpen(false)
    setCameraMenuOpen(false)
    if (standaloneCinema) {
      const exclusive = shot.cameraProfile || shot.motion || shot.lightingAnchorAssetIds?.length ||
        shot.fifteenSeconds || shot.guide || shot.useSavedCameraPlan || shot.spectrum === false ||
        shot.mode === 'pair' || shot.mode === 'fixed' || shot.refs.some(id => !id)
      if (!exclusive) setSimpleTake(undefined)
      else if (simpleTake?.source !== shot) setSimpleTake({ source: shot, draft: basicShot(shot) })
      setAdvancedVideo(false)
    } else {
      const exclusive = imageMode !== 'text' && (imageMode !== 'reference' || !reference)
      if (!exclusive) setBasicPhoto(undefined)
      else if (basicPhoto?.source !== reference) setBasicPhoto({ source: reference, id: reference })
      setAdvancedImage(false)
    }
  }

  if (standaloneImago && !advancedImage) {
    const issue = state.status === 'checking' ? 'Conectando…'
      : state.status !== 'available' || (isQuickDestination && quick.error) ? 'Não foi possível conectar. Seu texto continua aqui.'
        : !profile ? 'A imagem neste formato está indisponível agora.'
          : reference && !refSupport && imageMode === 'reference' ? 'Remova a foto ou escolha um gerador compatível no modo avançado.' : undefined
    return <SimpleRequest key={destinationProject || 'gallery'} headingRef={headingRef} destination={destination}
      projectName={isQuickDestination ? undefined : projectList.data?.items.find(item => item.project.id === destination)?.project.name ?? 'seu projeto'}
      text={draft} changeText={value => setDrafts(current => ({ ...current, imago: value }))} limit={REQUEST_LIMIT}
      chat={chat} canSend={!!canSend} submit={submitRequest} advanced={() => setAdvancedImage(true)}
      issue={issue} retry={() => { retry(); quick.reload() }}
      settings={{ kind: 'image', ratio: imageRatio, changeRatio: setImageRatio, paused: !!imageLook || separateImage,
        canExpand: !!expansionEngine,
        edit: mode => {
          if (!reference || (mode === 'expand' && !expansionEngine)) return
          setReference(reference)
          setMaskId('')
          setImageMode(mode)
          if (mode === 'expand' && expansionEngine) setImageEngine(expansionEngine.id)
          setAdvancedImage(true)
        },
        acceptsPhoto: refSupport, reference: imageMode === 'reference' ? reference : '',
        choose: file => {
          if (separateImage) setBasicPhoto({ source: studioReference, id: file?.id ?? '' })
          else {
            setReference(file?.id ?? '')
            setMaskId('')
            setImageMode(file ? 'reference' : 'text')
          }
          if (file?.width && file.height) setImageRatio(file.height > file.width ? '9:16' : '16:9')
        } }} />
  }
  if (standaloneCinema && !advancedVideo) {
    const unavailable = state.status === 'error' || state.status === 'unavailable'
      ? state.status === 'unavailable' && state.reason === 'CODEX_LOGIN_REQUIRED'
        ? 'É preciso entrar na conta do ChatGPT no computador de produção.'
        : 'Não foi possível conectar ao serviço de vídeo. Seu texto continua aqui.'
      : catalog.error || (isQuickDestination && quick.error) ? 'Não foi possível preparar o vídeo. Seu texto continua aqui.'
        : state.status === 'checking' ? 'Conectando…'
          : shot.profileId === 'h3_choreography_v1' ? 'Este gerador exige poses. Escolha outro gerador no modo avançado.' : undefined
    return <SimpleVideo key={destinationProject || 'gallery'} headingRef={headingRef} destination={destination}
      projectName={isQuickDestination ? undefined : projectList.data?.items.find(item => item.project.id === destination)?.project.name ?? 'seu projeto'}
      draft={draft} setDraft={text => setDrafts(current => ({ ...current, cinema: text }))} limit={REQUEST_LIMIT}
      shot={shot} change={separateVideo ? update => setSimpleTake(current => current && {
        ...current, draft: typeof update === 'function' ? update(current.draft) : update,
      }) : setShot}
      paused={separateVideo || !!camera || !!savedDirection || !!cinemaLook} catalog={catalog.data} unavailable={unavailable}
      retry={() => { retry(); catalog.reload(); quick.reload() }}
      canSend={!!canSend} submit={submitRequest} advanced={() => setAdvancedVideo(true)}
      chat={chat} turnMessage={turnMessage} continuing={!!continuingVideo} />
  }

  return (
    <aside className={`panel${standalone ? ' cinema-flow hf-studio-shell' : ''}`} id="create-panel" aria-labelledby="panel-title">
      <div className={standalone ? 'hf-studio-topbar' : 'hf-studio-header'}>
        <div className="hf-studio-titleblock">
          <h2 id="panel-title" ref={headingRef} tabIndex={-1}>
            {standalone ? (module === 'imago' ? 'Criar imagem · Imago' : 'Criar vídeo · Cinema') : 'Conversa com o Codex'}
          </h2>
          {standalone && <BackToSimple onClick={returnToSimple} disabled={!!continuation.busy} />}
        </div>
        {standalone && (
          <StudioModeBar
            activeStudio={module === 'imago' ? 'imago' : 'cinema'}
            projectId={destination}
            isQuickCollection={isQuickDestination}
            ingredientsOpen={ingredientsOpen}
            onToggleIngredients={() => setIngredientsOpen(open => !open)}
            referencesReady={!!destination}
          />
        )}
        {module !== 'sonus' && (
          <div className="workspace-actions">
            <button type="button" className="text-button" onClick={() => setDirect(!standalone)}>
              {standalone ? 'Conversar com o Codex' : module === 'cinema' ? 'Abrir criador de vídeo' : 'Abrir criador de imagem'}
            </button>
            {standaloneCinema && destination && (
              <button type="button" className="workspace-button cinema-results-jump" onClick={() => resultsHeading.current?.focus()}>
                Ver resultados
              </button>
            )}
            {!standaloneCinema && <a className="text-button" href="#avulsos">Galeria de criações</a>}
          </div>
        )}
      </div>

      {standalone && ingredientsOpen && destination && (
        <FlowIngredientsDrawer
          projectId={destination}
          isQuickCollection={isQuickDestination}
          onInsertMention={insertIngredientMention}
          onPickAsset={pickIngredientAsset}
        />
      )}

      {!standalone && <Transcript key={module} entries={chat.turns[module]} module={module} />}
      {module === 'sonus' && <a className="text-button" href="#sonus">Abrir estúdio Sonus</a>}

      <form className={`creation-form hf-prompt-dock${standalone ? ' hf-bottom-dock flow-prompt-capsule' : ''}`} onSubmit={event => { event.preventDefault(); submitRequest() }}>
          <div className="field hf-prompt-box">
            <div className="hf-prompt-label-row">
              <label htmlFor="creation-request">O que você quer pedir ao Codex?</label>
              <kbd className="hf-shortcut-hint" aria-hidden="true">Ctrl + Enter</kbd>
            </div>
            <textarea
              ref={promptField}
              id="creation-request"
              value={draft}
              onChange={(event) => setDrafts((current) => ({ ...current, [module]: event.target.value }))}
              placeholder={continuingVideo ? 'O que acontece depois do último quadro?' : mode?.example}
              maxLength={REQUEST_LIMIT}
              rows={4}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                  event.preventDefault()
                  event.currentTarget.form?.requestSubmit()
                }
              }}
            />
            {continuingVideo && <p className="panel-note hf-anchor-pill" role="status">
              Último quadro selecionado. Descreva a próxima cena e escolha o tipo de produção.
            </p>}
            {standaloneCinema && continued && shot.refs[0] === continued.anchor && (
              <p className="panel-note hf-anchor-pill" role="status">Quadro {continued.frame + 1} como âncora inicial. Descreva o que acontece a seguir.</p>
            )}
            {prompt.length > REQUEST_LIMIT && <p className="panel-note" role="status">Encurte o pedido para incluir as opções de direção.</p>}
          </div>
        <div className="hf-dock-controls-col flow-capsule-controls">
          {standaloneCinema && cameraMenuOpen && (
            <div className="flow-camera-popover" role="dialog" aria-label="Direção de câmera">
              <div className="flow-camera-popover-head">
                <div>
                  <strong>Direção de Câmera · Movimentos</strong>
                  <span>Passe o mouse para pré-visualizar o movimento físico da câmera</span>
                </div>
                <button type="button" className="sidebar-drawer-close" aria-label="Fechar movimentos de câmera" onClick={() => setCameraMenuOpen(false)}>✕</button>
              </div>
              <div className="flow-camera-popover-grid">
                {CAPSULE_CAMERA_PRESETS.map(preset => {
                  const active = activeCapsuleCamera.id === preset.id
                  const src = shot.refs[0] ? `/v1/assets/${shot.refs[0]}/thumbnail` : preset.thumb
                  return (
                    <button
                      key={preset.id}
                      type="button"
                      className={`flow-camera-popover-card${active ? ' active' : ''}`}
                      aria-pressed={active}
                      onClick={() => {
                        setCamera(preset.prompt === savedDirection ? undefined : preset.prompt)
                        setCameraMenuOpen(false)
                        promptField.current?.focus()
                      }}
                    >
                      <div className="flow-camera-popover-thumb">
                        <img src={src} alt="" className={preset.motion ? `camera-${preset.motion}` : undefined} loading="lazy" />
                        <span className="hf-showcase-tag">{preset.badge}</span>
                      </div>
                      <span className="flow-camera-popover-label">{preset.label}</span>
                    </button>
                  )
                })}
              </div>
            </div>
          )}
          {module === 'imago' && <fieldset className="generation-options hf-control-deck" disabled={!!chat.active}>
            <legend>Configuração da imagem</legend>
            <div className="hf-control-grid flow-capsule-pills">
              {standalone && <label className="field flow-pill-field"><span>Modo de imagem</span><select aria-label="Modo de imagem" value={imageMode} onChange={e => { setMaskId(''); setImageMode(e.target.value as ImageMode); if (e.target.value === 'expand' && expansionEngine) setImageEngine(expansionEngine.id) }}>
                <option value="text">Texto para imagem</option><option value="reference" disabled={!refSupport}>Foto por referência</option>
                <option value="expand" disabled={!expansionEngine}>Expandir bordas · Qwen</option>
                <option value="mask">Editar por máscara</option><option value="avatar" disabled={!refSupport}>Clonar avatar por referência</option><option value="person" disabled={!refSupport}>Recriar pessoa por referência</option>
              </select></label>}
              <label className="field flow-pill-field"><span>Orientação</span><select aria-label="Orientação" value={imageRatio} onChange={e => { setImageRatio(e.target.value as ImageProfile['aspectRatio']); setImageApproved(false) }}>
                <option value="16:9">Horizontal · 16:9</option><option value="9:16">Vertical · 9:16</option>
              </select></label>
              {standalone && destinationField}

            </div>
            <details className="cinema-options">
              <summary>Opções de imagem · {engines.find(item => item.id === chosenEngine)?.name ?? 'Gerador'} · {imageTier}</summary>
              <div className="cinema-options-fields">
              <label className="field flow-pill-field"><span>Gerador de imagem</span><select aria-label="Gerador de imagem" value={chosenEngine} onChange={e => { setImageEngine(e.target.value); setImageApproved(false); const engine = engines.find(item => item.id === e.target.value); if (!engine?.maxReferences) setImageMode('text'); else if (expanding && !engine.supportsExpansion) setImageMode('reference') }}>
                {engines.map(engine => <option key={engine.id} value={engine.id} disabled={!engine.available}>{engine.name}{engine.available ? '' : ' · indisponível'}</option>)}
              </select></label>
              <label className="field flow-pill-field"><span>{expanding ? 'Resolução do perfil' : 'Resolução de saída'}</span><select aria-label={expanding ? 'Resolução do perfil' : 'Resolução de saída'} value={imageTier} onChange={e => { setImageTier(e.target.value); setImageApproved(false) }}>
                {['720p', '1080p', '2K', '4K'].map(tier => {
                  const match = outputs.find(p => p.aspectRatio === imageRatio && (p.tier ?? '2K') === tier)
                  return <option key={tier} value={tier} disabled={!match}>{tier}{match ? ` · ${match.width} × ${match.height}` : ' · indisponível'}</option>
                })}
              </select></label>
              {standalone && (
                <label className="field flow-pill-field"><span>Perfil visual</span>
                  <select aria-label="Perfil visual" value={imageLook} onChange={e => setImageLook(e.target.value)}>
                    <option value="">Livre</option>
                    <option value="Tratamento fotorrealista, materiais e iluminação naturais.">Realismo</option>
                    <option value="Desenho animado em 2D, contornos definidos e cor plana.">Desenho</option>
                    <option value="Visual de videogame 3D, personagens e cenários estilizados em tempo real.">Videogame</option>
                    <option value="Luz suave de estúdio, fundo neutro e textura fotográfica.">Fotografia de estúdio</option>
                    <option value="Retrato editorial, luz lateral natural, textura de pele preservada.">Retrato editorial</option>
                    <option value="Plano cinematográfico, iluminação motivada e profundidade de campo seletiva.">Cinema</option>
                    <option value="Ilustração com contornos definidos e cores chapadas.">Ilustração</option>
                  </select>
                </label>
              )}
              </div>
            </details>
            {standalone && <>
              {imageMode !== 'text' && destination && <ReferencePicker key={destination} projectId={destination} label="Imagem de referência" value={reference} onChange={id => { setMaskId(''); setReference(id) }} />}
              {expanding && <fieldset className="hf-subfieldset"><legend>Margens em pixels</legend>
                <div className="expansion-margins">{(Object.keys(sides) as (keyof Margins)[]).map(side =>
                  <label className="field" key={side}>{sides[side]}<input type="number" min={0} max={2048} step={1}
                    value={Number.isNaN(margins[side]) ? '' : margins[side]} onChange={e => setMargins({ ...margins, [side]: e.target.valueAsNumber })} /></label>)}</div>
                {source.error && <button type="button" onClick={source.reload}>Recarregar dimensões do original</button>}
                {original && <p className="panel-note" role="status">{validExpansion
                  ? `Original ${original.width} × ${original.height} · Tela final ${width} × ${height} px`
                  : 'Informe margens de 0 a 2.048 px, com pelo menos uma borda positiva e até 40 megapixels no total.'}</p>}
              </fieldset>}
              {imageMode === 'mask' && reference && <Suspense fallback={<p role="status">Abrindo editor de máscara…</p>}><ImageMaskEditor key={destination + reference} sourceId={reference}
                initialMask={maskId || (reference === initialAsset ? initialMask : undefined)} onSaved={setMaskId} onDirty={setMaskDirty} /></Suspense>}
            </>}
            {imageMode === 'mask' && <p className="panel-note">A resolução do perfil se aplica à região gerada. A versão salva mantém as dimensões do original.</p>}
            {profile && imageMode !== 'mask' && !expanding && <p className="panel-note">{profile.resize === 'lanczos'
              ? `Geração em ${profile.nativeWidth} × ${profile.nativeHeight}. Saída em ${profile.width} × ${profile.height} com Lanczos.`
              : `Geração nativa em ${profile.width} × ${profile.height}.`}</p>}
            {!standalone && <label className="archive-filter"><input type="checkbox" disabled={!profile} checked={imageApproved} onChange={(event) => setImageApproved(event.target.checked)} /> Autorizar uma imagem local</label>}
            {!standalone && approveImage && <>
              <p className="panel-note">O render pode ocupar quase toda a VRAM disponível.</p>
              <label className="field">Projeto da imagem<select required value={projectId} onChange={(event) => setProjectId(event.target.value)} disabled={!projectList.data?.items.length}>
                <option value="">Selecione um projeto</option>
                {projectList.data?.items.map(({ project }) => <option key={project.id} value={project.id}>{project.name}</option>)}
              </select></label>
              {projectList.loading && <p className="panel-note">Carregando projetos…</p>}
              {projectList.error && <button type="button" className="text-button" onClick={projectList.reload}>Recarregar projetos</button>}
              {projectList.data?.items.length === 0 && <a className="text-button" href="#projetos">Criar projeto</a>}
            </>}
          </fieldset>}
          {wantsImage && !profile && <button type="button" className="text-button" onClick={() => setImageApproved(false)}>Retirar autorização de imagem</button>}
          {standaloneCinema && <fieldset className="generation-options hf-control-deck" disabled={!!chat.active || continuation.busy}>
            <legend>Configuração do vídeo</legend>
            {savedDirection && !fixed && !shot.cameraProfile && direction === savedDirection && <p className="panel-note hf-anchor-pill">O plano de câmera da cena está selecionado.</p>}
            {catalog.data && destination && <CinemaControls options={catalog.data} draft={shot} change={setShot} destination={destination}
              destinationField={destinationField}
              capsuleExtras={!fixed && !shot.cameraProfile ? (
                <button
                  type="button"
                  className={`flow-camera-trigger${cameraMenuOpen ? ' active' : ''}`}
                  aria-expanded={cameraMenuOpen}
                  onClick={() => setCameraMenuOpen(open => !open)}
                >
                  <span className="flow-camera-dot" aria-hidden="true">◎</span>
                  <span>Câmera: {activeCapsuleCamera.label}</span>
                </button>
              ) : undefined}
              savedZoom={compatiblePlan ? { ready: savedZoomReady } : undefined} fixedReady={guideReady} direction={<>
                <div className="hf-look-block">
                  <label className="field flow-pill-field"><span>Estilo do take</span>
                    <select aria-label="Estilo do take" value={cinemaLook} onChange={e => setCinemaLook(e.target.value)}>
                      <option value="">Livre</option>
                      <option value="Tratamento fotorrealista, materiais e iluminação naturais.">Realismo</option>
                      <option value="Desenho animado em 2D, contornos definidos e cor plana.">Desenho</option>
                      <option value="Visual de videogame 3D, personagens e cenários estilizados em tempo real.">Videogame</option>
                    </select>
                  </label>
                </div>
                {!fixed && !shot.cameraProfile && <CameraDirection reference={shot.refs[0]} value={direction}
                  onChange={value => setCamera(value === savedDirection ? undefined : value)} savedDirection={savedDirection}
                  guidedZoom={shot.mode === 'first' && !!catalog.data?.engines.find(e => e.profileId === shot.profileId)?.cameraProfiles?.center_zoom_125?.available} />}
                {(fixed || !!shot.cameraProfile) && savedDirection && <p className="panel-note">Este modo usa os quadros de referência para o enquadramento.</p>}
              </>} />}
            {catalog.loading && <p role="status">Consultando os motores de vídeo…</p>}
            {catalog.error && <button type="button" onClick={catalog.reload}>Recarregar motores de vídeo</button>}
          </fieldset>}
          {standalone && !standaloneCinema && <p className="panel-note">A geração usa a GPU local e salva {destinationProject && destinationProject !== quick.data?.collectionId ? 'no projeto selecionado' : 'na Galeria de criações'}.</p>}
          {standalone && quick.error && <button type="button" className="text-button" onClick={quick.reload}>Reconectar gerador</button>}
          {!standalone && cinemaProfile && <fieldset className="generation-options hf-control-deck" disabled={!!chat.active}>
            <label className="archive-filter"><input type="checkbox" checked={videoApproved} onChange={(event) => setVideoApproved(event.target.checked)} /> Autorizar vídeo e até uma nova tentativa local</label>
            {wantsVideo && <>
              <p className="panel-note">Câmera fixa com dois quadros do mesmo plano. O Cinema verifica movimento, luz e cor antes de liberar a prévia.</p>
              {'cinemaReady' in state && !state.cinemaReady && <p className="panel-note">O pedido pode aguardar o runtime H3 de vídeo.</p>}
              <CinemaGenerationFields value={cinema} onChange={setCinema} guideReady={guideReady} />
            </>}
          </fieldset>}
          {wantsVideo && !cinemaProfile && <button type="button" className="text-button" onClick={() => setVideoApproved(false)}>Retirar autorização de vídeo</button>}

          {!standalone && !wantsVideo && <AdvancedPreferences module={module} value={preferences[module]}
            onChange={(value) => setPreferences((current) => ({ ...current, [module]: value }))} />}
          {standaloneCinema && chat.turns.cinema.length > 0 && <details className="cinema-options"><summary>Conversa do pedido</summary>
            <Transcript entries={chat.turns.cinema} module="cinema" />
          </details>}
          {standaloneImago && chat.turns.imago.length > 0 && <details className="cinema-options"><summary>Conversa do pedido</summary>
            <Transcript entries={chat.turns.imago} module="imago" />
          </details>}
        </div>

        <div className="hf-dock-composer-col flow-capsule-composer">
          <div className="hf-dock-submit-row flow-capsule-footer">
            <div className="creation-status">
              <p className="panel-note" id="assistant-status" role="status">{statusMessage}</p>
              {module !== 'sonus' && !(standalone && module === 'cinema') && (state.status === 'available' || state.status === 'unavailable') && (
                <p className="panel-note" id="engine-status">{state.generationReady ? 'Geração de imagem local disponível em Imago.' : 'Motores de geração indisponíveis.'}</p>
              )}
              {state.status === 'available' && <p className="panel-note flow-quota-note" id="codex-usage">O envio usa a conta ChatGPT deste computador e pode consumir sua cota.</p>}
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
            <button type="submit" className="btn-primary hf-submit-cta" disabled={!canSend}
              aria-describedby={state.status === 'available' ? 'codex-usage' : 'assistant-status'}
              aria-keyshortcuts="Control+Enter Meta+Enter">{standalone ? (module === 'imago' ? 'Gerar imagem' : 'Gerar vídeo') : 'Enviar ao Codex'}</button>
          </div>
          {standaloneCinema && !catalog.data && destinationField}
        </div>
      </form>

      {standaloneCinema && destination ? (
        <CinemaResults key={destination} projectId={destination} latestJobId={latest?.jobId}
          catalog={catalog.data} profileId={shot.profileId} working={continuation.busy} pending={!!chat.active}
          error={continuation.error?.message} headingRef={resultsHeading} isQuickDestination={isQuickDestination}
          activeCamera={direction} onPickCameraPreset={preset => {
            setCamera(preset === savedDirection ? undefined : preset)
            promptField.current?.focus()
          }}
          onContinue={draft => void continueVideo(draft)} />
      ) : standaloneImago && destination ? (
        <ImagoResults
          key={destination}
          projectId={destination}
          latestJobId={latest?.jobId}
          activeLook={imageLook}
          onPickLook={value => {
            setImageLook(value)
            promptField.current?.focus()
          }}
        />
      ) : (
        latest?.jobId && <ActiveGeneration key={latest.jobId} jobId={latest.jobId} />
      )}
    </aside>
  )
}
