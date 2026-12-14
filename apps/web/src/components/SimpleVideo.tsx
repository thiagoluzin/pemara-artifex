import { useRequestStatus } from './useRequestStatus'
import { photoError as validatePhoto } from './photoError'
import { ContinueVideo } from '../workspace/ContinueVideo'
import { Attachment, RequestFooter } from './RequestControls'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Dispatch, Ref, SetStateAction } from 'react'
import { apiRequest, uploadReference, useWorkspaceAction } from '../workspace/api'
import type { Asset } from '../workspace/types'
import type { useCodexConversation } from '../useCodexConversation'
import type { CinemaOptions, ShotDraft } from './CinemaControls'
import './simple-video.css'

const looks = [
  ['live_action', 'Filmagem real'],
  ['animation', 'Animação'],
  ['mixed', 'Misturar os dois'],
] as const

const progressText: Record<string, string> = {
  QUEUED: 'Seu vídeo está na fila.',
  WAITING_FOR_RESOURCES: 'Aguardando a vez de criar seu vídeo.',
  RUNNING: 'Criando seu vídeo…',
  VERIFYING: 'Conferindo o vídeo…',
  FAILED: 'Não foi possível terminar o vídeo.',
  INTERRUPTED: 'A criação foi interrompida.',
  CANCELED: 'Criação cancelada.',
  COMPLETED: 'Seu vídeo está pronto.',
}

function useVerifiedPhotos(ids: string[], destination: string) {
  const [photos, setPhotos] = useState<Asset[]>([])
  const key = ids.join('/')
  const cache = useRef(new Map<string, Asset>())
  useEffect(() => {
    let active = true
    const requested = key ? key.split('/') : []
    for (const [id, item] of cache.current) {
      if (!requested.includes(id) || item.projectId !== destination) cache.current.delete(id)
    }
    if (key && destination) {
      const missing = requested.filter(id => !cache.current.has(id))
      void Promise.all(missing.map(id => apiRequest<Asset>('/v1/assets/' + id).catch(() => null)))
        .then(results => {
          if (!active) return
          for (const item of results) {
            if (item && item.projectId === destination && item.kind === 'image' && !item.archivedAt) cache.current.set(item.id, item)
          }
          setPhotos([...cache.current.values()])
        })
    }
    return () => { active = false }
  }, [key, destination])
  return photos.filter(item => item.projectId === destination)
}

interface SimpleVideoProps {
  headingRef: Ref<HTMLHeadingElement>
  destination: string
  projectName?: string
  draft: string
  setDraft: (text: string) => void
  limit: number
  shot: ShotDraft
  change: Dispatch<SetStateAction<ShotDraft>>
  catalog?: CinemaOptions
  unavailable?: string
  retry: () => void
  canSend: boolean
  submit: () => void
  advanced: () => void
  chat: ReturnType<typeof useCodexConversation>
  turnMessage?: string
  continuing: boolean
  paused: boolean
}

