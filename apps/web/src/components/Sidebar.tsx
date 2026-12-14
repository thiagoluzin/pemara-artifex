import { useLayoutEffect, useRef } from 'react'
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
  const nav = useRef<HTMLElement>(null)
  const close = useRef<HTMLButtonElement>(null)
  useLayoutEffect(() => {
    if (!menuOpen) return
    close.current?.focus()
    const trap = (event: KeyboardEvent) => {
      if (!nav.current || event.defaultPrevented) return
      if (event.key === 'Escape') {
        event.preventDefault()
        close.current?.click()
      } else if (event.key === 'Tab') {
        const nodes = [...nav.current.querySelectorAll<HTMLElement>('button,a,summary')].filter(el => el.getClientRects().length && (el.tagName === 'SUMMARY' || !el.closest('details:not([open])')))
        const index = nodes.indexOf(document.activeElement as HTMLElement)
        if (index < 0 || (event.shiftKey ? index === 0 : index === nodes.length - 1)) {
          event.preventDefault()
          nodes[event.shiftKey ? nodes.length - 1 : 0]?.focus()
        }
      }
    }
    document.addEventListener('keydown', trap)
    return () => document.removeEventListener('keydown', trap)
  }, [menuOpen])

  function navigate() {
    if (tools.current) tools.current.open = false
    if (menuOpen) document.querySelector<HTMLButtonElement>('.menu-toggle')?.focus()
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
      <nav ref={nav} id="primary-nav" className={`sidebar${menuOpen ? ' expanded' : ''}`} aria-label="Navegação principal">
        <div className="sidebar-drawer-head">
          <span className="sidebar-drawer-title">Navegação</span>
          <button type="button" ref={close} className="sidebar-drawer-close" aria-label="Fechar navegação" onClick={navigate}>✕</button>
        </div>
        {items.filter(item => item.primary).map(link)}
        <details className="studio-tools" ref={tools}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false
          }}
          onKeyDown={event => {
            if (event.key === 'Escape' && event.currentTarget.open) {
              event.preventDefault()
              event.stopPropagation()
              event.currentTarget.open = false
              event.currentTarget.querySelector('summary')?.focus()
            }
          }}>
          <summary className="sidebar-item">Ferramentas</summary>
          <div className="studio-tools-links">{secondary.map(link)}</div>
        </details>
      </nav>
    </>
  )
}
