import type { ReactNode } from 'react'

export interface NavItem {
  label: string
  icon: ReactNode
  href?: string
}

interface SidebarProps {
  items: NavItem[]
  menuOpen: boolean
  activeHref: string
  onNavigate: () => void
}

export function Sidebar({ items, menuOpen, activeHref, onNavigate }: SidebarProps) {
  return (
    <>
      {menuOpen && <div className="sidebar-backdrop" aria-hidden="true" onClick={onNavigate} />}
      <nav id="primary-nav" className={`sidebar${menuOpen ? ' expanded' : ''}`} aria-label="Navegação principal">
        <div className="sidebar-drawer-head">
          <span className="sidebar-drawer-title">Estúdios & Módulos</span>
          <button type="button" className="sidebar-drawer-close" aria-label="Fechar navegação" onClick={onNavigate}>
            ✕
          </button>
        </div>
        {items.map(({ label, icon, href }) => href ? (
          <a key={label} className="sidebar-item" href={href} onClick={onNavigate}
            aria-current={href === activeHref ? 'page' : undefined}>
            {icon}<span>{label}</span>
          </a>
        ) : (
          <button key={label} type="button" className="sidebar-item" disabled aria-label={`${label} (indisponível)`}>
            {icon}<span>{label}</span>
          </button>
        ))}
      </nav>
    </>
  )
}
