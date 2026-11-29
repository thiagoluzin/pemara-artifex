import { useEffect, useRef } from 'react'

export interface LightboxItem {
  kind: 'video' | 'image'
  title: string
  previewUrl: string
  posterUrl?: string
  engineLabel?: string
  width?: number
  height?: number
  fps?: number
  durationSeconds?: number
  seed?: number | null
  sha256?: string
  downloadName: string
  animateHref?: string
  referenceHref?: string
  onContinueLastFrame?: () => void
  continueDisabled?: boolean
}

export function MediaLightbox({ item, onClose }: { item: LightboxItem | null; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    if (item) {
      if (!element.open) element.showModal()
    } else if (element.open) {
      element.close()
    }
  }, [item])

  return (
    <dialog
      ref={dialog}
      className="hf-lightbox"
      aria-label="Inspecionar mídia"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      {item && (
        <div className="hf-lightbox-shell">
          <header className="hf-lightbox-header">
            <div>
              <h2>{item.title}</h2>
              {item.engineLabel && <p className="item-meta">{item.engineLabel}</p>}
            </div>
            <button type="button" className="workspace-button" onClick={onClose}>
              Fechar prévia
            </button>
          </header>

          <div className="hf-lightbox-stage">
            {item.kind === 'video' ? (
              <video
                src={item.previewUrl}
                poster={item.posterUrl}
                controls
                playsInline
                autoPlay
                aria-label={item.title}
              />
            ) : (
              <img src={item.previewUrl} alt={item.title} />
            )}
          </div>

          <footer className="hf-lightbox-footer">
            <dl className="hf-lightbox-meta">
              {item.width && item.height && (
                <div><dt>Resolução</dt><dd>{item.width} × {item.height}</dd></div>
              )}
              {item.fps && (
                <div><dt>FPS</dt><dd>{item.fps} fps</dd></div>
              )}
              {item.durationSeconds !== undefined && (
                <div><dt>Duração</dt><dd>{item.durationSeconds.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} s</dd></div>
              )}
              {item.seed !== null && item.seed !== undefined && (
                <div><dt>Seed</dt><dd>{item.seed}</dd></div>
              )}
              {item.sha256 && (
                <div><dt>SHA-256</dt><dd><code title={item.sha256}>{item.sha256.slice(0, 16)}…</code></dd></div>
              )}
            </dl>

            <div className="workspace-actions">
              {item.onContinueLastFrame && (
                <button
                  type="button"
                  className="workspace-button hf-action-accent"
                  disabled={item.continueDisabled}
                  onClick={() => {
                    item.onContinueLastFrame?.()
                    onClose()
                  }}
                >
                  Continuar do último quadro
                </button>
              )}
              {item.animateHref && (
                <a className="workspace-button hf-action-accent" href={item.animateHref} onClick={onClose}>
                  Animar no Cinema
                </a>
              )}
              {item.referenceHref && (
                <a className="workspace-button" href={item.referenceHref} onClick={onClose}>
                  Usar como referência
                </a>
              )}
              <a className="workspace-button" href={item.previewUrl} download={item.downloadName}>
                Baixar arquivo
              </a>
            </div>
          </footer>
        </div>
      )}
    </dialog>
  )
}
