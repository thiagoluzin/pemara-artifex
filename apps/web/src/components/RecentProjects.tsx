import type { DemoProject } from '../types'

interface RecentProjectsProps {
  projects: DemoProject[]
  note: string
  onSelect: (id: string) => void
}

export function RecentProjects({ projects, note, onSelect }: RecentProjectsProps) {
  return (
    <section aria-labelledby="recent-title">
      <div className="section-title">
        <h2 id="recent-title">Projetos recentes</h2>
        <button type="button" className="link" onClick={() => onSelect('__all__')}>
          Ver todos
        </button>
      </div>
      <p className="demo-note">{note}</p>
      <div className="projects">
        {projects.map((project) => (
          <button
            key={project.id}
            type="button"
            className="project-card"
            onClick={() => onSelect(project.id)}
            aria-label={`Abrir projeto ${project.name} (DEMO)`}
          >
            <span className="project-thumb" aria-hidden="true">DEMO</span>
            <span className="project-name">{project.name}</span>
            <span className="project-meta">
              {project.kind} · {project.scenes} cenas · {project.updatedAt}
            </span>
            <span className="demo-badge">DEMO</span>
          </button>
        ))}
      </div>
    </section>
  )
}
