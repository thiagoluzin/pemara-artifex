import { useEffect, useRef, useState } from 'react'
import { Stage, Layer, Image as CanvasImage } from 'react-konva'
import type Konva from 'konva'
import { apiRequest, errorMessage, useWorkspaceResource } from '../workspace/api'
import type { Asset } from '../workspace/types'
import './image-mask.css'

function readImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = () => reject(new Error('Falha ao carregar a imagem.'))
    image.src = url
  })
}

type Point = { x: number; y: number }
type Props = { sourceId: string; initialMask?: string; onSaved: (id: string) => void; onDirty: (dirty: boolean) => void }

export function ImageMaskEditor({ sourceId, initialMask, onSaved, onDirty }: Props) {
  const base = '/v1/assets/' + sourceId
  const masks = useWorkspaceResource<Asset[]>(base + '/masks')
  const [selected, setSelected] = useState(initialMask ?? '')
  const [original, setOriginal] = useState<HTMLImageElement>()
  const [canvas, setCanvas] = useState<HTMLCanvasElement>()
  const [tool, setTool] = useState<'paint' | 'erase'>('paint')
  const [brush, setBrush] = useState(6)
  const [zoom, setZoom] = useState(1)
  const [width, setWidth] = useState(320)
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const port = useRef<HTMLDivElement>(null)
  const layer = useRef<Konva.Layer>(null)
  const stroke = useRef<{ id: number; point: Point } | null>(null)
  const alive = useRef(true)

  useEffect(() => {
    onDirty(dirty)
    return () => onDirty(false)
  }, [dirty, onDirty])

  useEffect(() => {
    alive.current = true
    return () => { alive.current = false }
  }, [])
  useEffect(() => {
    const element = port.current
    if (!element) return
    const observer = new ResizeObserver(() => setWidth(Math.max(1, element.clientWidth)))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    let active = true
    onSaved('')
    setCanvas(undefined)
    setError('')
    setDirty(false)
    stroke.current = null
    Promise.all([readImage(base + '/preview'), selected ? readImage(base + '/masks/' + selected) : undefined])
      .then(([image, mask]) => {
        if (!active) return
        const raster = document.createElement('canvas')
        raster.width = image.naturalWidth
        raster.height = image.naturalHeight
        const ctx = raster.getContext('2d')
        if (!ctx || mask && (mask.naturalWidth !== raster.width || mask.naturalHeight !== raster.height)) throw Error()
        if (mask) {
          ctx.drawImage(mask, 0, 0)
          ctx.globalCompositeOperation = 'source-in'
          ctx.fillStyle = '#ff6a00'
          ctx.fillRect(0, 0, raster.width, raster.height)
          ctx.globalCompositeOperation = 'source-over'
        }
        setOriginal(image)
        setCanvas(raster)
        onSaved(selected)
      }).catch(() => { if (active) setError('Não foi possível abrir a imagem ou a máscara.') })
    return () => { active = false }
  }, [base, selected, onSaved])

  const scale = original ? Math.min(width / original.naturalWidth, 460 / original.naturalHeight) * zoom : 1
  const sw = Math.max(1, Math.round((original?.naturalWidth ?? 1) * scale))
  const sh = Math.max(1, Math.round((original?.naturalHeight ?? 1) * scale))

  function draw(event: Konva.KonvaEventObject<PointerEvent>, start = false) {
    if (!canvas || saving || !event.evt.isPrimary || (start && event.evt.button !== 0)) return
    const pos = event.target.getStage()?.getPointerPosition()
    if (!pos || (!start && stroke.current?.id !== event.evt.pointerId)) return
    const p = { x: pos.x * canvas.width / sw, y: pos.y * canvas.height / sh }
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    if (start) {
      const element = event.evt.target as Element
      element.setPointerCapture(event.evt.pointerId)
    }
    const last = start ? p : (stroke.current?.point ?? p)
    const radius = Math.max(0.5, brush * Math.min(canvas.width, canvas.height) / 200)
    ctx.globalCompositeOperation = tool === 'paint' ? 'source-over' : 'destination-out'
    ctx.fillStyle = ctx.strokeStyle = '#ff6a00'
    ctx.lineWidth = 2 * radius
    ctx.lineCap = 'round'
    ctx.beginPath()
    if (start) {
      ctx.arc(p.x, p.y, radius, 0, 2 * Math.PI)
      ctx.fill()
    } else {
      ctx.moveTo(last.x, last.y)
      ctx.lineTo(p.x, p.y)
      ctx.stroke()
    }
    stroke.current = { id: event.evt.pointerId, point: p }
    layer.current?.batchDraw()
    if (!dirty) { setDirty(true); onSaved('') }
    setError('')
  }

  async function save() {
    if (!canvas || saving) return
    setSaving(true)
    setError('')
    try {
      const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(b => b ? resolve(b) : reject(Error()), 'image/png'))
      const asset = await apiRequest<Asset>(base + '/masks?requestId=' + crypto.randomUUID(), {
        method: 'POST', headers: { 'Content-Type': 'image/png' }, body: blob,
      })
      if (!alive.current) return
      masks.reload()
      setDirty(false)
      setSelected(asset.id)
      onSaved(asset.id)
    } catch (err) {
      if (alive.current) setError(errorMessage(err))
    } finally { if (alive.current) setSaving(false) }
  }

  return <section className="image-mask" aria-label="Editor de máscara">
    <label className="field">Seleção<select aria-label="Seleção" disabled={saving} value={selected} onChange={e => setSelected(e.target.value)}>
      <option value="">Nova máscara</option>
      {selected && !masks.data?.some(a => a.id === selected) && <option value={selected}>Máscara selecionada</option>}
      {masks.data?.map(a => <option key={a.id} value={a.id}>{new Date(a.createdAt).toLocaleString('pt-BR')} · {a.id.slice(0, 6)}</option>)}
    </select></label>
    <div className="workspace-actions">
      <button type="button" className="workspace-button" aria-pressed={tool === 'paint'} onClick={() => setTool('paint')}>Pincel</button>
      <button type="button" className="workspace-button" aria-pressed={tool === 'erase'} onClick={() => setTool('erase')}>Borracha</button>
      <label>Zoom <select value={zoom} onChange={e => setZoom(Number(e.target.value))}>
        <option value={1}>Ajustar</option><option value={2}>2×</option><option value={3}>3×</option>
      </select></label>
    </div>
    <label className="field">Diâmetro do pincel · {brush}%<input type="range" min="1" max="35" value={brush} onChange={e => setBrush(Number(e.target.value))} /></label>
    <div className="mask-scroll" ref={port}>
      {canvas && original && <Stage width={sw} height={sh} onPointerDown={e => draw(e, true)} onPointerMove={e => draw(e)}
        onPointerUp={() => { stroke.current = null }} onPointerCancel={() => { stroke.current = null }}>
        <Layer listening={false}><CanvasImage image={original} width={sw} height={sh} /></Layer>
        <Layer listening={false} ref={layer}><CanvasImage image={canvas} width={sw} height={sh} opacity={0.58} /></Layer>
      </Stage>}
    </div>
    <button type="button" className="workspace-button" disabled={!dirty || saving || !canvas} onClick={() => void save()}>
      {saving ? 'Salvando…' : 'Salvar máscara'}</button>
    <p className="panel-note" role="status">{dirty ? 'Salve a seleção antes de gerar.' : selected && canvas ? 'Máscara salva. Descreva a alteração da área marcada.' : 'Pinte a área que deseja alterar.'}</p>
    {(error || masks.error) && <p role="alert">{error || masks.error}</p>}
  </section>
}
