import { useLayoutEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { useCodexConversation } from '../useCodexConversation'
import { apiRequest, uploadReference, useWorkspaceAction, useWorkspaceResource } from '../workspace/api'
import type { Asset } from '../workspace/types'
import { TERMINAL_JOBS } from '../workspace/generation'
import type { SonusPreset } from '../workspace/generation'
import { useGenerationJob } from '../workspace/useGenerationJob'
import './simple-video.css'

type ImageSettings = {
  kind: 'image'
  paused: boolean
  ratio: '16:9' | '9:16'
  changeRatio: (value: '16:9' | '9:16') => void
  reference: string
  choose: (image?: Asset) => void
  acceptsPhoto: boolean
}
type VoiceSettings = {
  kind: 'audio'
  presets: { id: SonusPreset; label: string }[]
  preset: SonusPreset
  choosePreset: (value: SonusPreset) => void
}
interface Props {
  settings: ImageSettings | VoiceSettings
  headingRef?: Ref<HTMLHeadingElement>
  destination: string
  projectName?: string
  text: string
  changeText: (value: string) => void
  limit: number
  chat: ReturnType<typeof useCodexConversation>
  canSend: boolean
  submit: () => void
  advanced: () => void
  issue?: string
  retry: () => void
}

export function SimpleRequest({ settings, headingRef, destination, projectName, text, changeText,
  limit, chat, canSend, submit, advanced, issue, retry }: Props) {
  const image = settings.kind === 'image'
  const label = image ? 'imagem' : 'narração'
  const module = image ? 'imago' : 'sonus'
  const last = chat.turns[module].at(-1)
  const turn = last?.requestedGeneration && last.projectId === destination ? last : undefined
  const result = useGenerationJob(turn?.jobId)
  const job = result.data
  const receipt = job?.status === 'COMPLETED' && job.mediaType === settings.kind && job.projectId === destination ? job.receipt : undefined
  const running = !!turn?.jobId && (!job || !TERMINAL_JOBS.has(job.status))
  const waiting = last?.status === 'unconfirmed'
  const busy = !!chat.active || running || waiting
  const referenceId = image ? settings.reference : ''
  const source = useWorkspaceResource<Asset>(referenceId ? '/v1/assets/' + referenceId : null)
  const upload = useWorkspaceAction()
  const cancel = useWorkspaceAction()
  const fileInput = useRef<HTMLInputElement>(null)
  const output = useRef<HTMLElement>(null)
  const [failed, setFailed] = useState(false)
  const [cancelling, setCancelling] = useState('')
  const validPhoto = !referenceId || (source.data?.projectId === destination && source.data.kind === 'image' && !source.data.archivedAt)
  const ready = !busy && !issue && !failed && !upload.busy && validPhoto && canSend && !!destination && !!text.trim() && text.length <= limit

  useLayoutEffect(() => {
    output.current?.scrollIntoView({ block: 'nearest' })
  }, [turn?.requestId, receipt?.artifactId, waiting])

  async function attach(file?: File) {
    if (!file || !image || !destination) return
    setFailed(false)
    if (!/\.(jpe?g|png|webp)$/i.test(file.name)) { setFailed(true); return }
    const photo = await upload.run([destination, file.name, file.lastModified, file.size].join('/'),
      id => uploadReference(destination, file, id))
    if (!fileInput.current) return
    if (photo) settings.choose(photo)
    else setFailed(true)
  }

  async function cancelJob(id: string) {
    if (await cancel.run(id, () => apiRequest('/v1/generations/' + id + '/cancel', { method: 'POST' }))) {
      setCancelling(id)
      result.reload()
    }
  }

  const fieldId = image ? 'creation-request' : 'spoken-text'
  const titleId = image ? 'panel-title' : 'narration-title'
  return <section className="simple-video" id={image ? 'create-panel' : 'voice-panel'} aria-labelledby={titleId}>
    <header>
      <h2 id={titleId} ref={headingRef} tabIndex={-1}>{image ? 'Criar imagem' : 'Texto para voz'}</h2>
      <button type="button" disabled={upload.busy || failed || busy} onClick={advanced}>Modo avançado</button>
    </header>
    {settings.kind === 'image' && settings.paused &&
      <p role="status">Os ajustes exclusivos do modo avançado estão guardados. Aqui, a foto serve apenas de referência.</p>}
    <form onSubmit={event => { event.preventDefault(); if (ready) submit() }}>
      <fieldset disabled={busy}>
        <label htmlFor={fieldId}>{image ? 'Como você imagina sua imagem?' : 'O que a voz deve dizer?'}</label>
        <textarea id={fieldId} rows={4} value={text} maxLength={limit}
          placeholder={image ? 'Exemplo: Uma casa de madeira à beira de um lago, ao amanhecer.' : 'Escreva ou cole aqui o texto que você quer ouvir.'}
          onChange={event => changeText(event.target.value)} />
        {image ? <>
          {referenceId && <div className="simple-photo">
            {validPhoto && source.data?.thumbnailUrl && <img src={source.data.thumbnailUrl} alt="Foto de referência" />}
            <span>{source.loading ? 'Abrindo foto…' : validPhoto ? source.data?.filename : 'Foto indisponível. Escolha outra.'}</span>
            <button type="button" disabled={upload.busy} onClick={() => { settings.choose(); setFailed(false) }}>Remover</button>
          </div>}
          <div className="simple-attach">
            <input ref={fileInput} type="file" hidden aria-label="Escolher foto" accept="image/jpeg,image/png,image/webp"
              disabled={!destination || upload.busy || !settings.acceptsPhoto}
              onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; void attach(file) }} />
            <button type="button" disabled={!destination || upload.busy || !settings.acceptsPhoto} onClick={() => fileInput.current?.click()}>
              {upload.busy ? 'Adicionando…' : referenceId ? 'Trocar foto' : 'Adicionar foto'}
            </button>
            <span>{settings.acceptsPhoto ? 'Opcional. A foto guia a aparência da nova imagem.' : 'Fotos de referência indisponíveis nesta configuração.'}</span>
          </div>
          {failed && <div className="simple-warning" role="alert">Não foi possível adicionar a foto. Tente outro JPG, PNG ou WebP.
            <button type="button" onClick={() => setFailed(false)}>Continuar sem a nova foto</button>
          </div>}
          <fieldset className="simple-choice" disabled={upload.busy}>
            <legend>Formato da imagem</legend>
            <button type="button" aria-pressed={settings.ratio === '16:9'} onClick={() => settings.changeRatio('16:9')}>Horizontal</button>
            <button type="button" aria-pressed={settings.ratio === '9:16'} onClick={() => settings.changeRatio('9:16')}>Vertical</button>
          </fieldset>
        </> : <>
          <p>{text.length} de {limit} caracteres · Português do Brasil</p>
          <fieldset className="simple-choice">
            <legend>Como a voz deve soar?</legend>
            {settings.presets.map(p => <button key={p.id} type="button" aria-pressed={settings.preset === p.id}
              onClick={() => settings.choosePreset(p.id)}>{p.label}</button>)}
          </fieldset>
        </>}
      </fieldset>
      {issue && !busy && <div role="status" className="simple-warning">{issue}
        <button type="button" onClick={retry}>Verificar de novo</button>
      </div>}
      <div className="simple-footer">
        <div>
          <p>A {label} ficará {projectName ? 'em ' + projectName : 'na Galeria'}.</p>
          <p>Gerar usa o computador de produção e pode consumir sua cota do ChatGPT.</p>
        </div>
        <button type="submit" className="simple-generate" disabled={!ready}>Gerar {label}</button>
      </div>
    </form>
    {(turn || waiting || chat.active) && <section className="simple-result" aria-label={'Sua ' + label} ref={output}>
      <p role="status">{waiting ? 'A conexão caiu. Consulte o pedido antes de enviar de novo.'
        : result.error ? 'Não foi possível consultar o resultado.'
        : receipt ? 'Sua ' + label + ' está pronta.'
        : job?.status === 'QUEUED' ? 'Seu pedido está na fila.'
        : job && !running ? (job.status === 'CANCELED' ? 'Criação cancelada.' : 'Não foi possível terminar. Confira a Galeria antes de repetir.')
        : running ? 'Preparando sua ' + label + '…'
        : chat.active ? 'Enviando seu pedido…' : turn?.status === 'canceled' ? 'Pedido cancelado.' : 'O pedido não foi confirmado. Confira a Galeria.'}</p>
      {waiting && <button type="button" disabled={!!chat.active} onClick={() => chat.recover(last)}>Consultar pedido</button>}
      {chat.active === module && turn && !turn.jobId && !waiting && <button type="button" disabled={chat.canceling}
        onClick={() => void chat.cancel(turn)}>Cancelar pedido</button>}
      {result.error && <button type="button" onClick={result.reload}>Verificar de novo</button>}
      {job && running && <>
        <progress aria-label="Progresso" value={job.progress > 0 ? job.progress : undefined} max={1} />
        {job.status !== 'VERIFYING' && <button type="button" disabled={cancel.busy || job.cancellationRequested || cancelling === job.jobId}
          onClick={() => void cancelJob(job.jobId)}>Cancelar criação</button>}
      </>}
      {(cancel.error || chat.cancelError) && <p role="alert">O cancelamento não foi confirmado.</p>}
      {receipt && (image ? <>
        <img src={receipt.previewUrl} alt="Imagem criada" />
        <a href={receipt.previewUrl} download="minha-imagem.png">Baixar imagem</a>
        <a className="simple-next" href={`#cinema/${destination}/${receipt.artifactId}`}>Animar esta imagem</a>
      </> : <>
        <audio controls src={receipt.previewUrl} aria-label="Ouvir narração" />
        <a href={receipt.previewUrl} download="narracao.wav">Baixar narração</a>
      </>)}
      {image && turn?.prompt && !busy && !text && <button type="button" onClick={() => changeText(turn.prompt)}>Usar o mesmo texto</button>}
    </section>}
  </section>
}
