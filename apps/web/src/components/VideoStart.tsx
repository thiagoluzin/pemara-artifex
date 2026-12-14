import { useRef, useState } from 'react'
import { uploadReference, useWorkspaceAction } from '../workspace/api'
import type { Asset } from '../workspace/types'
import coast from '../assets/demo/jardim-de-pedra.webp'
import { IconImage, IconClapper } from './icons'
import { photoError } from './photoError'

interface Props {
  draft: string; setDraft: (text: string) => void; start: () => void
  destination: string; photos: number; attach: (file: Asset) => void; stored: boolean
}
export function VideoStart({ draft, setDraft, start, destination, photos, attach, stored }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const text = useRef<HTMLTextAreaElement>(null)
  const upload = useWorkspaceAction()
  const [error, setError] = useState('')
  const example = 'O farol acende ao pôr do sol. As ondas batem nas pedras e a câmera se aproxima devagar.'
  async function choose(file?: File) {
    if (!file || !destination) return
    const problem = photoError(file)
    setError(problem)
    if (problem) return
    const asset = await upload.run([destination, file.name, file.size, file.lastModified].join('/'),
      id => uploadReference(destination, file, id))
    if (!asset || !input.current || !input.current.isConnected) return
    attach(asset)
    start()
  }
  return <div className="start-video">
    <div className="start-editor">
      <label htmlFor="idea">Descreva seu vídeo</label>
      <textarea id="idea" ref={text} rows={3} maxLength={24000} value={draft} placeholder="Ex. Quero que as pessoas da foto sorriam e acenem para a câmera."
        onChange={event => setDraft(event.target.value)} />
      <input type="file" hidden aria-label="Anexar foto ao vídeo" ref={input} accept="image/jpeg,image/png,image/webp"
        onChange={event => { void choose(event.target.files?.[0]); event.target.value = '' }} />
      <div className="start-actions">
        <button className="workspace-button" type="button" disabled={upload.busy || !destination}
          onClick={() => photos ? start() : input.current?.click()}><IconImage />{upload.busy ? 'Adicionando…' : photos ? 'Ver fotos (' + photos + ')' : 'Adicionar foto'}</button>
        <button className="btn-primary" type="button" disabled={upload.busy} onClick={start}><IconClapper />Criar vídeo <span aria-hidden="true">→</span></button>
      </div>
      {(error || upload.error) && <p role="alert">{error || upload.error?.message}</p>}
      <p className="start-note">{!stored ? 'O navegador não pode guardar o rascunho.' : draft || photos ? 'Rascunho neste navegador, durante a sessão.' : 'A foto é opcional e será guardada na Galeria.'} Você confirma a geração na próxima tela.</p>
    </div>
    <aside className="start-example">
      <img alt="Farol de frente para o mar ao pôr do sol" src={coast} />
      <div><strong>Exemplo de pedido</strong><p>{example}</p>
      <button className="text-button" type="button" onClick={() => {
        if (draft.trim() && draft !== example && !window.confirm('Substituir o texto atual pelo exemplo?')) return
        setDraft(example)
        text.current?.focus()
      }}>Usar este texto</button></div>
    </aside>
  </div>
}
