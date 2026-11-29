import { useEffect, useRef, useState } from 'react'

export function CinemaSequence({ clips, move, remove, scenebuilderHref }: {
  clips: string[]; move: (index: number, offset: -1 | 1) => void; remove: (id: string) => void; scenebuilderHref?: string
}) {
  const [playing, setPlaying] = useState<{ id: string; restart: boolean }>()
  const [message, setMessage] = useState<{ id: string; text: string }>()
  const player = useRef<HTMLVideoElement>(null)
  const request = playing && clips.includes(playing.id) ? playing : undefined
  const currentId = request?.id ?? clips[0]
  const currentIndex = clips.indexOf(currentId)

  useEffect(() => {
    const video = player.current
    if (!video || !request) return
    if (request.restart) video.currentTime = 0
    let active = true
    void video.play().catch(() => {
      if (active) setMessage({ id: request.id, text: 'Use o controle do player para iniciar este clipe.' })
    })
    return () => { active = false }
  }, [request])

  function play(id: string, restart = false) {
    setMessage(undefined)
    setPlaying({ id, restart })
  }

  function advance() {
    const next = clips[currentIndex + 1]
    if (next) play(next)
    else setMessage({ id: currentId, text: 'Fim da sequência.' })
  }

  return <section className="cinema-sequence" aria-labelledby="cinema-sequence-heading">
    <div className="cinema-sequence-header">
      <h4 id="cinema-sequence-heading">Prévia da sequência</h4>
      <div className="workspace-actions">
        {scenebuilderHref && <a className="workspace-button" href={scenebuilderHref}>Abrir Scenebuilder completo</a>}
        <button type="button" className="workspace-button" onClick={() => play(clips[0], true)}>Reproduzir sequência</button>
      </div>
    </div>
    <video ref={player} controls playsInline preload="none" aria-label="Player da sequência"
      src={`/v1/assets/${currentId}/preview`} poster={`/v1/assets/${currentId}/thumbnail`}
      onEnded={advance} onError={() => setMessage({ id: currentId, text: 'Este clipe está indisponível. Selecione outro ou remova-o da prévia.' })} />
    <p className="item-meta" role="status">Clipe {currentIndex + 1} de {clips.length}{message?.id === currentId && ` · ${message.text}`}</p>
    <ol className="cinema-sequence-list">
      {clips.map((id, index) => <li key={id}>
        <button type="button" className="workspace-button" aria-current={id === currentId ? 'step' : undefined}
          onClick={() => play(id, true)}><img src={`/v1/assets/${id}/thumbnail`} loading="lazy" alt="" />Clipe {index + 1}</button>
        <button type="button" className="workspace-button" aria-label={`Mover clipe ${index + 1} para cima`}
          disabled={index === 0} onClick={() => move(index, -1)}>↑</button>
        <button type="button" className="workspace-button" aria-label={`Mover clipe ${index + 1} para baixo`}
          disabled={index === clips.length - 1} onClick={() => move(index, 1)}>↓</button>
        <button type="button" className="text-button" aria-label={`Remover clipe ${index + 1} da sequência`}
          onClick={() => remove(id)}>Remover</button>
      </li>)}
    </ol>
  </section>
}
