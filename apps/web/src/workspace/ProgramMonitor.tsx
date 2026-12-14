import { useEffect, useMemo, useRef, useState } from 'react'
import { extractVideoFrame, useWorkspaceAction } from './api'
import { endFrame, formatTime } from './timelineTypes'
import type { Clip, Timeline } from './timelineTypes'
import { Feedback } from './Shared'

interface Props {
  timeline: Timeline
  projectId: string
  playheadFrame: number
  onSeekFrame: (frame: number) => void
  focusClip?: string
}

// One transport clock for cuts, gaps, stills and independent audio tracks.
// Playback never writes the editing selection.
export function ProgramMonitor({ timeline, projectId, playheadFrame, onSeekFrame, focusClip }: Props) {
  const { fps, clips, durationFrames: end } = timeline
  const [playing, setPlaying] = useState(false)
  const [problem, setProblem] = useState('')
  const action = useWorkspaceAction()
  const viewport = useRef<HTMLDivElement>(null)
  const clock = useRef({ time: 0, frame: 0 })
  const previous = useRef(focusClip)
  const context = useRef<AudioContext>()
  const gains = useRef(new WeakMap<HTMLMediaElement, GainNode>())
  const assets = useMemo(() => new Map(timeline.assets.map(item => [item.id, item])), [timeline.assets])
  const visuals = useMemo(() => {
    const tracks = new Set(timeline.tracks.filter(track => track.kind === 'video').map(track => track.id))
    return clips.filter(clip => tracks.has(clip.trackId)).sort((a,b) => a.startFrame - b.startFrame)
  }, [clips, timeline.tracks])
  const frame = Math.max(0, Math.min(end, playheadFrame))
  const cursor = frame === end ? Math.max(0, end - 1) : frame
  const active = (clip: Clip) => clip.startFrame <= cursor && cursor < endFrame(clip)
  const current = visuals.find(active)
  const next = visuals.find(item => item.startFrame > frame)
  const last = [...visuals].reverse().find(clip => assets.get(clip.assetId)?.kind === 'video')
  const media = current && assets.get(current.assetId)

  function seek(position: number) {
    clock.current = { time: performance.now(), frame: position }
    onSeekFrame(position)
  }
  function play() {
    setProblem('')
    if (window.AudioContext) {
      context.current ??= new AudioContext()
      void context.current.resume().catch(() => setProblem('Não foi possível ativar o som. Verifique as permissões do navegador.'))
    }
    seek(frame >= end ? 0 : frame)
    setPlaying(true)
  }
  useEffect(() => () => {
    void context.current?.close()
    context.current = undefined
  }, [])
  useEffect(() => {
    if (previous.current === focusClip) return
    previous.current = focusClip
    const clip = clips.find(c => c.id === focusClip)
    if (clip) { setPlaying(false); onSeekFrame(clip.startFrame) }
  }, [focusClip, clips, onSeekFrame])
  useEffect(() => {
    if (!playing) return
    let animation = 0
    function tick(now: number) {
      const start = clock.current
      const position = start.frame + Math.floor(Math.max(0, now - start.time) * fps / 1000)
      onSeekFrame(Math.min(position, end))
      if (position >= end) setPlaying(false)
      else animation = requestAnimationFrame(tick)
    }
    animation = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(animation)
  }, [playing, fps, end, onSeekFrame])
  useEffect(() => {
    const elements = viewport.current?.querySelectorAll<HTMLMediaElement>('audio,video')
    elements?.forEach(el => {
      const clip = clips.find(c => c.id === el.dataset.clip)
      if (!clip) return
      const target = (cursor - clip.startFrame + clip.sourceInFrame) / fps
      // A paused scrub can supersede an in-flight seek. No later tick will correct it.
      if ((!playing || !el.seeking) && Math.abs(el.currentTime - target) > (playing ? 0.12 : 0.5 / fps)) el.currentTime = target
      if (!playing) { el.pause(); return }
      const audio = context.current
      if (audio && !gains.current.has(el)) {
        const gain = audio.createGain()
        audio.createMediaElementSource(el).connect(gain).connect(audio.destination)
        gains.current.set(el, gain)
      }
      const gain = gains.current.get(el)
      if (gain) gain.gain.value = clip.volume
      else el.volume = Math.min(1, clip.volume)
      if (el.paused && !el.ended) void el.play().catch(error => {
        if (el.isConnected && error.name !== 'AbortError') {
          setPlaying(false)
          setProblem('A prévia foi interrompida. Confira o arquivo e as permissões de reprodução.')
        }
      })
    })
  }, [clips, cursor, fps, playing])
  function failed() {
    setProblem('Prévia parcial. Um dos arquivos não pôde ser reproduzido.')
    setPlaying(false)
  }
  async function extend(clip: Clip) {
    const route = location.hash
    const anchor = await action.run(clip.id, id => extractVideoFrame(clip.assetId, endFrame(clip) - clip.startFrame + clip.sourceInFrame - 1, id, projectId))
    if (anchor && route === location.hash && viewport.current) {
      location.hash = '#cinema/' + projectId + '/' + anchor.id + '/continuar/' + (anchor.height && anchor.width && anchor.height > anchor.width ? 'vertical' : 'horizontal')
    }
  }
  if (!visuals.length) return null
  return <section id="film-preview" tabIndex={-1} className="workspace-panel flow-program-monitor" aria-label="Monitor de sequência">
    <div className="flow-monitor-head">
      <div><strong>Prévia com som</strong><span className="item-meta">
        {current ? 'Clipe ' + (visuals.indexOf(current) + 1) + ' de ' + visuals.length + ' · ' + media?.filename : 'Intervalo'}
      </span></div>
      <div className="flow-timecode">{formatTime(frame, fps)} / {formatTime(end, fps)}</div>
    </div>
    <div ref={viewport} className="flow-monitor-viewport">
      {current && media?.previewUrl && (media.kind === 'video'
        ? <video playsInline preload="auto" key={current.id} data-clip={current.id} src={media.previewUrl} aria-label={'Prévia contínua de ' + media.filename} onError={failed} />
        : <img src={media.previewUrl} alt={media.filename} onError={failed} />)}
      {clips.filter(clip => active(clip) && assets.get(clip.assetId)?.kind === 'audio').map(clip =>
        <audio key={clip.id} data-clip={clip.id} src={assets.get(clip.assetId)?.previewUrl ?? undefined} preload="auto" onError={failed} />)}
    </div>
    <Feedback error={problem} />
    {clips.some(c => !assets.get(c.assetId)?.previewUrl) && <p role="alert">Prévia parcial. Há arquivos sem prévia disponível.</p>}
    <div className="flow-monitor-transport">
      <div className="workspace-actions">
        <button type="button" className="workspace-button" onClick={() => { setPlaying(false); seek(0) }}>Início</button>
        <button type="button" className="workspace-button hf-action-accent" onClick={() => playing ? setPlaying(false) : play()}>
          {playing ? 'Pausar' : frame >= end ? 'Reproduzir do início' : 'Reproduzir sequência'}
        </button>
        <button type="button" className="workspace-button" disabled={!next} onClick={() => next && seek(next.startFrame)}>Próximo clipe</button>
      </div>
      <label className="flow-scrub-field">Posição no filme
        <input type="range" min={0} max={end} step={1} value={frame} aria-label="Posição no filme" onChange={event => seek(Number(event.target.value))} />
      </label>
      {last && <button type="button" className="workspace-button" disabled={action.busy} onClick={() => void extend(last)}>
        {action.busy ? 'Preparando o último quadro…' : 'Estender último clipe no Cinema'}
      </button>}
    </div>
    <Feedback error={action.error?.message} />
  </section>
}
