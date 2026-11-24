interface TopBarProps {
  searchValue: string
  onSearchChange: (value: string) => void
}

export function TopBar({ searchValue, onSearchChange }: TopBarProps) {
  return (
    <header className="topbar">
      <a className="brand" href="#" aria-label="PEMARA ARTIFEX — Início">
        <span className="brand-mark" aria-hidden="true">A</span>
        <span>
          <span className="brand-name">ARTIFEX</span>
          <span className="brand-tag">Creative Intelligence</span>
        </span>
      </a>

      <label className="search">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          type="search"
          value={searchValue}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Buscar projetos, modelos, recursos…"
          aria-label="Buscar"
        />
        <kbd>Ctrl K</kbd>
      </label>

      <div className="topbar-actions">
        <button type="button" className="icon-btn" aria-label="Notificações" title="Notificações">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
            <path d="M13.7 21a2 2 0 0 1-3.4 0" />
          </svg>
        </button>
        <button type="button" className="icon-btn" aria-label="Ajuda" title="Ajuda">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <circle cx="12" cy="12" r="10" />
            <path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3" />
            <path d="M12 17h.01" />
          </svg>
        </button>
      </div>
    </header>
  )
}
