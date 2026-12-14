import { useLayoutEffect, useRef, useState } from 'react'
import type { Dispatch, Ref, SetStateAction } from 'react'
import { apiRequest, uploadReference, useWorkspaceAction, useWorkspaceResource } from '../workspace/api'
import type { Asset } from '../workspace/types'
import { TERMINAL_JOBS } from '../workspace/generation'
import { useGenerationJob } from '../workspace/useGenerationJob'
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

function Photo({ id, remove, disabled }: { id: string; remove: () => void; disabled: boolean }) {
  const image = useWorkspaceResource<Asset>('/v1/assets/' + id)
  return <div className="simple-photo">
    {image.data?.thumbnailUrl && <img src={image.data.thumbnailUrl} alt="" />}
    <span>{image.data?.filename ?? (image.error ? 'Prévia indisponível' : 'Abrindo foto…')}</span>
    <button type="button" disabled={disabled} onClick={remove}>Remover</button>
  </div>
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
  const cancel = useWorkspaceAction()
  const [cancelledId, setCancelledId] = useState('')
  const [photoError, setPhotoError] = useState('')
  const [dismissedError, setDismissedError] = useState(false)
  const attachmentError = !dismissedError && (photoError || upload.error?.message)
  const latest = chat.turns.cinema.at(-1)
  const turn = latest?.requestedGeneration && latest.projectId === destination ? latest : undefined
  const result = useGenerationJob(turn?.jobId)
  const job = result.data
  const running = !!turn?.jobId && (!job || !TERMINAL_JOBS.has(job.status))
  const receipt = job?.status === 'COMPLETED' ? job.receipt : undefined
  const waiting = latest?.status === 'unconfirmed'
  const busy = !!chat.active || running || waiting
  const requestId = turn?.requestId
  const hasVideo = !!receipt
  useLayoutEffect(() => {
    if (requestId || waiting) resultPanel.current?.scrollIntoView({ block: 'nearest' })
  }, [requestId, hasVideo, waiting])
  const modes = catalog?.engines.find(engine => engine.profileId === shot.profileId)?.modes
  const counts = modes?.reference?.referenceCounts ?? []
  const canAdd = !shot.refs.length || (shot.mode === 'reference' && counts.includes(shot.refs.length + 1))
  const supportsRole = modes?.[shot.mode]?.available && (shot.mode !== 'reference' || counts.includes(shot.refs.length))
  const problem = unavailable || (!catalog || !destination ? 'Preparando o criador de vídeo…'
    : !catalog.workerReady ? 'A criação de vídeos está indisponível agora. Seu pedido continua aqui.'
    : !supportsRole ? (shot.mode === 'reference' ? 'Não é possível usar essas referências agora. Tente outra opção.'
      : shot.mode === 'first' ? 'Não é possível animar esta foto agora. Tente usá-la como referência.'
        : 'A criação por texto está indisponível agora.')
    : '')
  const hint = !draft.trim() ? 'Escreva o que deve acontecer no vídeo.' : !shot.contentKind ? 'Escolha a aparência do vídeo.' : ''

  async function attach(file?: File) {
    if (!file || !destination || !canAdd) return
    setDismissedError(false)
    setPhotoError('')
    if (!/\.(png|jpe?g|webp)$/i.test(file.name)) {
      setPhotoError('Escolha uma foto em JPG, PNG ou WebP.')
      return
    }
    const image = await upload.run([destination, file.name, file.size, file.lastModified].join('/'),
      requestId => uploadReference(destination, file, requestId))
    if (!fileInput.current) return
    if (!image) {
      setPhotoError('A foto não foi adicionada. Tente novamente ou escolha outro arquivo.')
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

  async function cancelVideo(id: string) {
    const response = await cancel.run(id, () => apiRequest('/v1/generations/' + id + '/cancel', { method: 'POST' }))
    if (response) { setCancelledId(id); result.reload() }
  }

  const ready = canSend && !busy && !upload.busy && !problem && !attachmentError
  return <section id="create-panel" className="simple-video" aria-labelledby="panel-title">
    <header>
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>{continuing ? 'Continuar vídeo' : 'Criar vídeo'}</h2>
      <button type="button" disabled={upload.busy || !!attachmentError} onClick={advanced}>Modo avançado</button>
    </header>
    {paused && <p role="status">Os ajustes exclusivos do modo avançado estão guardados. Aqui, use o texto e as fotos que aparecem abaixo.</p>}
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
          {shot.refs.map(id => <Photo key={id} id={id} disabled={upload.busy} remove={() => remove(id)} />)}
          <input hidden type="file" ref={fileInput} aria-label="Escolher foto" accept="image/png,image/jpeg,image/webp"
            disabled={upload.busy || !canAdd || !destination} onChange={event => {
              const file = event.target.files?.[0]
              event.target.value = ''
              void attach(file)
            }} />
          {shot.refs.length === 1 && <fieldset className="simple-choice" disabled={upload.busy}>
            <legend>Como usar a foto?</legend>
            <button type="button" aria-pressed={shot.mode === 'first'} onClick={() => change({ ...shot, mode: 'first' })}>Começar com esta foto</button>
            <button type="button" aria-pressed={shot.mode === 'reference'} onClick={() => change({ ...shot, mode: 'reference' })}>Usar como referência</button>
          </fieldset>}
          {shot.mode === 'reference' && <p>As fotos guiam a aparência do vídeo. A cena pode começar de outro ângulo.</p>}
          {canAdd && <div className="simple-attach">
            <button type="button" disabled={upload.busy || !destination} onClick={() => fileInput.current?.click()}>
              <span aria-hidden="true">＋</span> {upload.busy ? 'Adicionando…' : shot.refs.length ? 'Adicionar outra referência' : 'Adicionar foto'}
            </button>
            {!shot.refs.length && <span>Opcional. Anime a foto ou use como referência.</span>}
          </div>}
          {attachmentError && <div className="simple-warning" role="alert">{attachmentError}
            <button type="button" onClick={() => setDismissedError(true)}>Continuar sem essa foto</button>
          </div>}
        </div>
        <div className="simple-settings">
          <fieldset className="simple-choice">
            <legend>Que aparência você quer?</legend>
            {looks.map(([value, label]) => <button type="button" key={value} aria-pressed={shot.contentKind === value}
              onClick={() => change({ ...shot, contentKind: value })}>{label}</button>)}
          </fieldset>
          <fieldset className="simple-choice" disabled={upload.busy}>
            <legend>Formato do vídeo</legend>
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
      <div className="simple-footer">
        <div>
          <p>{projectName ? 'O vídeo ficará em ' + projectName + '.' : 'O vídeo ficará na Galeria.'}</p>
          <p id="simple-cost">Gerar usa o computador de produção e pode consumir sua cota do ChatGPT.</p>
        </div>
        <button type="submit" className="simple-generate" disabled={!ready} aria-describedby="simple-cost simple-hint">Gerar vídeo</button>
      </div>
      <p id="simple-hint" role="status">{!busy && !problem && !attachmentError && (!turn || draft.trim()) && hint}</p>
    </form>
    {(turn || waiting || chat.active) && <section className="simple-result" aria-label="Seu vídeo" ref={resultPanel}>
      <p role="status">{job ? (running && (job.cancellationRequested || cancelledId === job.jobId) ? 'Cancelamento solicitado…'
        : progressText[job.status] ?? 'Consultando seu vídeo…')
        : turn?.jobId ? 'Consultando seu vídeo…' : waiting ? 'A conexão caiu. Confira se o pedido foi recebido antes de tentar de novo.'
          : chat.active ? 'Enviando seu pedido…' : turnMessage}</p>
      {waiting && <button type="button" disabled={!!chat.active} onClick={() => chat.recover(latest)}>Consultar pedido</button>}
      {chat.active === 'cinema' && turn && !turn.jobId && !waiting &&
        <button type="button" disabled={chat.canceling} onClick={() => void chat.cancel(turn)}>Cancelar pedido</button>}
      {chat.cancelError && <p role="alert">Não foi possível confirmar o cancelamento.</p>}
      {result.error && <p role="alert">Não foi possível consultar o vídeo. <button type="button" onClick={result.reload}>Verificar de novo</button></p>}
      {job && running && <>
        <progress aria-label="Progresso do vídeo" value={job.progress > 0 ? job.progress : undefined} max={1} />
        {job.status !== 'VERIFYING' && <button type="button" disabled={cancel.busy || job.cancellationRequested || cancelledId === job.jobId}
          onClick={() => void cancelVideo(job.jobId)}>Cancelar criação</button>}
        {cancel.error && <p role="alert">{cancel.error.message}</p>}
      </>}
      {job?.error && <p role="alert">{job.error.message}</p>}
      {receipt && <>
        <video controls playsInline aria-label="Seu vídeo pronto" src={receipt.previewUrl} poster={receipt.thumbnailUrl ?? undefined} />
        <a href={receipt.previewUrl} download="meu-video.mp4">Baixar vídeo</a>
      </>}
      {turn?.prompt && !busy && <button type="button" disabled={!!draft && draft !== turn.prompt} onClick={() => {
        setDraft(turn.prompt)
        prompt.current?.focus()
      }}>Usar o mesmo texto</button>}
    </section>}
  </section>
}
