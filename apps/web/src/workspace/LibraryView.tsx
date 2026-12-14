import { StartWithFiles } from './StartWithFiles'
import { useLayoutEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { IconAudio, IconImage, IconLayers } from '../components/icons'
import { MediaLightbox } from '../components/MediaLightbox'
import type { LightboxItem } from '../components/MediaLightbox'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import { AssetStorageActions } from './AssetStorageActions'
import { ContinueVideo } from './ContinueVideo'
import type { AssetStorageOperation } from './AssetStorageActions'
import { Feedback, PageControls } from './Shared'
import { ASSET_KINDS } from './types'
import type { Asset, Page, ProjectCard, ProjectDetail } from './types'

const ACCEPTED = '.png,.jpeg,.jpg,.webp,.mp4,.wav,.mp3'
const MAX_BYTES = 256 * 1024 * 1024
const BYTE_FORMAT = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
const ASSET_STORAGE_RESULT: Record<AssetStorageOperation, string> = {
  archive: 'Mídia arquivada.',
  restore: 'Mídia restaurada.',
  delete: 'Mídia apagada definitivamente.',
}

function sizeLabel(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  return bytes < 1024 ** 2 ? `${BYTE_FORMAT.format(bytes / 1024)} KiB` : `${BYTE_FORMAT.format(bytes / 1024 ** 2)} MiB`
}

function AssetPreview({ asset, disabled, onFinish, onRefresh, continuing, projectName }: {
  continuing?: boolean; projectName?: string
  asset: Asset; disabled?: boolean; onFinish: (operation: AssetStorageOperation, assetId: string) => void; onRefresh: () => void
}) {
  const [unavailable, setUnavailable] = useState(false)
  const [inspect, setInspect] = useState<LightboxItem | null>(null)
  const preview = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    if (continuing) {
      preview.current?.focus({ preventScroll: true })
      preview.current?.scrollIntoView({ block: 'start' })
    }
  }, [continuing])
  const failed = () => setUnavailable(true)
  const lightboxItem: LightboxItem | null = !unavailable && asset.previewUrl && (asset.kind === 'image' || asset.kind === 'video') ? {
    kind: asset.kind,
    title: asset.filename,
    previewUrl: asset.previewUrl,
    posterUrl: asset.thumbnailUrl ?? undefined,
    width: asset.width ?? undefined,
    height: asset.height ?? undefined,
    durationSeconds: asset.durationSeconds ?? undefined,
    sha256: asset.sha256,
    downloadName: asset.filename,
    animateHref: asset.kind === 'image' && !asset.archivedAt ? `#cinema/${asset.projectId}/${asset.id}` : undefined,
    referenceHref: asset.kind === 'image' && !asset.archivedAt ? `#imago/${asset.projectId}/${asset.id}` : undefined,
  } : null
  return (
    <section className={`workspace-panel asset-preview${continuing ? ' continuation-preview' : ''}`} aria-label="Arquivo selecionado" ref={preview} tabIndex={-1}>
      <h2>{asset.filename}</h2>
      {continuing && projectName && <p className="item-meta">{projectName}</p>}
      {asset.kind === 'video' && asset.projectId && !asset.archivedAt && !disabled && <>
        <ContinueVideo videoId={asset.id} projectId={asset.projectId} />
        <a className="workspace-button" href={'#flow/' + asset.projectId + '/' + asset.id}>Juntar com outro vídeo</a>
        <p className="item-meta">Prepara um novo trecho a partir da última imagem. O vídeo original continua separado até a montagem.</p>
      </>}
      {!unavailable && asset.previewUrl && asset.kind === 'image' && <img src={asset.previewUrl} alt={asset.filename} onError={failed} />}
      {!unavailable && asset.previewUrl && asset.kind === 'video' && <video aria-label={asset.filename} src={asset.previewUrl}
        poster={asset.thumbnailUrl ?? undefined} controls preload="metadata" onError={failed} />}
      {!unavailable && asset.previewUrl && asset.kind === 'audio' && <audio aria-label={asset.filename} src={asset.previewUrl} controls preload="metadata" onError={failed} />}
      {(unavailable || !asset.previewUrl) && <p className="workspace-empty">Prévia indisponível para este arquivo.</p>}
      {continuing && disabled && <p className="item-meta">Restaure o projeto antes de continuar.</p>}
      {!continuing && <div className="workspace-actions">
        {lightboxItem && <button type="button" className="workspace-button" onClick={() => setInspect(lightboxItem)}>Ampliar</button>}
        {!unavailable && asset.previewUrl && <a className="workspace-button" href={asset.previewUrl} download={asset.filename}>Baixar</a>}
        {asset.kind === 'image' && !asset.archivedAt && <>
          <a className="workspace-button" href={`#cinema/${asset.projectId}/${asset.id}`}>Animar no Cinema</a>
          <a className="workspace-button" href={`#imago/${asset.projectId}/${asset.id}`}>Usar como referência</a>
        </>}
        <AssetStorageActions asset={asset} disabled={disabled} onFinish={onFinish} onRefresh={onRefresh} />
      </div>}
      {!continuing && <dl className="asset-metadata">
        <dt>Tipo</dt><dd>{ASSET_KINDS[asset.kind]} · {asset.mime}{asset.archivedAt ? ' · Arquivada' : ''}</dd>
        <dt>Tamanho</dt><dd>{sizeLabel(asset.sizeBytes)}</dd>
        {asset.width !== null && asset.height !== null && <><dt>Dimensões</dt><dd>{asset.width} × {asset.height}</dd></>}
        {asset.durationSeconds !== null && <><dt>Duração</dt><dd>{BYTE_FORMAT.format(asset.durationSeconds)} s</dd></>}
        <dt>SHA-256</dt><dd><code>{asset.sha256}</code></dd>
      </dl>}
      <MediaLightbox item={inspect} onClose={() => setInspect(null)} />
    </section>
  )
}

