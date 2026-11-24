import type { ReactNode } from 'react'
import type { ModuleId, ModuleInfo } from '../types'

interface ModuleCardProps {
  module: ModuleInfo
  active: boolean
  onSelect: (id: ModuleId) => void
  icon: ReactNode
}

export function ModuleCard({ module, active, onSelect, icon }: ModuleCardProps) {
  return (
    <button
      type="button"
      className={`module-card${active ? ' active' : ''}`}
      aria-pressed={active}
      onClick={() => onSelect(module.id)}
    >
      <span className="module-icon" aria-hidden="true">{icon}</span>
      <h2>{module.label}</h2>
      <p>{module.description}</p>
      <span className="module-cta">
        {module.cta}
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true">
          <path d="M5 12h14" />
          <path d="m13 6 6 6-6 6" />
        </svg>
      </span>
    </button>
  )
}
