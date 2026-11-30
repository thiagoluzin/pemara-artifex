import { lazy, Suspense, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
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
  IconFlow,
} from './components/icons'
import { DEMO_PROJECTS, MODULES } from './data/demo'
import type { ModuleId } from './types'
import { useWorkspaceResource } from './workspace/api'
import { ProjectLinks, ProjectsView } from './workspace/ProjectsView'
import { ModelsView, ProjectGenerations } from './workspace/GenerationJobs'
import type { Page, ProjectCard, ProjectDetail } from './workspace/types'
import { PROJECT_KINDS, PROJECT_STORAGE_RESULT } from './workspace/types'
import './workspace/workspace.css'
import './workspace/studio-flow.css'

const ProjectWorkspace = lazy(() => import('./workspace/ProjectWorkspace').then(m => ({ default: m.ProjectWorkspace })))
const LibraryView = lazy(() => import('./workspace/LibraryView').then(m => ({ default: m.LibraryView })))
const MusicWorkspace = lazy(() => import('./workspace/MusicWorkspace').then(m => ({ default: m.MusicWorkspace })))
const SonusWorkspace = lazy(() => import('./workspace/SonusWorkspace').then(m => ({ default: m.SonusWorkspace })))
const FlowWorkspace = lazy(() => import('./workspace/FlowWorkspace').then(m => ({ default: m.FlowWorkspace })))

