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
  artifacts: Partial<Record<string, Artifact>>
  terms: Partial<Record<string, Terms>>
}

export interface LoraLicenseEvidence {
  status: Status
  sourceUrl?: string | null
  terms?: Terms[]
}

function safeExternalUrl(url?: string | null): string | undefined {
  if (!url) return undefined
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? url : undefined
  } catch {
    return undefined
  }
}

export function LoRALicense({ evidence }: { evidence?: LoraLicenseEvidence }) {
  if (!evidence) return null
  const terms = evidence.terms?.[0]
  const termsUrl = safeExternalUrl(terms?.url)
  const sourceUrl = safeExternalUrl(evidence.sourceUrl)
  return <span> · {evidence.status === 'matched' && terms && termsUrl
    ? <a href={termsUrl} target="_blank" rel="noopener noreferrer">{terms.name}</a>
    : <>Licença a confirmar{sourceUrl && <> · <a href={sourceUrl} target="_blank" rel="noopener noreferrer">Fonte</a></>}</>}</span>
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
        const artifactUrl = safeExternalUrl(artifact?.sourceUrl)
        return <li key={name}>
          <strong>{name}</strong>
          <p className="item-meta">{artifact?.status === 'matched' ? 'Arquivo conferido por SHA-256'
            : artifact?.status === 'declared' ? 'Termos da versão de referência' : 'Licença ou origem a confirmar'}
          {artifactUrl && <> · <a href={artifactUrl} target="_blank" rel="noopener noreferrer">Fonte do artefato</a></>}</p>
          {artifact?.terms.map(key => {
            const terms = inventory.terms[key]
            if (!terms) return <p key={key} className="item-meta">Termos de licença a confirmar.</p>
            const termsUrl = safeExternalUrl(terms.url)
            return <p key={key} className="item-meta">{termsUrl ? <a href={termsUrl} target="_blank" rel="noopener noreferrer">{terms.name}</a> : terms.name} · {terms.note}</p>
          })}
          {artifact?.note && <p className="item-meta">{artifact.note}</p>}
        </li>
      })}
    </ul>
  </details>
}
