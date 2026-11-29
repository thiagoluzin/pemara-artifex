import landscape from '../assets/demo/atlas-boreal.webp'

interface CameraPreset {
  id: string
  name: string
  short: string
  prompt: string
  motion: string
  badge: string
}

export function CameraDirection({ reference, value, onChange, guidedZoom, savedDirection }: {
  reference?: string; value: string; onChange: (value: string) => void; guidedZoom: boolean; savedDirection?: string
}) {
  const choices: CameraPreset[] = [
    { id: 'free', name: 'Livre', short: 'Livre', prompt: '', motion: '', badge: 'AUTO' },
    ...(savedDirection ? [{ id: 'saved', name: 'Plano salvo na cena', short: 'Plano 3D', prompt: savedDirection, motion: 'push', badge: '3D' }] : []),
    { id: 'locked', name: 'Câmera fixa', short: 'Tripé fixo', prompt: 'Câmera fixa em tripé, com o mesmo enquadramento durante o take.', motion: 'locked', badge: 'LOCK' },
    { id: 'push', name: 'Aproximação lenta', short: 'Push-in', prompt: 'A câmera se aproxima lentamente do sujeito em uma trajetória contínua.', motion: 'push', badge: 'IN' },
    { id: 'lateral', name: 'Deslocamento lateral', short: 'Truck dir.', prompt: 'A câmera se desloca lentamente para a direita, paralela ao sujeito.', motion: 'lateral', badge: 'TRK→' },
    { id: 'reveal', name: 'Recuo com revelação', short: 'Pull-out', prompt: 'Recue a câmera gradualmente para revelar o ambiente ao redor do sujeito.', motion: 'pull', badge: 'OUT' },
    { id: 'orbit-l', name: 'Órbita à esquerda', short: 'Órbita E', prompt: 'Contorne o sujeito pela esquerda mantendo-o no centro do quadro.', motion: 'orbit-left', badge: '↺' },
    { id: 'orbit-r', name: 'Órbita à direita', short: 'Órbita D', prompt: 'Contorne o sujeito pela direita mantendo-o no centro do quadro.', motion: 'orbit-right', badge: '↻' },
    { id: 'crane', name: 'Subida de grua', short: 'Grua ↑', prompt: 'Eleve a câmera e incline-a para baixo para acompanhar o sujeito.', motion: 'crane', badge: 'CRN' },
    { id: 'track-l', name: 'Travelling à esquerda', short: 'Dolly esq.', prompt: 'Desloque a câmera à esquerda paralelamente ao sujeito, com paralaxe no primeiro plano.', motion: 'lateral-left', badge: '←TRK' },
    { id: 'handheld', name: 'Câmera na mão', short: 'Handheld', prompt: 'Filme com câmera na mão, com oscilações discretas de um operador.', motion: 'handheld', badge: 'HND' },
    { id: 'focus', name: 'Mudança de foco', short: 'Rack focus', prompt: 'Transfira o foco do primeiro plano para o sujeito ao fundo.', motion: 'focus', badge: 'DOF' },
  ]
  const current = choices.find(choice => choice.prompt === value) ?? choices[0]

  return (
    <div className="hf-camera-picker">
      <label className="field">Direção textual de câmera
        <select aria-label="Direção textual de câmera" value={value} onChange={e => onChange(e.target.value)}>
          {choices.map(choice => <option key={choice.name} value={choice.prompt}>{choice.name}</option>)}
        </select>
      </label>
      <div className="hf-motion-grid" role="group" aria-label="Presets visuais de movimento de câmera">
        {choices.map(choice => {
          const selected = current.name === choice.name
          return (
            <button
              key={choice.id}
              type="button"
              className={`hf-motion-chip${selected ? ' active' : ''}`}
              aria-pressed={selected}
              title={choice.name}
              onClick={() => onChange(choice.prompt)}
            >
              <span className="hf-motion-badge" aria-hidden="true">{choice.badge}</span>
              <span className="hf-motion-label">{choice.short}</span>
            </button>
          )
        })}
      </div>
      <p className="panel-note">
        {value && value === savedDirection
          ? 'O plano acompanha o pedido como texto. O enquadramento final depende do motor.'
          : guidedZoom
            ? 'Este modo também oferece zoom central testado em Enquadramento final.'
            : 'Neste modo, os movimentos do catálogo são instruções de texto para o motor.'}
      </p>
      {value && !current.motion && <p className="panel-note">{value}</p>}
      {value && current.motion && (
        <figure className="camera-example hf-camera-preview">
          <div>
            <img
              className={'camera-' + current.motion}
              src={reference ? '/v1/assets/' + reference + '/thumbnail' : landscape}
              alt=""
              loading="lazy"
            />
            <span className="hf-camera-overlay-tag">{current.badge} · {current.name}</span>
          </div>
          <figcaption>Exemplo de movimento · {current.name}. A instrução acompanha o pedido ao motor.</figcaption>
        </figure>
      )}
    </div>
  )
}
