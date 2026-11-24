import { useRef, useState } from 'react'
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
import { DEMO_PROJECTS, MODULES } from './data/demo'
import type { ModuleId } from './types'

const NAV_ITEMS: NavItem[] = [
  { label: 'Início', icon: <IconHome />, href: '#inicio' },
  { label: 'Projetos', icon: <IconFolder />, href: '#projetos' },
  { label: 'Biblioteca', icon: <IconLayers /> },
  { label: 'Modelos', icon: <IconGrid /> },
  { label: 'Perfis', icon: <IconSliders /> },
  { label: 'Recursos', icon: <IconBox /> },
]

const MODULE_ICONS: Record<ModuleId, ReactNode> = {
  cinema: <IconClapper />,
  imago: <IconImage />,
  sonus: <IconAudio />,
}

function searchKey(value: string) {
  return value.trim().normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
}

export function App() {
  const [activeModule, setActiveModule] = useState<ModuleId>('cinema')
  const [searchValue, setSearchValue] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const query = searchKey(searchValue)
  const filteredProjects = DEMO_PROJECTS.filter((project) => searchKey(`${project.name} ${project.kind}`).includes(query))

  function openModule(module: ModuleId) {
    setActiveModule(module)
    panelHeading.current?.focus()
  }

  return (
    <div className="app">
      <TopBar
        searchValue={searchValue}
        onSearchChange={setSearchValue}
        onSearchSubmit={() => document.getElementById('projetos')?.focus()}
        menuOpen={menuOpen}
        onMenuToggle={() => setMenuOpen((open) => !open)}
      />
      <div className="app-body">
        <Sidebar items={NAV_ITEMS} menuOpen={menuOpen} onNavigate={() => setMenuOpen(false)} />
        <main id="inicio" className="content" tabIndex={-1}>
          <Hero />

          <section className="modules" aria-label="Módulos de criação">
            {MODULES.map((module) => (
              <ModuleCard
                key={module.id}
                module={module}
                active={activeModule === module.id}
                onSelect={openModule}
                icon={MODULE_ICONS[module.id]}
              />
            ))}
          </section>

          <CreatePanel module={activeModule} onModuleChange={setActiveModule} headingRef={panelHeading} />
          <RecentProjects projects={filteredProjects} />
        </main>
      </div>
    </div>
  )
}
