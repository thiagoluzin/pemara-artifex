import { useEffect, useRef, useState } from 'react'
import { drawCamera } from './cameraProjection'
import type { CameraPlan, CameraPose } from './types'
import './cameraStage.css'

const DEFAULT_PLAN: CameraPlan = {
  schemaVersion: '1.0',
  opening: { azimuthDeg: -20, elevationDeg: 8, distanceM: 6, lensMm: 35, targetHeightM: 1.15 },
  closing: { azimuthDeg: 20, elevationDeg: 5, distanceM: 4, lensMm: 50, targetHeightM: 1.15 },
}

const CONTROLS: { field: keyof CameraPose; label: string; min: number; max: number; step: number; unit: string }[] = [
  { field: 'azimuthDeg', label: 'Ângulo horizontal', min: -180, max: 180, step: 1, unit: '°' },
  { field: 'elevationDeg', label: 'Elevação', min: -20, max: 70, step: 1, unit: '°' },
  { field: 'distanceM', label: 'Distância até o ponto de mira', min: 2, max: 25, step: 0.1, unit: ' m' },
  { field: 'lensMm', label: 'Distância focal', min: 18, max: 85, step: 1, unit: ' mm' },
  { field: 'targetHeightM', label: 'Altura do ponto de mira', min: 0.5, max: 2, step: 0.05, unit: ' m' },
]
const NUMBER = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })

function planKey(plan: CameraPlan | null | undefined) {
  return plan ? [plan.schemaVersion, ...CONTROLS.flatMap(({ field }) => [plan.opening[field], plan.closing[field]])].join('/') : ''
}

export function CameraStage({ saved, aspectRatio, disabled, cinemaHref, onSave }: {
  saved: CameraPlan | null | undefined
  aspectRatio: string
  disabled: boolean
  cinemaHref?: string
  onSave: (plan: CameraPlan) => Promise<boolean>
}) {
  const [pose, setPose] = useState<'opening' | 'closing'>('opening')
  const [position, setPosition] = useState(0)
  const [draft, setDraft] = useState<{ base: string; plan: CameraPlan }>()
  const canvas = useRef<HTMLCanvasElement>(null)
  const plan = draft?.plan ?? saved ?? DEFAULT_PLAN
  const base = planKey(saved)
  const dirty = !!draft && planKey(plan) !== base
  const changedRemotely = dirty && draft?.base !== base
  const [horizontal, vertical] = aspectRatio.split(':').map(Number)
  // Bound extreme formats for an operable preview while preserving every common production format.
  const aspect = Math.max(1 / 3, Math.min(4, horizontal / vertical))
  const width = aspect >= 1 ? 960 : Math.round(960 * aspect)
  const height = aspect >= 1 ? Math.round(960 / aspect) : 960

  useEffect(() => {
    if (canvas.current) drawCamera(canvas.current, plan, position / 100)
  }, [plan, position, width, height])

  function selectPose(next: 'opening' | 'closing') {
    setPose(next)
    setPosition(next === 'opening' ? 0 : 100)
  }

  function update(field: keyof CameraPose, value: number) {
    setDraft({
      base: dirty && draft ? draft.base : base,
      plan: { ...plan, [pose]: { ...plan[pose], [field]: value } },
    })
    selectPose(pose)
  }

  async function save() {
    if (await onSave(plan)) setDraft(undefined)
  }

  return (
    <details className="workspace-panel camera-stage">
      <summary>Câmera 3D</summary>
      <p className="item-meta">Planeje o enquadramento no cenário de referência. A caixa de 1,75 m marca o sujeito.</p>
      <div className="camera-stage-layout">
        <div className="camera-stage-preview">
          <canvas ref={canvas} width={width} height={height} role="img" aria-label="Prévia de enquadramento 3D" />
          <label className="camera-stage-control">
            <span>Posição no plano <span aria-hidden="true">{position}%</span></span>
            <input type="range" min="0" max="100" value={position} aria-label="Posição no plano"
              aria-valuetext={`${position}% do plano`} onChange={(event) => setPosition(Number(event.target.value))} />
          </label>
        </div>
        <div className="camera-stage-settings">
          <div className="workspace-tabs" role="group" aria-label="Enquadramento a editar">
            <button type="button" className="workspace-tab" onClick={() => selectPose('opening')} aria-pressed={pose === 'opening'}>Abertura</button>
            <button type="button" className="workspace-tab" onClick={() => selectPose('closing')} aria-pressed={pose === 'closing'}>Encerramento</button>
          </div>
          <fieldset disabled={disabled} aria-label={pose === 'opening' ? 'Ajustes de abertura' : 'Ajustes de encerramento'}>
            {CONTROLS.map(({ field, label, min, max, step, unit }) => {
              const current = NUMBER.format(plan[pose][field]) + unit
              return <label className="camera-stage-control" key={field}>
                <span>{label} <span aria-hidden="true">{current}</span></span>
                <input type="range" min={min} max={max} step={step} value={plan[pose][field]} aria-label={label}
                  aria-valuetext={current} onChange={(event) => update(field, Number(event.target.value))} />
              </label>
            })}
          </fieldset>
          {changedRemotely && <div role="alert">
            <p className="item-meta">O plano salvo mudou enquanto você editava.</p>
            <button type="button" className="workspace-button" onClick={() => setDraft(undefined)}>Carregar plano salvo</button>
          </div>}
          <button type="button" className="btn-primary" disabled={disabled || changedRemotely || (!!saved && !dirty)}
            onClick={() => void save()}>Salvar plano de câmera</button>
          {saved && !dirty && !disabled && cinemaHref && <a className="workspace-button" href={cinemaHref}>Abrir plano no Cinema</a>}
          <p className="item-meta" role="status">{dirty ? 'Alterações locais' : saved ? 'Plano salvo na cena' : 'Prévia de exemplo'}</p>
        </div>
      </div>
    </details>
  )
}
