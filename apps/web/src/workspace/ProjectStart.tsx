import { StudioActions } from '../components/ModuleCard'
import { IconAudio, IconLayers } from '../components/icons'
import { apiUrl, useWorkspaceResource } from './api'
import { Feedback } from './Shared'
import { ASSET_KINDS } from './types'
import type { Asset, Page } from './types'

export function ProjectStart({ projectId }: { projectId: string }) {
  const files = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId, limit: 6 }))
  return <>
    <StudioActions projectId={projectId} />
    <Feedback loading={files.loading} error={files.error} onRetry={files.reload} />
    {files.data && (files.data.items.length ? <section className="project-recent" aria-label="Arquivos recentes">
      <h2>Arquivos recentes</h2>
      <ul className="asset-grid">
        {files.data.items.map(file => <li key={file.id}>
          <a className="asset-card" href={`#biblioteca/${projectId}/${file.kind}/${file.id}`}>
            <span className="asset-cover">
              {file.thumbnailUrl ? <img src={file.thumbnailUrl} alt="" loading="lazy" width="384" height="216" />
                : file.kind === 'audio' ? <IconAudio /> : <IconLayers />}
            </span>
            <strong>{file.filename}</strong>
            <span className="item-meta">{ASSET_KINDS[file.kind]}</span>
          </a>
        </li>)}
      </ul>
    </section> : <p className="item-meta">
      Para organizar o roteiro em episódios, cenas e takes, abra <strong>Estrutura</strong>.
    </p>)}
  </>
}
