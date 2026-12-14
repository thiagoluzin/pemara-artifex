import type { ReactNode } from 'react'
import type { ModuleId } from '../types'
import { IconAudio, IconClapper, IconFlow, IconImage, IconLayers, IconMusic } from './icons'

interface ModuleCardProps {
  title: string
  hint: string
  href: string
  onSelect?: () => void
  icon: ReactNode
}

function ModuleCard({ title, hint, href, onSelect, icon }: ModuleCardProps) {
  const content = <>
      <span className="module-icon" aria-hidden="true">{icon}</span>
      <span className="module-copy">
        <span className="module-title">{title}</span>
        <span className="module-description">{hint}</span>
      </span>
      <svg className="module-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M5 12h14m-6-6 6 6-6 6" />
      </svg>
  </>
  return onSelect
    ? <button className="module-card" type="button" onClick={onSelect}>{content}</button>
    : <a className="module-card" href={href} aria-label={title}>{content}</a>
}

export function StudioActions({ projectId, onSelect, hasComposer }: { hasComposer?: boolean; projectId?: string; onSelect?: (id: ModuleId) => void }) {
  const scope = projectId ? '/' + projectId : ''
  const open = (id: ModuleId) => onSelect ? () => onSelect(id) : undefined
  return <section className={'modules studio-actions' + (hasComposer ? ' start-shortcuts' : '')} aria-label={projectId ? 'Criar neste projeto' : 'Módulos de criação'}>
    {!hasComposer && <ModuleCard title="Criar vídeo" hint="Escreva sua ideia e, se quiser, inclua uma foto" icon={<IconClapper />}
      href={'#cinema' + scope} onSelect={open('cinema')} />}
    <ModuleCard title="Continuar vídeo" hint="Do computador ou das suas criações" href={'#biblioteca' + scope + '/continuar'}
      icon={<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round">
        <path d="M3 12a9 9 0 1 1 3 6.7M3 18v-6h6"/><path d="m11 8 5 4-5 4z"/>
      </svg>} />
    <ModuleCard title={projectId ? 'Abrir montagem' : 'Montar filme'} hint="Juntar fotos, vídeos e sons" href={'#flow' + scope} icon={<IconFlow />} />
    <ModuleCard title="Criar imagem" hint="Criar ou editar uma foto" icon={<IconImage />}
      href={'#imago' + scope} onSelect={open('imago')} />
    <ModuleCard title="Criar áudio" hint="Narrar texto ou sonorizar vídeo" icon={<IconAudio />}
      href={'#sonus' + scope} onSelect={open('sonus')} />
    {projectId
      ? <ModuleCard title="Mídia do projeto" hint="Importar e ver arquivos" href={'#biblioteca' + scope} icon={<IconLayers />} />
      : <ModuleCard title="Compor música" hint="Composição e arranjos" href="#musica" icon={<IconMusic />} />}
  </section>
}
