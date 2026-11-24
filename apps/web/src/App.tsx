import { useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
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
import { useWorkspaceResource } from './workspace/api'
import { ProjectLinks, ProjectsView } from './workspace/ProjectsView'
import { ProjectWorkspace } from './workspace/ProjectWorkspace'
import { LibraryView } from './workspace/LibraryView'
import { SonusWorkspace } from './workspace/SonusWorkspace'
import { ModelsView } from './workspace/GenerationJobs'
import type { Page, ProjectCard } from './workspace/types'
import { PROJECT_KINDS } from './workspace/types'
import './workspace/workspace.css'

const NAV_ITEMS: NavItem[] = [
  { label: 'Início', icon: <IconHome />, href: '#inicio' },
  { label: 'Projetos', icon: <IconFolder />, href: '#projetos' },
  { label: 'Sonus', icon: <IconAudio />, href: '#sonus' },
  { label: 'Biblioteca', icon: <IconLayers />, href: '#biblioteca' },
  { label: 'Modelos', icon: <IconGrid />, href: '#modelos' },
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

const currentHash = () => window.location.hash || '#inicio'
function subscribeHash(change: () => void) {
  window.addEventListener('hashchange', change)
  return () => window.removeEventListener('hashchange', change)
}
const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

export function App() {
  const [activeModule, setActiveModule] = useState<ModuleId>('cinema')
  const [searchValue, setSearchValue] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const mainArea = useRef<HTMLElement>(null)
  const hash = useSyncExternalStore(subscribeHash, currentHash)
  const [area, id, panel, clipId] = hash.split('/')
  const route = area === '#projetos' || area === '#biblioteca' || area === '#modelos' || area === '#sonus' ? area : '#inicio'
  const projectId = id && ID.test(id) ? id : undefined
  const repairLink = route === '#projetos' && panel === 'corrigir-fundo'
  const repairClipId = repairLink && clipId && ID.test(clipId) ? clipId : undefined
  const timelineLink = route === '#projetos' && panel === 'timeline'
  const audioLibrary = route === '#biblioteca' && panel === 'audio'
  const libraryAssetId = audioLibrary && clipId && ID.test(clipId) ? clipId : undefined
  const previousHash = useRef(hash)
  const recent = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?limit=6')
  const query = searchKey(searchValue)
  const filteredProjects = DEMO_PROJECTS.filter((project) => searchKey(`${project.name} ${project.kind}`).includes(query))
  const savedProjects = recent.data?.items.filter(({ project }) => searchKey(`${project.name} ${project.summary} ${PROJECT_KINDS[project.kind]}`).includes(query)) ?? []

  useLayoutEffect(() => {
    if (previousHash.current !== hash) {
      previousHash.current = hash
      const element = route === '#inicio' ? document.getElementById('inicio') : mainArea.current
      element?.focus()
    }
  }, [hash, route])

  function openModule(module: ModuleId) {
    setActiveModule(module)
    panelHeading.current?.focus()
  }

  return (
    <div className="app">
      <TopBar
        searchValue={searchValue}
        onSearchChange={setSearchValue}
        onSearchSubmit={() => {
          if (route === '#inicio') document.getElementById('projetos')?.focus()
          else if (route !== '#projetos' || projectId) window.location.hash = '#projetos'
          else mainArea.current?.focus()
        }}
        menuOpen={menuOpen}
        onMenuToggle={() => setMenuOpen((open) => !open)}
      />
      <div className="app-body">
        <Sidebar items={NAV_ITEMS} activeHref={route} menuOpen={menuOpen} onNavigate={() => setMenuOpen(false)} />
        <main id="inicio" className="content" hidden={route !== '#inicio'} tabIndex={-1}>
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
          {recent.data?.items.length ? (
            <section id="projetos" className="recent-projects" tabIndex={-1} aria-labelledby="recent-title">
              <div className="recent-heading"><h2 id="recent-title">Projetos recentes</h2><a href="#projetos">Ver projetos</a></div>
              {savedProjects.length ? <ProjectLinks items={savedProjects} /> : <p className="item-meta" role="status">Nenhum projeto encontrado para esta busca.</p>}
            </section>
          ) : <RecentProjects projects={filteredProjects} />}
        </main>
        {route !== '#inicio' && <main className="workspace" ref={mainArea} tabIndex={-1}>
          {route === '#biblioteca' ? <LibraryView key={hash} projectId={projectId} initialKind={audioLibrary ? 'audio' : undefined}
            initialAssetId={libraryAssetId} onChange={recent.reload} />
            : route === '#modelos' ? <ModelsView /> : route === '#sonus' ? <SonusWorkspace projectId={projectId} />
            : projectId ? <ProjectWorkspace key={hash}
              projectId={projectId} initialTimeline={timelineLink} initialRepair={repairLink} initialClipId={repairClipId} onChange={recent.reload} />
              : <ProjectsView search={searchValue} onChange={recent.reload} />}
        </main>}
      </div>
    </div>
  )
}
