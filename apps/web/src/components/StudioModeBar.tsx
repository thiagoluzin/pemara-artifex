interface StudioModeBarProps {
  activeStudio: 'cinema' | 'imago'
  projectId?: string
  isQuickCollection: boolean
  ingredientsOpen: boolean
  onToggleIngredients: () => void
  referencesReady: boolean
}

export function StudioModeBar({
  activeStudio,
  projectId,
  isQuickCollection,
  ingredientsOpen,
  onToggleIngredients,
  referencesReady,
}: StudioModeBarProps) {
  const scopedProject = projectId && !isQuickCollection ? projectId : undefined
  const cinemaHref = scopedProject ? `#cinema/${scopedProject}` : '#cinema'
  const imagoHref = scopedProject ? `#imago/${scopedProject}` : '#imago'
  const flowHref = scopedProject ? `#flow/${scopedProject}` : '#flow'

  return (
    <div className="flow-studio-bar" role="region" aria-label="Modos do estúdio">
      <div className="flow-segmented-track">
        {scopedProject && <a href={`#projetos/${scopedProject}`} className="flow-mode-pill">Projeto</a>}
        <a
          href={cinemaHref}
          className={`flow-mode-pill${activeStudio === 'cinema' ? ' active' : ''}`}
          aria-current={activeStudio === 'cinema' ? 'page' : undefined}
        >
          Vídeo
        </a>
        <a
          href={imagoHref}
          className={`flow-mode-pill${activeStudio === 'imago' ? ' active' : ''}`}
          aria-current={activeStudio === 'imago' ? 'page' : undefined}
        >
          Imagem
        </a>
        {scopedProject && <a href={`#sonus/${scopedProject}`} className="flow-mode-pill">Áudio</a>}
        <a href={flowHref} className="flow-mode-pill">
          Montagem
        </a>
      </div>
      <div className="flow-bar-right">
        <button
          type="button"
          className={`flow-mode-pill flow-ingredients-pill${ingredientsOpen ? ' active' : ''}`}
          disabled={!referencesReady}
          aria-expanded={ingredientsOpen}
          onClick={onToggleIngredients}
        >
          Referências da cena
        </button>
      </div>
    </div>
  )
}
