interface StudioModeBarProps {
  activeStudio: 'cinema' | 'imago'
  projectId?: string
  isQuickCollection: boolean
  ingredientsOpen: boolean
  onToggleIngredients: () => void
  codexReady: boolean
  engineReady: boolean
}

export function StudioModeBar({
  activeStudio,
  projectId,
  isQuickCollection,
  ingredientsOpen,
  onToggleIngredients,
  codexReady,
  engineReady,
}: StudioModeBarProps) {
  const scopedProject = projectId && !isQuickCollection ? projectId : undefined
  const cinemaHref = scopedProject ? `#cinema/${scopedProject}` : '#cinema'
  const imagoHref = scopedProject ? `#imago/${scopedProject}` : '#imago'
  const flowHref = scopedProject ? `#flow/${scopedProject}` : '#flow'

  return (
    <div className="flow-studio-bar" role="region" aria-label="Modos do estúdio">
      <div className="flow-segmented-track">
        <a
          href={cinemaHref}
          className={`flow-mode-pill${activeStudio === 'cinema' ? ' active' : ''}`}
          aria-current={activeStudio === 'cinema' ? 'page' : undefined}
        >
          <span className="flow-pill-dot" aria-hidden="true" />
          Shots · Vídeo
        </a>
        <a
          href={imagoHref}
          className={`flow-mode-pill${activeStudio === 'imago' ? ' active' : ''}`}
          aria-current={activeStudio === 'imago' ? 'page' : undefined}
        >
          Stills · Imagem
        </a>
        <a href={flowHref} className="flow-mode-pill">
          Scenebuilder · Flow
        </a>
      </div>
      <div className="flow-bar-right">
        <button
          type="button"
          className={`flow-mode-pill flow-ingredients-pill${ingredientsOpen ? ' active' : ''}`}
          aria-expanded={ingredientsOpen}
          onClick={onToggleIngredients}
        >
          @Ingredientes
        </button>
        <div className="flow-runtime-pills" aria-hidden="true">
          <span className={`flow-status-pill${codexReady ? ' ok' : ''}`}>
            <i />Codex {codexReady ? 'Ativo' : 'Offline'}
          </span>
          <span className={`flow-status-pill${engineReady ? ' ok' : ''}`}>
            <i />GPU {engineReady ? 'Pronta' : 'Standby'}
          </span>
        </div>
      </div>
    </div>
  )
}
