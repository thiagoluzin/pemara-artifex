export function Hero({ chatOpen, toggleChat }: { chatOpen: boolean; toggleChat: () => void }) {
  return (
    <header className="hero hf-hero">
      <h1 id="hero-title">O que vamos criar?</h1>
      <div className="hf-hero-actions">
        <button type="button" className="flow-ghost-pill" aria-expanded={chatOpen}
          aria-controls="creation-conversation" onClick={toggleChat}>
          {chatOpen ? 'Fechar conversa' : 'Conversar com o Codex'}
        </button>
        <a className="flow-ghost-pill" href="#projetos/novo">Novo projeto</a>
      </div>
    </header>
  )
}