const NAV_ITEMS: NavItem[] = [
  { label: 'Início', icon: <IconHome />, href: '#inicio' },
  { label: 'Cinema', icon: <IconClapper />, href: '#cinema' },
  { label: 'Imago', icon: <IconImage />, href: '#imago' },
  { label: 'Flow', icon: <IconFlow />, href: '#flow' },
  { label: 'Projetos', icon: <IconFolder />, href: '#projetos' },
  { label: 'Galeria Flow', icon: <IconBox />, href: '#avulsos' },
  { label: 'Sonus', icon: <IconAudio />, href: '#sonus' },
  { label: 'Musica', icon: <IconMusic />, href: '#musica' },
  { label: 'Biblioteca', icon: <IconLayers />, href: '#biblioteca' },
  { label: 'Modelos', icon: <IconGrid />, href: '#modelos' },
  { label: 'Perfis', icon: <IconSliders />, href: '#perfis' },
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
  const [homeKind, setHomeKind] = useState<'' | 'film' | 'photo' | 'series'>('')
  const [homeNotice, setHomeNotice] = useState('')
  const [homeChat, setHomeChat] = useState(false)
  const [chatRoute, setChatRoute] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const mainArea = useRef<HTMLElement>(null)
  const hash = useSyncExternalStore(subscribeHash, currentHash)
  const [area, id, panel, clipId, characterId] = hash.split('/')
  const route = area === '#imago' || area === '#cinema' || area === '#flow' || area === '#projetos' || area === '#biblioteca' || area === '#modelos' || area === '#perfis' || area === '#sonus' || area === '#musica' || area === '#avulsos' ? area : '#inicio'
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
  const savedProjects = recent.data?.items.filter(({ project }) =>
    (!homeKind || project.kind === homeKind) &&
    searchKey(`${project.name} ${project.summary} ${PROJECT_KINDS[project.kind]}`).includes(query),
  ) ?? []

  useLayoutEffect(() => {
    if (previousHash.current !== hash) {
      previousHash.current = hash
      const element = visual ? panelHeading.current : mainArea.current
      element?.focus()
    }
  }, [hash, visual])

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
        <main
          ref={mainArea}
          id={route === '#inicio' || visual ? 'inicio' : undefined}
          className={visual ? 'workspace visual-studio' : route === '#inicio' ? `content home-creation${homeChat ? ' with-chat' : ''}` : 'workspace'}
          tabIndex={-1}
        >
          <div className={visual ? 'visual-studio-inner' : 'home-creation-inner'} hidden={route !== '#inicio' && !visual}>
            {visual && (
              <div className="hf-visual-navrow">
                <a className="workspace-back" href={sceneBack ?? '#inicio'}>{sceneBack ? 'Voltar à cena' : 'Voltar ao início'}</a>
              </div>
            )}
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
                <svg className="module-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M5 12h14m-6-6 6 6-6 6" />
                </svg>
              </a>
            </section></>}
            <section className={visual ? 'studio-content' : 'home-chat'}>
              {!visual && (
                <div className="home-chat-bar">
                  <button className="workspace-button" aria-expanded={homeChat} onClick={() => setHomeChat(!homeChat)}>Conversar com o Codex</button>
                  <a className="workspace-button" href="#avulsos">Abrir Galeria Flow</a>
                </div>
              )}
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
                <div className="recent-heading">
                  <div className="flow-home-heading-left">
                    <h2 id="recent-title">Projetos recentes</h2>
                    <div className="flow-home-filters" role="group" aria-label="Filtrar projetos por categoria">
                      {([
                        ['', 'Todos'],
                        ['film', 'Filmes'],
                        ['photo', 'Fotografia'],
                        ['series', 'Séries'],
                      ] as const).map(([key, label]) => (
                        <button
                          key={label}
                          type="button"
                          className={`flow-home-filter${homeKind === key ? ' active' : ''}`}
                          aria-pressed={homeKind === key}
                          onClick={() => setHomeKind(key)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  </div>
                  <a href="#projetos">Ver todos os projetos</a>
                </div>
                {homeNotice && <p className="item-meta" role="status">{homeNotice}</p>}
                {savedProjects.length ? <ProjectLinks
                  gallery
                  items={savedProjects}
                  onFinish={(operation) => {
                    setHomeNotice(PROJECT_STORAGE_RESULT[operation])
                    recent.reload()
                  }}
                  onRefresh={recent.reload}
                /> : <p className="item-meta" role="status">Nenhum projeto encontrado para esta busca.</p>}
              </section>
            ) : <RecentProjects projects={filteredProjects} />)}
          </div>
          {route !== '#inicio' && !visual && (
            <Suspense fallback={<p className="item-meta" role="status">Abrindo estúdio…</p>}>
              {route === '#avulsos' ? <><header className="workspace-header"><div><h1>Galeria avulsa</h1><p className="item-meta">Feed contínuo de shots e criações rápidas fora de projetos</p></div><div className="workspace-actions"><a className="workspace-button hf-action-accent" href="#cinema">+ Novo Shot</a><a className="workspace-button" href="#imago">+ Nova Imagem</a><a className="workspace-button" href="#inicio">Voltar à criação</a></div></header>
                {collection.data && <ProjectGenerations gallery projectId={collection.data.collectionId} />}
                {collection.error && <button type="button" onClick={collection.reload}>Recarregar galeria</button>}</> : route === '#biblioteca' ? <LibraryView key={hash} projectId={projectId} initialKind={libraryKind}
                initialAssetId={libraryAssetId} onChange={recent.reload} />
                : route === '#flow' ? <FlowWorkspace key={projectId} projectId={projectId} onChange={recent.reload} />
                : route === '#musica' ? <MusicWorkspace key={projectId} projectId={projectId} />
                : route === '#modelos' || route === '#perfis' ? <ModelsView profilesOnly={route === '#perfis'} /> : route === '#sonus' ? <SonusWorkspace projectId={projectId} />
                : projectId ? <ProjectWorkspace key={hash}
                  projectId={projectId} initialScene={panel === 'cena' && clipId && ID.test(clipId) ? clipId : undefined} initialTimeline={timelineLink} initialRepair={repairLink} initialClipId={repairClipId} onChange={recent.reload} />
                  : <ProjectsView search={searchValue} onChange={recent.reload} />}
            </Suspense>
          )}
        </main>
      </div>
    </div>
  )
}
