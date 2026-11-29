import { apiUrl, useWorkspaceResource } from '../workspace/api'
import type { CinemaBoardData } from '../workspace/timelineTypes'
import type { Asset, Page } from '../workspace/types'

interface FlowIngredientsDrawerProps {
  projectId: string
  isQuickCollection: boolean
  onInsertMention: (snippet: string) => void
  onPickAsset?: (assetId: string) => void
}

export function FlowIngredientsDrawer({
  projectId,
  isQuickCollection,
  onInsertMention,
  onPickAsset,
}: FlowIngredientsDrawerProps) {
  const board = useWorkspaceResource<CinemaBoardData>(
    projectId && !isQuickCollection ? `/v1/projects/${projectId}/cinema` : null,
  )
  const assets = useWorkspaceResource<Page<Asset>>(
    projectId ? apiUrl('/v1/assets', { projectId, kind: 'image', limit: 16 }) : null,
  )
  const characters = board.data?.characters ?? []
  const images = assets.data?.items ?? []

  return (
    <section className="flow-ingredients" aria-label="Ingredientes da cena">
      <div className="flow-ingredients-header">
        <div>
          <strong>Ingredientes · Flow</strong>
          <span className="item-meta">Clique para inserir @elenco no pedido ou usar quadro como âncora</span>
        </div>
        {!isQuickCollection && projectId && (
          <a className="workspace-button" href={`#projetos/${projectId}`}>Gerenciar elenco</a>
        )}
      </div>

      {!isQuickCollection && (
        <div className="flow-ingredients-group">
          <span className="flow-group-title">@Elenco do projeto</span>
          {characters.length === 0 ? (
            <p className="item-meta">Nenhum personagem cadastrado ainda neste projeto.</p>
          ) : (
            <div className="flow-chip-list">
              {characters.map((char) => (
                <button
                  key={char.id}
                  type="button"
                  className="flow-cast-chip"
                  onClick={() => {
                    const desc = [char.name, char.appearance].filter(Boolean).join(' — ')
                    onInsertMention(desc)
                    if (char.referenceAssetIds[0] && onPickAsset) {
                      onPickAsset(char.referenceAssetIds[0])
                    }
                  }}
                >
                  <span className="flow-cast-at">@</span>
                  <span>{char.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="flow-ingredients-group">
        <span className="flow-group-title">Quadros e referências recentes</span>
        {images.length === 0 ? (
          <p className="item-meta">Nenhuma imagem registrada neste destino ainda.</p>
        ) : (
          <div className="flow-asset-strip">
            {images.map((img) => (
              <button
                key={img.id}
                type="button"
                className="flow-asset-thumb"
                title={`Usar ${img.filename} como referência`}
                onClick={() => onPickAsset?.(img.id)}
              >
                {img.thumbnailUrl && <img src={img.thumbnailUrl} alt={img.filename} loading="lazy" />}
                <span>{img.filename}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
