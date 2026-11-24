import type { ReactNode } from 'react'

export interface NavItem {
  id: string
  label: string
  icon: ReactNode
}

interface SidebarProps {
  items: NavItem[]
  activeId: string
  onSelect: (id: string) => void
}

export function Sidebar({ items, activeId, onSelect }: SidebarProps) {
  return (
    <nav className="sidebar" aria-label="Navegação principal">
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          className={`sidebar-item${item.id === activeId ? ' active' : ''}`}
          aria-current={item.id === activeId ? 'page' : undefined}
          onClick={() => onSelect(item.id)}
        >
          {item.icon}
          <span>{item.label}</span>
        </button>
      ))}
      <div className="sidebar-footer">
        <div>ARTIFEX</div>
        <div>Fase 00 — desenvolvimento</div>
      </div>
    </nav>
  )
}
