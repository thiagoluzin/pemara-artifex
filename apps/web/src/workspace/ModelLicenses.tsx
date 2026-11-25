type Status = 'matched' | 'declared' | 'unverified'
interface Terms { name: string; url: string; note: string }
interface Artifact {
  status: Status
  sourceUrl?: string
  sha256?: string
  terms: string[]
  note?: string
}

export interface ModelLicenseInventory {
  checkedOn: string
  engines: Record<string, string[]>
  artifacts: Record<string, Artifact>
  terms: Record<string, Terms>
}

export interface LoraLicenseEvidence {
  status: Status
  sourceUrl?: string | null
  terms?: Terms[]
}

export function LoRALicense({ evidence }: { evidence?: LoraLicenseEvidence }) {
  if (!evidence) return null
  const terms = evidence.terms?.[0]
  return <span> · {evidence.status === 'matched' && terms
    ? <a href={terms.url} target="_blank" rel="noopener noreferrer">{terms.name}</a>
    : <>Licença a confirmar{evidence.sourceUrl && <> · <a href={evidence.sourceUrl} target="_blank" rel="noopener noreferrer">Fonte</a></>}</>}</span>
}

export function ModelLicenses({ engine, inventory }: { engine: string; inventory: ModelLicenseInventory }) {
  const files = inventory.engines[engine]
  if (!files?.length) return null
  return <details className="generation-receipt model-licenses">
    <summary>Origem e licenças</summary>
    <p className="item-meta">Inventário conferido em {inventory.checkedOn.split('-').reverse().join('/')}.</p>
    <ul>
      {files.map(name => {
        const artifact = inventory.artifacts[name]
        return <li key={name}>
          <strong>{name}</strong>
          <p className="item-meta">{artifact.status === 'matched' ? 'Arquivo conferido por SHA-256'
            : artifact.status === 'declared' ? 'Termos da versão de referência' : 'Licença ou origem a confirmar'}
          {artifact.sourceUrl && <> · <a href={artifact.sourceUrl} target="_blank" rel="noopener noreferrer">Fonte do artefato</a></>}</p>
          {artifact.terms.map(key => {
            const terms = inventory.terms[key]
            return <p key={key} className="item-meta"><a href={terms.url} target="_blank" rel="noopener noreferrer">{terms.name}</a> · {terms.note}</p>
          })}
          {artifact.note && <p className="item-meta">{artifact.note}</p>}
        </li>
      })}
    </ul>
  </details>
}
