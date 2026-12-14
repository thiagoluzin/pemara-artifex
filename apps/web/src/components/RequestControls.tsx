import { useRef } from 'react'
import type { Asset } from '../workspace/types'

export function Attachment({ file, remove, disabled, vertical }: {
  file?: Asset; remove: () => void; disabled: boolean; vertical: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  return <div className="simple-photo">
    {file?.thumbnailUrl && <button className="frame-photo" type="button" onClick={() => dialog.current?.showModal()}
      aria-label={'Ampliar ' + file.filename} style={{ aspectRatio: vertical ? '9/16' : '16/9' }}>
      <img src={file.thumbnailUrl} alt="" /></button>}
    <span title={file?.filename}>{file?.filename || 'Foto indisponível'}</span>
    <button type="button" disabled={disabled} onClick={remove}>Retirar do pedido</button>
    <dialog ref={dialog} className="photo-dialog" aria-label="Foto original">
      <button type="button" onClick={() => dialog.current?.close()}>Fechar</button>
      <p>Original · {file?.filename}</p>
      {file?.previewUrl && <img alt="Foto original" loading="lazy" src={file.previewUrl} />}
      <p>A moldura indica a orientação. O enquadramento final pode variar.</p>
    </dialog>
  </div>
}

export function RequestFooter({ ready, label, projectName, hint, video, seconds, busy }: {
  ready: boolean; label: string; projectName?: string; hint?: string; video?: boolean; seconds?: number; busy: boolean
}) {
  return <div className={'simple-footer' + (busy ? ' is-busy' : '')}>
    <div>
      <p>{projectName ? 'Destino · ' + projectName : 'Destino · Galeria de criações'}</p>
      {video && <p>Um trecho · {seconds ? seconds.toLocaleString('pt-BR', {maximumFractionDigits: 2}) + ' s' : 'duração não confirmada'}. Para mais tempo, junte trechos.</p>}
      <p id="simple-cost">Pode usar a cota do ChatGPT do estúdio. Consumo sem estimativa.</p>
      <p id="simple-hint" role="status">{!busy && hint}</p>
    </div>
    <button type="submit" className="simple-generate" disabled={!ready} aria-describedby="simple-cost simple-hint">Gerar {label}</button>
  </div>
}