export function SimpleVideo({ headingRef, destination, projectName, draft, setDraft, limit, shot, change,
  catalog, unavailable, retry, canSend, submit, advanced, chat, turnMessage, continuing, paused }: SimpleVideoProps) {
  const fileInput = useRef<HTMLInputElement>(null)
  const prompt = useRef<HTMLTextAreaElement>(null)
  const upload = useWorkspaceAction()
  const resultPanel = useRef<HTMLElement>(null)
  const [photoError, setPhotoError] = useState('')
  const [dismissedError, setDismissedError] = useState(false)
  const attachmentError = !dismissedError && (photoError || upload.error?.message)
  const { last, turn, result, job, running, waiting, busy, cancel, cancelling, cancelJob } =
    useRequestStatus(chat, 'cinema', destination)
  const receipt = job?.status === 'COMPLETED' ? job.receipt : undefined
  const requestId = turn?.requestId
  const hasVideo = !!receipt
  useLayoutEffect(() => {
    if (requestId || waiting) resultPanel.current?.scrollIntoView({ block: 'nearest' })
  }, [requestId, hasVideo, waiting])
  const engine = catalog?.engines.find(engine => engine.profileId === shot.profileId)
  const modes = engine?.modes
  const seconds = engine?.frames && engine.fps ? engine.frames / engine.fps : undefined
  const counts = modes?.reference?.referenceCounts ?? []
  const canAdd = !shot.refs.length || counts.includes(shot.refs.length + 1)
  const supportsRole = modes?.[shot.mode]?.available && (shot.mode !== 'reference' || counts.includes(shot.refs.length))
  const problem = unavailable || (!catalog || !destination ? 'Preparando o criador de vídeo…'
    : !catalog.workerReady ? 'A criação de vídeos está indisponível agora. Seu pedido continua aqui.'
    : !supportsRole ? (shot.mode === 'reference' ? 'Não é possível usar essas referências agora. Tente outra opção.'
      : shot.mode === 'first' ? 'Não é possível animar esta foto agora. Tente usá-la como referência.'
        : 'A criação por texto está indisponível agora.')
    : '')
  const hint = !draft.trim() ? 'Escreva o que deve acontecer no vídeo.' : !shot.contentKind ? 'Escolha a aparência do vídeo acima.' : ''

  async function attach(file?: File) {
    if (!file || !destination || !canAdd) return
    setDismissedError(false)
    setPhotoError('')
    const problem = validatePhoto(file)
    if (problem) {
      setPhotoError(problem)
      return
    }
    const image = await upload.run([destination, file.name, file.size, file.lastModified].join('/'),
      requestId => uploadReference(destination, file, requestId))
    if (!fileInput.current) return
    if (!image) {
      setPhotoError('A foto não foi adicionada. Confira o formato e a conexão.')
      return
    }
    if (shot.refs.includes(image.id)) {
      setPhotoError('Esta foto já está no pedido. Escolha outra.')
      return
    }
    change(current => ({
      ...current,
      mode: current.refs.length || (!modes?.first?.available && counts.includes(1)) ? 'reference' : 'first',
      refs: [...current.refs, image.id],
      orientation: current.refs.length || !image.height || !image.width ? current.orientation
        : image.height > image.width ? 'portrait' : 'landscape',
    }))
  }

  function remove(id: string) {
    setDismissedError(true)
    setPhotoError('')
    change(current => {
      const refs = current.refs.filter(value => value !== id)
      return { ...current, refs, mode: refs.length ? 'reference' : 'text' }
    })
  }



  const photos = useVerifiedPhotos(shot.refs, destination)
  const verified = shot.refs.every(id => photos.some(photo => photo.id === id))
  const ready = verified && canSend && !busy && !upload.busy && !problem && !attachmentError
  return <section id="create-panel" className="simple-video" aria-labelledby="panel-title">
    <header>
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>{continuing ? 'Continuar vídeo' : 'Criar vídeo'}</h2>
      <button type="button" disabled={upload.busy || !!attachmentError} onClick={advanced}>Modo avançado</button>
    </header>
    {paused && <p role="status">Os ajustes exclusivos do modo avançado estão guardados. Aqui, use o texto e as fotos que aparecem abaixo.</p>}
    {continuing && <p className="continuation-tip">Você vai criar um novo trecho a partir deste quadro. Seu vídeo original fica separado até você juntar os dois.</p>}
    <form onSubmit={event => { event.preventDefault(); if (ready) submit() }}>
      <fieldset disabled={busy}>
        <label htmlFor="creation-request">{continuing ? 'O que acontece a seguir?' : 'Como você imagina seu vídeo?'}</label>
        <textarea ref={prompt} id="creation-request" rows={3} maxLength={limit} value={draft}
          placeholder={continuing ? 'O que acontece depois do último quadro?' : 'Exemplo: Meu cachorro corre na praia e pula uma onda.'}
          onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }
          }} />
        <div className="simple-photos">
          {shot.refs.map(id => <Attachment key={id} file={photos.find(item => item.id === id)} vertical={shot.orientation === 'portrait'} disabled={upload.busy} remove={() => remove(id)} />)}
          <input hidden type="file" ref={fileInput} aria-label="Escolher foto" accept="image/png,image/jpeg,image/webp"
            disabled={upload.busy || !canAdd || !destination} onChange={event => {
              const file = event.target.files?.[0]
              event.target.value = ''
              void attach(file)
            }} />
          {canAdd && <div className="simple-attach">
            <button type="button" disabled={upload.busy || !destination} onClick={() => {
              if (shot.mode === 'first' && shot.refs.length && !window.confirm('Com duas fotos, ambas guiam a aparência. O vídeo poderá começar em outro enquadramento. Escolher a segunda foto?')) return
              fileInput.current?.click()
            }}>
              <span aria-hidden="true">＋</span> {upload.busy ? 'Adicionando…' : shot.refs.length ? 'Adicionar outra referência' : 'Adicionar foto'}
            </button>
            {!shot.refs.length && <span>Opcional. Anime a foto ou use como referência.</span>}
          </div>}
          {shot.refs.length === 1 && <fieldset className="simple-choice" disabled={upload.busy}>
            <legend>Como usar a foto?</legend>
            <button type="button" aria-pressed={shot.mode === 'first'} onClick={() => change({ ...shot, mode: 'first' })}>Começar com esta foto</button>
            <button type="button" aria-pressed={shot.mode === 'reference'} onClick={() => change({ ...shot, mode: 'reference' })}>Usar como referência</button>
          </fieldset>}
          {shot.mode === 'reference' && <p>As fotos guiam a aparência do vídeo. A cena pode começar de outro ângulo.</p>}
          {shot.refs.length > 0 && <p>As fotos ficam guardadas mesmo se forem retiradas do pedido. A moldura indica a orientação.
            {!canAdd && ' Limite de fotos atingido nesta configuração.'}</p>}
          {attachmentError && <div className="simple-warning" role="alert">{attachmentError} {upload.error?.message}
            <button type="button" onClick={() => setDismissedError(true)}>Continuar sem essa foto</button>
          </div>}
        </div>
        <div className="simple-settings">
          <fieldset className="simple-choice">
            <legend>Que aparência você quer?</legend>
            {!shot.contentKind && <small className="required-choice">Escolha uma opção para gerar.</small>}
            {looks.map(([value, label]) => <button type="button" key={value} aria-pressed={shot.contentKind === value}
              onClick={() => change({ ...shot, contentKind: value })}>{label}</button>)}
          </fieldset>
          <fieldset className="simple-choice" disabled={upload.busy}>
            <legend>Formato do vídeo</legend><small className="format-caption">Deitado para TV ou em pé para celular</small>
            <button type="button" aria-pressed={shot.orientation === 'landscape'} onClick={() => change({ ...shot, orientation: 'landscape' })}>
              <span className="simple-wide" aria-hidden="true" />Horizontal</button>
            <button type="button" aria-pressed={shot.orientation === 'portrait'} onClick={() => change({ ...shot, orientation: 'portrait' })}>
              <span className="simple-tall" aria-hidden="true" />Vertical</button>
          </fieldset>
        </div>
      </fieldset>
      {problem && !busy && <div role="status" className="simple-warning">{problem}
        {(unavailable || catalog) && <button type="button" onClick={retry}>Tentar de novo</button>}
      </div>}
      <RequestFooter video seconds={seconds} ready={ready} label="vídeo" projectName={projectName} busy={busy}
        hint={attachmentError || problem || (!verified ? 'Confira as fotos antes de gerar. Retire as que não abrirem.' : hint)} />
    </form>
    {(turn || waiting || chat.active) && <section className="simple-result" aria-label="Seu vídeo" ref={resultPanel}>
      <p role="status">{job ? (running && (job.cancellationRequested || cancelling === job.jobId) ? 'Cancelamento solicitado…'
        : progressText[job.status] ?? 'Consultando seu vídeo…')
        : turn?.jobId ? 'Consultando seu vídeo…' : waiting ? 'A conexão caiu. Confira se o pedido foi recebido antes de tentar de novo.'
          : chat.active ? 'Enviando seu pedido…' : turnMessage}</p>
      {waiting && last && <button type="button" disabled={!!chat.active} onClick={() => chat.recover(last)}>Consultar pedido</button>}
      {chat.active === 'cinema' && turn && !turn.jobId && !waiting &&
        <button type="button" disabled={chat.canceling} onClick={() => void chat.cancel(turn)}>Cancelar pedido</button>}
      {chat.cancelError && <p role="alert">Não foi possível confirmar o cancelamento.</p>}
      {result.error && <p role="alert">Não foi possível consultar o vídeo. <button type="button" onClick={result.reload}>Verificar de novo</button></p>}
      {job && running && <>
        <progress aria-label="Progresso do vídeo" value={job.progress > 0 ? job.progress : undefined} max={1} />
        {job.status !== 'VERIFYING' && <button type="button" disabled={cancel.busy || job.cancellationRequested || cancelling === job.jobId}
          onClick={() => void cancelJob(job.jobId)}>Cancelar criação</button>}
        {cancel.error && <p role="alert">{cancel.error.message}</p>}
      </>}
      {job?.error && <p role="alert">{job.error.message}</p>}
      {receipt && <>
        <video controls playsInline aria-label="Seu vídeo pronto" src={receipt.previewUrl} poster={receipt.thumbnailUrl ?? undefined} />
        <a href={receipt.previewUrl} download="meu-video.mp4">Baixar vídeo</a>
        {receipt.artifactId && <>
          <ContinueVideo videoId={receipt.artifactId} projectId={destination} />
          <a className="simple-next" href={'#flow/' + destination + '/' + receipt.artifactId}>Juntar com outro vídeo</a>
        </>}
        <a className="simple-next" href="#biblioteca">Minhas criações</a>
      </>}
      {turn?.prompt && !busy && <button type="button" disabled={!!draft && draft !== turn.prompt} onClick={() => {
        setDraft(turn.prompt)
        prompt.current?.focus()
      }}>Usar o mesmo texto</button>}
    </section>}
  </section>
}
