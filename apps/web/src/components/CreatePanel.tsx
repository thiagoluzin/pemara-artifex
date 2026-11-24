import { useState } from 'react'
import type { ModuleId } from '../types'
import {
  ASPECT_RATIOS,
  DURATION_OPTIONS,
  QUALITY_TIERS,
  STYLE_PROFILES,
} from '../data/demo'

interface CreatePanelProps {
  module: ModuleId
  onModuleChange: (id: ModuleId) => void
}

const GENERATE_LABEL: Record<ModuleId, string> = {
  cinema: 'Gerar vídeo',
  imago: 'Gerar imagem',
  sonus: 'Gerar áudio',
}

const MODULE_TAB_LABEL: Record<ModuleId, string> = {
  cinema: 'Vídeo',
  imago: 'Imagem',
  sonus: 'Áudio',
}

export function CreatePanel({ module, onModuleChange }: CreatePanelProps) {
  const [prompt, setPrompt] = useState('')
  const [durationSeconds, setDurationSeconds] = useState<number>(10)
  const [aspectRatio, setAspectRatio] = useState('16:9')
  const [qualityTier, setQualityTier] = useState('hd')
  const [styleProfileId, setStyleProfileId] = useState('realista')
  const [engineMode, setEngineMode] = useState<'auto' | 'specific'>('auto')
  const [submitted, setSubmitted] = useState(false)

  const canGenerate = prompt.trim().length > 0

  const handleGenerate = () => {
    if (!canGenerate) return
    setSubmitted(true)
  }

  const handleModuleChange = (id: ModuleId) => {
    onModuleChange(id)
    setSubmitted(false)
  }

  return (
    <aside className="panel" aria-labelledby="panel-title">
      <div className="panel-head">
        <h2 id="panel-title">Nova criação</h2>
      </div>

      <div className="panel-tabs" role="tablist" aria-label="Módulo de criação">
        {(['cinema', 'imago', 'sonus'] as ModuleId[]).map((id) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={module === id}
            className={`panel-tab${module === id ? ' active' : ''}`}
            onClick={() => handleModuleChange(id)}
          >
            {MODULE_TAB_LABEL[id]}
          </button>
        ))}
      </div>

      <div className="field">
        <label htmlFor="prompt">Descrição / Prompt</label>
        <textarea
          id="prompt"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Descreva a cena que deseja gerar…"
          rows={3}
        />
      </div>

      {module === 'cinema' && (
        <div className="field-row">
          <div className="field">
            <label htmlFor="duration">Duração</label>
            <select
              id="duration"
              value={durationSeconds}
              onChange={(e) => setDurationSeconds(Number(e.target.value))}
            >
              {DURATION_OPTIONS.map((d) => (
                <option key={d} value={d}>{d} segundos</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="aspect">Formato</label>
            <select id="aspect" value={aspectRatio} onChange={(e) => setAspectRatio(e.target.value)}>
              {ASPECT_RATIOS.map((r) => (
                <option key={r.id} value={r.id}>{r.label}</option>
              ))}
            </select>
          </div>
        </div>
      )}

      <div className="field-row">
        <div className="field">
          <label htmlFor="quality">Qualidade</label>
          <select id="quality" value={qualityTier} onChange={(e) => setQualityTier(e.target.value)}>
            {QUALITY_TIERS.map((q) => (
              <option key={q.id} value={q.id}>{q.label}</option>
            ))}
          </select>
        </div>
        {module !== 'sonus' && (
          <div className="field">
            <label htmlFor="style">Estilo / Perfil</label>
            <select id="style" value={styleProfileId} onChange={(e) => setStyleProfileId(e.target.value)}>
              {STYLE_PROFILES.map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          </div>
        )}
      </div>

      <button
        type="button"
        className="btn-primary"
        onClick={handleGenerate}
        disabled={!canGenerate}
        aria-describedby="generate-status"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="M8 5v14l11-7z" />
        </svg>
        {GENERATE_LABEL[module]}
      </button>

      <p className="panel-note" id="generate-status" role="status" aria-live="polite">
        {submitted
          ? 'Pedido registrado nesta tela — nenhum motor foi chamado nesta fase (Fase 00).'
          : 'Preencha o prompt para gerar. Nenhum motor foi chamado nesta fase (Fase 00).'}
      </p>

      <details className="advanced">
        <summary>Avançado</summary>
        <div className="advanced-body">
          <div className="field">
            <label htmlFor="engine-mode">Motor</label>
            <select
              id="engine-mode"
              value={engineMode}
              onChange={(e) => setEngineMode(e.target.value as 'auto' | 'specific')}
            >
              <option value="auto">Auto (recomendado)</option>
              <option value="specific">Específico</option>
            </select>
          </div>
          <p className="status-note">
            <strong>Status do runtime:</strong> nenhum motor foi verificado nesta fase.
            A API responde <code>/v1/capabilities</code> com status <code>unknown</code>.
          </p>
        </div>
      </details>
    </aside>
  )
}
