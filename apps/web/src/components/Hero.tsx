export function Hero() {
  return (
    <section className="hero hf-hero" aria-labelledby="hero-title">
      <div className="hf-hero-copy">
        <div className="hf-hero-kicker">
          <span className="flow-pill-dot" aria-hidden="true" />
          <span>Google Flow Edition · Estúdio Cinematográfico Local</span>
        </div>
        <h1 id="hero-title">O que vamos criar?</h1>
        <p>Gere stills e shots com direção física de câmera, consistência por @Ingredientes e montagem em 24 fps.</p>
      </div>
      <div className="hf-hero-actions">
        <a className="flow-cta-pill" href="#cinema">Começar no Cinema →</a>
        <a className="flow-ghost-pill" href="#flow">Abrir Flow Scenebuilder</a>
      </div>
    </section>
  )
}
