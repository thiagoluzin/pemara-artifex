import { useState } from 'react'
import type { ReactNode } from 'react'
import { Sidebar } from './components/Sidebar'
import type { NavItem } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { Hero } from './components/Hero'
import { ModuleCard } from './components/ModuleCard'
import { RecentProjects } from './components/RecentProjects'
import { CreatePanel } from './components/CreatePanel'
import {
  IconHome,
  IconFolder,
  IconLayers,
  IconGrid,
  IconSliders,
  IconBox,
  IconClapper,
  IconImage,
  IconAudio,
} from './components/icons'
import { DEMO_PROJECTS, DEMO_PROJECTS_NOTE, MODULES } from './data/demo'
import type { ModuleId } from './types'

const NAV_ITEMS: NavItem[] = [
  { id: 'inicio', label: 'Início', icon: <IconHome /> },
  { id: 'projetos', label: 'Projetos', icon: <IconFolder /> },
  { id: 'biblioteca', label: 'Biblioteca', icon: <IconLayers /> },
  { id: 'modelos', label: 'Modelos', icon: <IconGrid /> },
  { id: 'perfis', label: 'Perfis', icon: <IconSliders /> },
  { id: 'recursos', label: 'Recursos', icon: <IconBox /> },
]

const MODULE_ICONS: Record<ModuleId, ReactNode> = {
  cinema: <IconClapper />,
  imago: <IconImage />,
  sonus: <IconAudio />,
}

export function App() {
  const [activeNav, setActiveNav] = useState('inicio')
  const [activeModule, setActiveModule] = useState<ModuleId>('cinema')
  const [searchValue, setSearchValue] = useState('')
  const [selectedProject, setSelectedProject] = useState<string | null>(null)

  return (
    <div className="app">
      <TopBar searchValue={searchValue} onSearchChange={setSearchValue} />
      <div className="app-body">
        <Sidebar items={NAV_ITEMS} activeId={activeNav} onSelect={setActiveNav} />
        <main className="content" aria-label="Conteúdo principal">
          <Hero
            title="PEMARA ARTIFEX"
            message="Estúdio criativo local-first. Escolha Cinema, Imago ou Sonus para começar — sem conceitos de IA técnica."
          />

          <section className="modules" aria-label="Módulos de criação">
            {MODULES.map((module) => (
              <ModuleCard
                key={module.id}
                module={module}
                active={activeModule === module.id}
                onSelect={setActiveModule}
                icon={MODULE_ICONS[module.id]}
              />
            ))}
          </section>

          <div className="content-grid">
            <RecentProjects
              projects={DEMO_PROJECTS}
              note={DEMO_PROJECTS_NOTE}
              onSelect={(id) => setSelectedProject(id === '__all__' ? null : id)}
            />
            <CreatePanel module={activeModule} onModuleChange={setActiveModule} />
          </div>

          {selectedProject && (
            <p className="demo-note" role="status">
              Projeto selecionado: <strong>{selectedProject}</strong> (DEMO).
            </p>
          )}
        </main>
      </div>
    </div>
  )
}

