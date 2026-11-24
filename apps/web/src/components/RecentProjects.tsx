import type { DemoProject } from '../types'

const shortDate = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeZone: 'UTC' })

export function RecentProjects({ projects }: { projects: DemoProject[] }) {
  return (
    <section id="projetos" className="recent-projects" tabIndex={-1} aria-labelledby="recent-title">
      <div className="recent-heading"><h2 id="recent-title">Projetos recentes</h2><a href="#projetos">Criar projeto</a></div>
      {projects.length === 0 && <p className="project-meta" role="status">Nenhum projeto de exemplo encontrado.</p>}
      <div className="projects">
        {projects.map((project) => (
          <details key={project.id} className="project-card">
            <summary>
              <img className="project-thumb" src={project.thumbnail} alt="" width={576} height={288} />
              <span className="project-summary">
                <span className="demo-badge">DEMO</span>
                <span className="project-name">{project.name}</span>
                <span className="project-meta">{project.kind} · {project.scenes} cenas</span>
              </span>
            </summary>
            <p className="project-meta">{project.description}</p>
            <time className="project-meta" dateTime={project.updatedAt}>{shortDate.format(new Date(project.updatedAt))}</time>
          </details>
        ))}
      </div>
    </section>
  )
}
