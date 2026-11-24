import type { ModuleId } from '../types'
import type { Preferences } from '../useCodexConversation'

const STYLES = { cinema: 'Suspense, documentário…', imago: 'Aquarela, fotografia…', sonus: 'Piano suave, voz narrativa…' }

interface Props {
  module: ModuleId
  value: Preferences
  onChange: (value: Preferences) => void
}

export function AdvancedPreferences({ module, value, onChange }: Props) {
  return (
    <details className="advanced">
      <summary>Avançado</summary>
      <div className="preference-fields">
        {module === 'cinema' && (
          <div className="field">
            <label htmlFor="desired-duration">Duração desejada</label>
            <select id="desired-duration" value={value.durationSeconds ?? ''} onChange={(event) => {
              onChange({ ...value, durationSeconds: Number(event.target.value) || undefined })
            }}>
              <option value="">Sem preferência</option>
              {[5, 10, 15, 30, 60].map((seconds) => <option key={seconds} value={seconds}>{seconds} s</option>)}
            </select>
            <p className="panel-note">Durações maiores podem exigir uma sequência.</p>
          </div>
        )}
        {module === 'sonus' && (
          <div className="field">
            <label htmlFor="desired-duration">Duração desejada em segundos</label>
            <input id="desired-duration" type="number" min={1} max={600} step={1}
              value={value.durationSeconds ?? ''} onChange={(event) => {
                onChange({ ...value, durationSeconds: event.target.valueAsNumber || undefined })
              }} />
          </div>
        )}
        {module === 'cinema' && (
          <div className="field">
            <label htmlFor="desired-format">Proporção desejada</label>
            <select id="desired-format" value={value.format ?? ''} onChange={(event) => {
              onChange({ ...value, format: (event.target.value || undefined) as Preferences['format'] })
            }}>
              <option value="">Sem preferência</option>
              {['16:9', '9:16', '1:1', '4:3'].map((format) => <option key={format}>{format}</option>)}
            </select>
          </div>
        )}
        <div className="field">
          <label htmlFor="desired-style">Estilo desejado</label>
          <input id="desired-style" value={value.style ?? ''} maxLength={120} placeholder={STYLES[module]}
            onChange={(event) => onChange({ ...value, style: event.target.value })} />
        </div>
      </div>
    </details>
  )
}