export function LibraryView({ projectId, initialKind, initialAssetId, continuing, onChange }: {
  projectId?: string; initialKind?: 'audio' | 'video' | 'image'; initialAssetId?: string; continuing?: boolean; onChange: () => void
}) {
  const quick = useWorkspaceResource<{collectionId: string}>('/v1/quick')
  const gallery = quick.data?.collectionId
  const [onlyGallery, setOnlyGallery] = useState(false)
  const [kind, setKind] = useState(initialKind ?? '')
  const [archived, setArchived] = useState(false)
  const [cursor, setCursor] = useState<string>()
  const [selection, setSelection] = useState(initialAssetId)
  const [showImport, setShowImport] = useState(!!continuing && !!projectId)
  const [file, setFile] = useState<File>()
  const [receipt, setReceipt] = useState<Asset>()
  const [notice, setNotice] = useState('')
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?status=all&limit=100')
  const projectChoices = projects.data?.items.map(({ project }) => project) ?? []
  const listedProject = projectChoices.find((project) => project.id === projectId)
  const opened = useWorkspaceResource<ProjectDetail>(projectId && !projects.loading && !listedProject ? `/v1/projects/${projectId}` : null)
  const resource = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: onlyGallery ? gallery : projectId, kind, cursor, status: archived ? 'archived' : 'active' }))
  const linked = useWorkspaceResource<Asset>(projectId && initialAssetId && initialAssetId === selection ? `/v1/assets/${initialAssetId}` : null)
  const action = useWorkspaceAction()
  const asset = resource.data?.items.find((item) => item.id === selection)
    ?? (!archived && receipt && receipt.id === selection && (!kind || kind === receipt.kind) ? receipt : undefined)
    ?? (linked.data && linked.data.projectId === projectId && (!kind || linked.data.kind === kind) && (!!linked.data.archivedAt === archived) ? linked.data : undefined)
  const currentProject = listedProject ?? opened.data?.project
  const missingFromList = currentProject && !listedProject
  const invalidVideo = !!(continuing && file && !/\.mp4$/i.test(file.name))

  function isProjectArchived(ownerId: string | null) {
    if (!ownerId) return false
    const owner = projectChoices.find((project) => project.id === ownerId)
      ?? (opened.data?.project.id === ownerId ? opened.data.project : undefined)
    return !!owner?.archivedAt
  }

  function handleAssetMutation(operation: AssetStorageOperation, assetId: string) {
    setNotice(ASSET_STORAGE_RESULT[operation])
    if (selection === assetId) setSelection(undefined)
    if (receipt?.id === assetId) setReceipt(undefined)
    resource.reload()
    onChange()
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || file.size < 1 || file.size > MAX_BYTES || !projectId || !currentProject || currentProject.archivedAt || invalidVideo) return
    const form = event.currentTarget
    const created = await action.run<Asset>(`upload ${projectId} ${file.name} ${file.size} ${file.lastModified}`, (requestId) => apiRequest(
      apiUrl('/v1/assets', { projectId, requestId, filename: file.name }),
      { method: 'POST', body: file, headers: { 'Content-Type': file.type || 'application/octet-stream' } },
    ))
    if (created) {
      if (continuing) setShowImport(false)
      setReceipt(created)
      setSelection(created.id)
      if (!continuing) setKind('')
      setCursor(undefined)
      form.reset()
      setFile(undefined)
      resource.reload()
      onChange()
    }
  }

  return (
    <>
      <header className="workspace-header">
        <div>
          {projectId && <a className="workspace-back" href={`#projetos/${projectId}`}>Voltar ao projeto</a>}
          <h1>{continuing ? 'Continuar vídeo' : 'Minhas criações'}</h1>
          {currentProject && <p className="item-meta">{currentProject.name}{currentProject.archivedAt ? ' · Arquivado' : ''}</p>}
        </div>
        <div className="workspace-actions">
          {continuing && <a className="workspace-button" href="#projetos/novo/continuar">Novo projeto</a>}
          {!projectId && <a className="workspace-button" href="#avulsos">Galeria de criações</a>}
          {currentProject && !currentProject.archivedAt && <button type="button" className="btn-primary" aria-expanded={showImport}
            onClick={() => setShowImport(!showImport)}>{showImport ? 'Fechar importação' : 'Importar mídia'}</button>}
        </div>
      </header>
      {continuing && !projectId && <StartWithFiles task="continue" onChange={onChange} />}
      {!projectId && !continuing && <p>Encontre arquivos da Galeria e dos projetos. Selecione uma miniatura para abrir, baixar ou continuar.</p>}
      {continuing && <p className="item-meta">{projectId
        ? 'Selecione um vídeo abaixo ou importe um MP4. O original será preservado.'
        : 'Ou use um vídeo já criado. Escolha abaixo para continuar a partir do último quadro.'}</p>}
      <div className="workspace-panel workspace-filters flow-library-toolbar">
        <label className="field">Projeto<select value={onlyGallery ? 'gallery' : projectId ?? ''} onChange={(event) => {
          setCursor(undefined)
          setSelection(undefined)
          setOnlyGallery(event.target.value === 'gallery')
          if (event.target.value === 'gallery') return
          const target = event.target.value ? `#biblioteca/${event.target.value}` : '#biblioteca'
          window.location.hash = continuing ? target + '/continuar' : target
        }}>
          <option value="">Todos os projetos e Galeria</option>
          {!projectId && gallery && <option value="gallery">Só Galeria</option>}
          {missingFromList && <option value={currentProject.id}>{currentProject.name}</option>}
          {projectChoices.map((project) => <option key={project.id} value={project.id}>{project.name}{project.archivedAt ? ' (arquivado)' : ''}</option>)}
        </select></label>
        {!continuing && <label className="field">Tipo de mídia<select value={kind} onChange={(event) => { setKind(event.target.value); setCursor(undefined); setSelection(undefined) }}>
          <option value="">Todos os tipos</option>
          {Object.entries(ASSET_KINDS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>}
      </div>
      <Feedback loading={projects.loading || opened.loading} error={projects.error ?? opened.error} onRetry={() => { projects.reload(); opened.reload() }} />
      {showImport && currentProject && !currentProject.archivedAt && (
        <form className="workspace-panel workspace-form" aria-label="Importar mídia" onSubmit={(event) => void submit(event)}>
          <fieldset disabled={action.busy}>
            <label className="field">Arquivo de mídia<input name="media" type="file" accept={continuing ? '.mp4' : ACCEPTED} required onChange={(event) => setFile(event.target.files?.[0])} /></label>
            <p className="item-meta">{continuing ? 'MP4 H.264' : 'PNG, JPEG, WebP, MP4 H.264, WAV ou MP3'}. Até 256 MiB por arquivo.</p>
            {invalidVideo && <p role="alert">Escolha um vídeo MP4.</p>}
            <button className="btn-primary" type="submit" disabled={!file || file.size < 1 || file.size > MAX_BYTES || invalidVideo}>{action.busy ? 'Importando e verificando…' : 'Registrar na biblioteca'}</button>
          </fieldset>
          <Feedback error={file?.size && file.size > MAX_BYTES ? 'O arquivo supera 256 MiB.' : action.error?.message} />
          {receipt && <p className="item-meta" role="status">Arquivo registrado.</p>}
        </form>
      )}
      {!continuing && <div className="workspace-tabs" role="group" aria-label="Estado das mídias">
        <button type="button" className="workspace-tab" aria-pressed={!archived} onClick={() => { setArchived(false); setCursor(undefined); setSelection(undefined) }}>Ativos</button>
        <button type="button" className="workspace-tab" aria-pressed={archived} onClick={() => { setArchived(true); setCursor(undefined); setSelection(undefined) }}>Arquivados</button>
      </div>}
      {notice && <p className="item-meta" role="status">{notice}</p>}
      <Feedback loading={resource.loading} error={resource.error} onRetry={resource.reload} />
      <Feedback loading={linked.loading} error={linked.error} onRetry={linked.reload} />
      {resource.data && (resource.data.items.length === 0 && !asset ? (
        <p className="workspace-empty">{archived ? 'Nenhuma mídia arquivada.' : continuing ? 'Nenhum vídeo encontrado.' : projectId ? 'Este projeto ainda não tem mídia deste tipo.' : 'Nenhum arquivo encontrado. Escolha um projeto para importar mídia ou abra a Galeria.'}</p>
      ) : (
        <div className="library-grid">
          <ul className="asset-grid" aria-label="Arquivos da biblioteca">
            {resource.data.items.map((item) => <li key={item.id} className="asset-tile">
              <button type="button" className="asset-card" aria-pressed={selection === item.id} onClick={() => setSelection(item.id)}>
                <span className="asset-cover">
                  {item.thumbnailUrl ? <img src={item.thumbnailUrl} alt="" loading="lazy" width={384} height={216} />
                    : item.kind === 'audio' ? <IconAudio /> : item.kind === 'image' ? <IconImage /> : <IconLayers />}
                </span>
                <strong>{item.filename}</strong>
                <span className="item-meta">{item.projectId === gallery ? 'Galeria' : projectChoices.find(row => row.id === item.projectId)?.name ?? 'Projeto'}</span><span className="item-meta">{ASSET_KINDS[item.kind]} · {sizeLabel(item.sizeBytes)}</span>
              </button>
              {!continuing && <div className="asset-tile-footer">
                <AssetStorageActions compact asset={item} disabled={isProjectArchived(item.projectId)} onFinish={handleAssetMutation} onRefresh={resource.reload} />
              </div>}
            </li>)}
          </ul>
          {asset && <AssetPreview key={asset.id} asset={asset} continuing={continuing}
            projectName={currentProject?.name ?? projectChoices.find(project => project.id === asset.projectId)?.name}
            disabled={isProjectArchived(asset.projectId)} onFinish={handleAssetMutation} onRefresh={resource.reload} />}
        </div>
      ))}
      <PageControls back={cursor ? () => { setCursor(undefined); setSelection(undefined) } : undefined}
        next={resource.data?.nextCursor ? () => { setCursor(resource.data?.nextCursor ?? undefined); setSelection(undefined) } : undefined} />
    </>
  )
}
