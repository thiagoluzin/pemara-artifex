interface HeroProps {
  title: string
  message: string
}

export function Hero({ title, message }: HeroProps) {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <h1 id="hero-title">
        {title.split(' ').map((word, i) =>
          i === 1 ? <span key={i} className="accent">{word}</span> : word,
        )}
      </h1>
      <p>{message}</p>
      <span className="hero-badge">Fase 00 — Fundação</span>
    </section>
  )
}
