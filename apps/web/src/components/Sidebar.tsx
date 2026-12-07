import { useRef } from 'react'
import type { ReactNode } from 'react'

export interface NavItem {
  label: string
  icon: ReactNode
  href: string
  primary?: boolean
}

interface SidebarProps {
  items: NavItem[]
  menuOpen: boolean
  activeHref: string
  onNavigate: () => void
}

export function Sidebar({ items, menuOpen, activeHref, onNavigate }: SidebarProps) {
  const tools = useRef<HTMLDetailsElement>(null)
  const secondary = items.filter(item => !item.primary)
  const currentTool = secondary.find(item => item.href === activeHref)

  function navigate() {
    if (tools.current) tools.current.open = false
    onNavigate()
  }

  function link({ label, icon, href }: NavItem) {
    return <a key={href} className="sidebar-item" href={href} onClick={navigate}
      aria-current={href === activeHref ? 'page' : undefined}>
      {icon}<span>{label}</span>
    </a>
  }

  return (
    <>
      {menuOpen && <div className="sidebar-backdrop" aria-hidden="true" onClick={navigate} />}
      <nav id="primary-nav" className={`sidebar${menuOpen ? ' expanded' : ''}`} aria-label="Navegação principal">
        <div className="sidebar-drawer-head">
          <span className="sidebar-drawer-title">Navegação</span>
          <button type="button" className="sidebar-drawer-close" aria-label="Fechar navegação" onClick={navigate}>✕</button>
        </div>
        {items.filter(item => item.primary).map(link)}
        <details className="studio-tools" ref={tools}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false
          }}
          onKeyDown={event => {
            if (event.key === 'Escape' && event.currentTarget.open) {
              event.currentTarget.open = false
              event.currentTarget.querySelector('summary')?.focus()
            }
          }}>
          <summary className="sidebar-item">{currentTool?.label ?? 'Ferramentas'}</summary>
          <div className="studio-tools-links">{secondary.map(link)}</div>
        </details>
      </nav>
    </>
  )
}
