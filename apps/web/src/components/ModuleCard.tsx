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
      aria-controls="create-panel"
      onClick={() => onSelect(module.id)}
    >
      <span className="module-icon" aria-hidden="true">{icon}</span>
      <span className="module-copy">
        <span className="module-title">{module.label}</span>
        <span className="module-description">{module.description}</span>
      </span>
      <svg className="module-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M5 12h14m-6-6 6 6-6 6" />
      </svg>
    </button>
  )
}
