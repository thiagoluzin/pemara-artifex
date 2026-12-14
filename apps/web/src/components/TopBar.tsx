import { useLayoutEffect, useRef } from 'react'

interface TopBarProps {
  searchValue: string
  onSearchChange: (value: string) => void
  onSearchSubmit: () => void
  menuOpen: boolean
  onMenuToggle: () => void
}

export function TopBar({ searchValue, onSearchChange, onSearchSubmit, menuOpen, onMenuToggle }: TopBarProps) {
  const input = useRef<HTMLInputElement>(null)

  useLayoutEffect(() => {
    const focusSearch = (event: KeyboardEvent) => {
      if (!menuOpen && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        input.current?.focus()
      }
    }
    window.addEventListener('keydown', focusSearch)
    return () => window.removeEventListener('keydown', focusSearch)
  }, [menuOpen])

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="menu-toggle"
          aria-controls="primary-nav"
          aria-expanded={menuOpen}
          aria-label="Menu principal"
          onClick={onMenuToggle}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
        <a className="brand" href="#inicio" aria-label="PEMARA ARTIFEX — Início">
          <span className="brand-mark" aria-hidden="true">A</span>
          <span>
            <span className="brand-tag">PEMARA</span>
            <span className="brand-name">ARTIFEX</span>
          </span>
        </a>
      </div>

      <button type="button" className="open-search" aria-label="Procurar projeto" onClick={() => input.current?.focus()}>Buscar</button>
      <form className={'search' + (searchValue ? ' has-value' : '')} role="search" onSubmit={(event) => {
        event.preventDefault()
        onSearchSubmit()
      }}>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          ref={input}
          type="search"
          value={searchValue}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder="Buscar projetos"
          aria-label="Buscar projetos"
          aria-keyshortcuts="Control+K Meta+K"
        />
        <kbd aria-hidden="true">Ctrl K</kbd>
      </form>

      <div className="topbar-right">
        {window.location.hostname === 'artifex.pemaratech.com.br' && <a className="workspace-button" href="/sair">Sair</a>}
      </div>
    </header>
  )
}
