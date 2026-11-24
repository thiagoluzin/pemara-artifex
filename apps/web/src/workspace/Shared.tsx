interface FeedbackProps { loading?: boolean; error?: string; onRetry?: () => void }

export function Feedback({ loading, error, onRetry }: FeedbackProps) {
  if (error) return (
    <div className="workspace-feedback" role="alert">
      <p>{error}</p>
      {onRetry && <button className="text-button" type="button" onClick={onRetry}>Recarregar dados</button>}
    </div>
  )
  return loading ? <p className="workspace-empty" role="status">Carregando…</p> : null
}

export function PageControls({ back, next }: { back?: () => void; next?: () => void }) {
  if (!back && !next) return null
  return (
    <nav className="workspace-actions" aria-label="Paginação">
      {back && <button type="button" className="workspace-button" onClick={back}>Voltar ao início da lista</button>}
      {next && <button type="button" className="workspace-button" onClick={next}>Próxima página</button>}
    </nav>
  )
}
