import { useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { Sidebar } from './components/Sidebar'
import type { NavItem } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { RemoteSessionNotice } from './components/RemoteSessionNotice'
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
  IconMusic,
} from './components/icons'
import { DEMO_PROJECTS, MODULES } from './data/demo'
import type { ModuleId } from './types'
import { useWorkspaceResource } from './workspace/api'
import { ProjectLinks, ProjectsView } from './workspace/ProjectsView'
import { ProjectWorkspace } from './workspace/ProjectWorkspace'
import { LibraryView } from './workspace/LibraryView'
import { MusicWorkspace } from './workspace/MusicWorkspace'
import { SonusWorkspace } from './workspace/SonusWorkspace'
import { ModelsView, ProjectGenerations } from './workspace/GenerationJobs'
import type { Page, ProjectCard, ProjectDetail } from './workspace/types'
import { PROJECT_KINDS } from './workspace/types'
import './workspace/workspace.css'

const NAV_ITEMS: NavItem[] = [
  { label: 'Início', icon: <IconHome />, href: '#inicio' },
  { label: 'Projetos', icon: <IconFolder />, href: '#projetos' },
  { label: 'Musica', icon: <IconMusic />, href: '#musica' },
  { label: 'Sonus', icon: <IconAudio />, href: '#sonus' },
  { label: 'Biblioteca', icon: <IconLayers />, href: '#biblioteca' },
  { label: 'Modelos', icon: <IconGrid />, href: '#modelos' },
  { label: 'Perfis', icon: <IconSliders />, href: '#perfis' },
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
  const [homeChat, setHomeChat] = useState(false)
  const [chatRoute, setChatRoute] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const mainArea = useRef<HTMLElement>(null)
  const hash = useSyncExternalStore(subscribeHash, currentHash)
  const [area, id, panel, clipId, characterId] = hash.split('/')
  const route = area === '#imago' || area === '#cinema' || area === '#projetos' || area === '#biblioteca' || area === '#modelos' || area === '#perfis' || area === '#sonus' || area === '#musica' || area === '#avulsos' ? area : '#inicio'
  const projectId = id && ID.test(id) ? id : undefined
  const visual = route === '#cinema' || route === '#imago'
  const visualModule = route === '#imago' ? 'imago' : 'cinema'
  const linkedAsset = visual && projectId && panel && ID.test(panel) ? panel : undefined
  const castLink = route === '#cinema' && panel === 'elenco'
  const sceneLink = route === '#cinema' && panel === 'cena'
  const sceneId = sceneLink && clipId && ID.test(clipId) ? clipId : undefined
  const cast = useWorkspaceResource<{name:string; appearance:string; scene:string; direction:string; wardrobe:string; referenceAssetIds:string[]}>(
    castLink && projectId && ID.test(clipId ?? '') && ID.test(characterId ?? '') ? `/v1/projects/${projectId}/cinema/scenes/${clipId}/characters/${characterId}` : null)
  const sceneProject = useWorkspaceResource<ProjectDetail>(projectId && sceneId ? `/v1/projects/${projectId}` : null)
  const scene = sceneProject.data?.project.archivedAt ? undefined : sceneProject.data?.scenes.find(item =>
    item.id === sceneId && !item.archivedAt && !sceneProject.data?.episodes.find(episode => episode.id === item.episodeId)?.archivedAt)
  const sceneBrief = sceneLink && scene ? { scene: scene.title, direction: scene.direction } : undefined
  const [sceneWidth, sceneHeight] = (sceneProject.data?.project.aspectRatio ?? '16:9').split(':').map(Number)
  const sceneBack = projectId && sceneId ? `#projetos/${projectId}/cena/${sceneId}` : undefined
  const repairLink = route === '#projetos' && panel === 'corrigir-fundo'
  const repairClipId = repairLink && clipId && ID.test(clipId) ? clipId : undefined
  const timelineLink = route === '#projetos' && panel === 'timeline'
  const collection = useWorkspaceResource<{ collectionId: string }>(route === '#avulsos' ? '/v1/quick' : null)
  const libraryKind = route === '#biblioteca' && (panel === 'audio' || panel === 'video' || panel === 'image') ? panel : undefined
  const libraryAssetId = libraryKind && clipId && ID.test(clipId) ? clipId : undefined
  const previousHash = useRef(hash)
  const recent = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?limit=6')
  const query = searchKey(searchValue)
  const filteredProjects = DEMO_PROJECTS.filter((project) => searchKey(`${project.name} ${project.kind}`).includes(query))
  const savedProjects = recent.data?.items.filter(({ project }) => searchKey(`${project.name} ${project.summary} ${PROJECT_KINDS[project.kind]}`).includes(query)) ?? []

  useLayoutEffect(() => {
    if (previousHash.current !== hash) {
      previousHash.current = hash
      const element = visual ? panelHeading.current : route === '#inicio' ? document.getElementById('inicio') : mainArea.current
      element?.focus()
    }
  }, [hash, route, visual])

  function openModule(module: ModuleId) {
    setChatRoute('')
    window.location.hash = '#' + module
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
      <RemoteSessionNotice />
      <div className="app-body">
        <Sidebar items={NAV_ITEMS} activeHref={route} menuOpen={menuOpen} onNavigate={() => setMenuOpen(false)} />
        <main id="inicio" className={visual ? 'workspace visual-studio' : 'content home-creation'} hidden={route !== '#inicio' && !visual} tabIndex={-1}>
          {visual && <a className="workspace-back" href={sceneBack ?? '#inicio'}>{sceneBack ? 'Voltar à cena' : 'Voltar ao início'}</a>}
          {!visual && <><Hero />

          <section className="modules" aria-label="Módulos de criação">
            {MODULES.map((module) => (
              <ModuleCard
                key={module.id}
                module={module}
                active={false}
                onSelect={openModule}
                icon={MODULE_ICONS[module.id]}
              />
            ))}
            <a className="module-card" href="#musica">
              <span className="module-icon"><IconMusic /></span>
              <span className="module-copy"><span className="module-title">Musica</span>
                <span className="module-description">Composição, arranjos e faixas originais</span></span>
            </a>
          </section></>}
          <section className={visual ? 'studio-content' : 'home-chat'}>
            {!visual && <button className="workspace-button" aria-expanded={homeChat} onClick={() => setHomeChat(!homeChat)}>Conversar com o Codex</button>}
            <div hidden={!visual && !homeChat}>
              {castLink && !cast.data ? <p role="status">{cast.error ?? (cast.loading ? 'Carregando ficha da cena…' : 'Ficha de cena indisponível.')}</p> :
              sceneLink && !scene ? <p role="status">{sceneProject.error ?? (sceneProject.loading ? 'Carregando cena…' : 'Cena indisponível.')}</p> :
              <CreatePanel key={linkedAsset || projectId && visual ? hash : 'creation'} module={visual ? visualModule : activeModule} initialBrief={cast.data ?? sceneBrief}
                sceneId={sceneId} cameraPlan={scene?.cameraPlan} initialOrientation={sceneWidth < sceneHeight ? 'portrait' : 'landscape'}
                direct={visual && chatRoute !== hash} setDirect={on => visual ? setChatRoute(on ? '' : hash) : openModule(activeModule)}
                headingRef={panelHeading} initialProject={visual ? projectId : undefined} initialAsset={linkedAsset} initialMask={area === '#imago' && linkedAsset && clipId && ID.test(clipId) ? clipId : undefined} />}
            </div>
          </section>
          {!visual && (recent.data?.items.length ? (
            <section id="projetos" className="recent-projects" tabIndex={-1} aria-labelledby="recent-title">
              <div className="recent-heading"><h2 id="recent-title">Projetos recentes</h2><a href="#projetos">Ver projetos</a></div>
              {savedProjects.length ? <ProjectLinks items={savedProjects} /> : <p className="item-meta" role="status">Nenhum projeto encontrado para esta busca.</p>}
            </section>
          ) : <RecentProjects projects={filteredProjects} />)}
        </main>
        {route !== '#inicio' && !visual && <main className="workspace" ref={mainArea} tabIndex={-1}>
          {route === '#avulsos' ? <><header className="workspace-header"><h1>Galeria avulsa</h1><a href="#inicio">Voltar à criação</a></header>
            {collection.data && <ProjectGenerations gallery projectId={collection.data.collectionId} />}
            {collection.error && <button type="button" onClick={collection.reload}>Recarregar galeria</button>}</> : route === '#biblioteca' ? <LibraryView key={hash} projectId={projectId} initialKind={libraryKind}
            initialAssetId={libraryAssetId} onChange={recent.reload} />
            : route === '#musica' ? <MusicWorkspace key={projectId} projectId={projectId} />
            : route === '#modelos' || route === '#perfis' ? <ModelsView profilesOnly={route === '#perfis'} /> : route === '#sonus' ? <SonusWorkspace projectId={projectId} />
            : projectId ? <ProjectWorkspace key={hash}
              projectId={projectId} initialScene={panel === 'cena' && clipId && ID.test(clipId) ? clipId : undefined} initialTimeline={timelineLink} initialRepair={repairLink} initialClipId={repairClipId} onChange={recent.reload} />
              : <ProjectsView search={searchValue} onChange={recent.reload} />}
        </main>}
      </div>
    </div>
  )
}
