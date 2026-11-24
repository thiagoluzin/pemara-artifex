import { useState } from 'react'
import type { Ref } from 'react'
import type { ModuleId } from '../types'
import { useCapabilities } from '../useCapabilities'

interface CreatePanelProps {
  module: ModuleId
  onModuleChange: (id: ModuleId) => void
  headingRef: Ref<HTMLHeadingElement>
}

const MODES = [
  { id: 'cinema', label: 'Vídeo', example: 'Crie uma cena curta de um farol acendendo ao anoitecer.' },
  { id: 'imago', label: 'Imagem', example: 'Quero uma imagem do mesmo farol visto do mar.' },
  { id: 'sonus', label: 'Áudio', example: 'Crie uma trilha instrumental calma, com piano e som do mar.' },
] as const

const STATUS_MESSAGE = {
  checking: 'Consultando a API local…',
  unavailable: 'A conversa com o Codex ainda está indisponível.',
  error: 'Não foi possível consultar a API local do ARTIFEX.',
}

export function CreatePanel({ module, onModuleChange, headingRef }: CreatePanelProps) {
  const [drafts, setDrafts] = useState<Record<ModuleId, string>>({ cinema: '', imago: '', sonus: '' })
  const { status, retry } = useCapabilities()
  const mode = MODES.find(({ id }) => id === module)

  return (
    <aside className="panel" id="create-panel" aria-labelledby="panel-title">
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>Nova criação</h2>

      <div className="panel-tabs" role="group" aria-label="Tipo de criação">
        {MODES.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-pressed={module === id}
            className={`panel-tab${module === id ? ' active' : ''}`}
            onClick={() => onModuleChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="field">
        <label htmlFor="creation-request">O que você quer pedir ao Codex?</label>
        <textarea
          id="creation-request"
          value={drafts[module]}
          onChange={(event) => setDrafts({ ...drafts, [module]: event.target.value })}
          placeholder={mode?.example}
          maxLength={24000}
          rows={4}
        />
      </div>

      <button type="button" className="btn-primary" disabled aria-describedby="assistant-status">
        Enviar ao Codex
      </button>
      <p className="panel-note" id="assistant-status" role="status">{STATUS_MESSAGE[status]}</p>
      {status === 'error' && <button type="button" className="text-button" onClick={retry}>Tentar novamente</button>}

      <details className="advanced">
        <summary>Avançado</summary>
        <p className="panel-note">
          {status === 'unavailable'
            ? 'O ARTIFEX ainda aguarda um motor qualificado para oferecer ajustes de geração.'
            : 'A disponibilidade dos ajustes depende da consulta à API local.'}
        </p>
      </details>
    </aside>
  )
}
