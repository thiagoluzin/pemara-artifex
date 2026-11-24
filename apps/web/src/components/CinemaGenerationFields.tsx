import { apiUrl, useWorkspaceResource } from '../workspace/api'
import type { Asset, Page, ProjectCard } from '../workspace/types'
import type { CinemaConsent } from '../workspace/generation'

export type CinemaDraft = Omit<CinemaConsent, 'userApproval' | 'automaticRetakes'>

export const EMPTY_CINEMA: CinemaDraft = {
  projectId: '', firstFrameAssetId: '', lastFrameAssetId: '', contentKind: 'live_action',
}

export function CinemaGenerationFields({ value, onChange, guideReady }: {
  value: CinemaDraft
  onChange: (value: CinemaDraft) => void
  guideReady?: boolean
}) {
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?limit=100')
  const frames = useWorkspaceResource<Page<Asset>>(value.projectId ? apiUrl('/v1/assets', { projectId: value.projectId, kind: 'image', limit: 100 }) : null)
  const videos = useWorkspaceResource<Page<Asset>>(value.projectId ? apiUrl('/v1/assets', { projectId: value.projectId, kind: 'video', limit: 100 }) : null)
  const eligible = frames.data?.items.filter((asset) => asset.width && asset.height && Math.abs(asset.width / asset.height - 16 / 9) <= 0.03) ?? []

  return <>
    <label className="field">Projeto do vídeo
      <select value={value.projectId} onChange={(event) => onChange({ ...EMPTY_CINEMA, projectId: event.target.value, contentKind: value.contentKind, pacing: value.pacing })}>
        <option value="">Selecione o projeto</option>
        {projects.data?.items.map(({ project }) => <option key={project.id} value={project.id}>{project.name}</option>)}
      </select>
    </label>
    {projects.error && <button type="button" className="text-button" onClick={projects.reload}>Recarregar projetos</button>}
    {projects.data?.items.length === 0 && <a className="text-button" href="#projetos">Criar projeto</a>}
    {value.projectId && <>
      <label className="field">Quadro de abertura
        <select value={value.firstFrameAssetId} onChange={(event) => onChange({ ...value, firstFrameAssetId: event.target.value })}>
          <option value="">Selecione da biblioteca</option>
          {eligible.map((asset) => <option key={asset.id} value={asset.id} disabled={asset.id === value.lastFrameAssetId || asset.id === value.guide?.assetId}>{asset.filename}</option>)}
        </select>
      </label>
      <label className="field">Quadro final
        <select value={value.lastFrameAssetId} onChange={(event) => onChange({ ...value, lastFrameAssetId: event.target.value })}>
          <option value="">Selecione da biblioteca</option>
          {eligible.map((asset) => <option key={asset.id} value={asset.id} disabled={asset.id === value.firstFrameAssetId || asset.id === value.guide?.assetId}>{asset.filename}</option>)}
        </select>
      </label>
      {frames.error && <button type="button" className="text-button" onClick={frames.reload}>Recarregar quadros</button>}
      {frames.data && eligible.length === 0 && <a className="text-button" href={`#biblioteca/${value.projectId}`}>Importar quadros 16:9</a>}
      <label className="field">Tipo de produção
        <select value={value.contentKind} onChange={(event) => onChange({ ...value, contentKind: event.target.value as CinemaDraft['contentKind'] })}>
          <option value="live_action">Live action</option><option value="mixed">Mista</option><option value="animation">Animação</option>
        </select>
      </label>
      {!!videos.data?.items.some((asset) => asset.width === 1088 && asset.height === 608) && <label className="field">Take existente para revisar (opcional)
        <select value={value.candidateAssetId ?? ''} onChange={(event) => onChange({ ...value, candidateAssetId: event.target.value || undefined })}>
          <option value="">Gerar a partir dos quadros</option>
          {videos.data.items.filter((asset) => asset.width === 1088 && asset.height === 608).map((asset) => <option key={asset.id} value={asset.id}>{asset.filename}</option>)}
        </select>
      </label>}
    </>}
    <details className="advanced">
      <summary>Avançado</summary>
      <label className="field">Ritmo da cena
        <select value={value.pacing ?? 'continuous'} onChange={(event) => onChange({ ...value, pacing: event.target.value as CinemaDraft['pacing'] })}>
          <option value="continuous">Encurtar trechos parados</option>
          <option value="preserve_holds">Preservar pausas planejadas</option>
        </select>
      </label>
      {value.projectId && (guideReady || value.guide) && <label className="field">Quadro intermediário (experimental)
        <select value={value.guide?.assetId ?? ''} onChange={(event) => onChange({ ...value, guide: event.target.value ? { assetId: event.target.value, frame: value.guide?.frame ?? 62 } : undefined })}>
          <option value="">Usar abertura e encerramento</option>
          {eligible.filter((asset) => asset.id !== value.firstFrameAssetId && asset.id !== value.lastFrameAssetId).map((asset) =>
            <option key={asset.id} value={asset.id}>{asset.filename}</option>)}
        </select>
      </label>}
      {value.guide && <label className="field">Posição do guia no take (quadro 1 a 122)
        <input type="number" min={1} max={122} step={1} value={value.guide.frame}
          onChange={(event) => {
            const frame = event.currentTarget.valueAsNumber
            if (value.guide && Number.isInteger(frame) && frame >= 1 && frame <= 122) {
              onChange({ ...value, guide: { ...value.guide, frame } })
            }
          }} />
        <span className="item-meta">{(value.guide.frame / 24).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} s no perfil de 24 fps</span>
      </label>}
      {value.guide && !guideReady && <p className="panel-note">O perfil local de quadro intermediário está indisponível.</p>}
    </details>
  </>
}
