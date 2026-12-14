import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { apiRequest, apiUrl, useWorkspaceAction, useWorkspaceResource } from './api'
import type { ConversionConsent, FoleyConsent } from './generation'
import { Feedback } from './Shared'
import type { Asset, Page, Project } from './types'

const AUDIO_TYPES = '.wav,.mp3'
const SOURCE_TYPES = '.mp4,.wav,.mp3'
const SOURCE_LIMIT = 256 * 1024 * 1024
const REFERENCE_LIMIT = 32 * 1024 * 1024

interface VoiceProfile {
  id: string
  label: string | null
  sourceAssetId: string | null
  consentStatus: 'ACTIVE' | 'REVOKED'
  readyForClone: boolean
  readyForConversion: boolean
}

export interface ConversionCapability {
  status: 'available' | 'unavailable'
  reason: string
  profile: { id: ConversionConsent['profileId']; maxDurationSeconds: number }
  backgroundReady: boolean
}

export interface FoleyCapability {
  status: 'available' | 'unavailable'
  reason: string
  profile?: {
    id: FoleyConsent['profileId']
    maxPromptCharacters: number
    minDurationSeconds: number
    maxDurationSeconds: number
    sampleRate: number
  }
}

interface MediaDetails {
  duration: number
  tracks: { index: number; channels: number; language: string }[]
}

function voiceLabel(voice: VoiceProfile) {
  return voice.label ?? 'Referência autorizada'
}

function uploadFile(projectId: string, file: File, requestId: string) {
  return apiRequest<Asset>(apiUrl('/v1/assets', { projectId, requestId, filename: file.name }), {
    method: 'POST', body: file, headers: { 'Content-Type': file.type || 'application/octet-stream' },
  })
}

function useLocalPreview(file?: File) {
  const [preview, setPreview] = useState<{ file: File; url: string }>()
  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    setPreview({ file, url })
    return () => URL.revokeObjectURL(url)
  }, [file])
  return file && preview?.file === file ? preview.url : undefined
}

export function VoiceLibrary({ project, profiles, reload, onUseVoice }: {
  project: Project; profiles: VoiceProfile[]; reload: () => void; onUseVoice: (id: string) => void
}) {
  const [adding, setAdding] = useState(false)
  const [query, setQuery] = useState('')
  const [label, setLabel] = useState('')
  const [transcript, setTranscript] = useState('')
  const [file, setFile] = useState<File>()
  const [sourceId, setSource] = useState('')
  const [consent, setConsent] = useState(false)
  const [allowsConversion, setAllowsConversion] = useState(false)
  const preview = useLocalPreview(file)
  const upload = useWorkspaceAction()
  const action = useWorkspaceAction()
  const path = '/v1/projects/' + project.id + '/sonus/voice-profiles'
  const media = useWorkspaceResource<Page<Asset>>(adding ? apiUrl('/v1/assets', { projectId: project.id, kind: 'audio', limit: 100 }) : null)
  const active = profiles.filter(item => item.consentStatus === 'ACTIVE')
  const filtered = active.filter(item => voiceLabel(item).toLocaleLowerCase('pt-BR').includes(query.trim().toLocaleLowerCase('pt-BR')))
  const acceptableFile = file && file.size > 0 && file.size <= REFERENCE_LIMIT
  const ready = !!label.trim() && !!transcript.trim() && (!!sourceId || acceptableFile) && consent
  const busy = upload.busy || action.busy

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!ready || busy || project.archivedAt) return
    let id = sourceId
    if (!id && file) {
      const uploaded = await upload.run('voice upload ' + file.name + ' ' + file.size + ' ' + file.lastModified, requestId => uploadFile(project.id, file, requestId))
      if (!uploaded) return
      id = uploaded.id
      setSource(id)
      setFile(undefined)
      media.reload()
    }
    if (!id) return
    const result = await action.json<VoiceProfile>(path, 'POST', {
      sourceAssetId: id, ownerReference: 'self', scope: 'clone', consent: true, allowConversion: allowsConversion,
      label: label.trim(), transcript: transcript.trim(),
    })
    if (result) {
      reload()
      setAdding(false); setFile(undefined); setSource(''); setLabel(''); setTranscript(''); setConsent(false); setAllowsConversion(false)
    }
  }

  async function revoke(profile: VoiceProfile) {
    if (await action.run('revoke ' + profile.id, () => apiRequest(path + '/' + profile.id + '/revoke', { method: 'POST' }))) reload()
  }

  return <section className="sonus-library" aria-label="Minhas vozes">
    <header className="workspace-header">
      <div><h2>Minhas vozes</h2><p className="item-meta">Salve a gravação e a transcrição para reutilizar a voz em novos roteiros.</p></div>
      {!project.archivedAt && <button type="button" className="btn-primary" onClick={() => setAdding(!adding)} aria-expanded={adding}>{adding ? 'Fechar cadastro' : 'Adicionar voz'}</button>}
    </header>
    {adding && <form className="workspace-panel workspace-form" aria-label="Adicionar voz" onSubmit={event => void submit(event)}>
      <fieldset disabled={busy}>
        <label className="field">Nome da voz<input value={label} maxLength={100} onChange={event => setLabel(event.target.value)} required /></label>
        <label className="field">Áudio de referência<input type="file" accept={AUDIO_TYPES} onChange={event => {
          setFile(event.target.files?.[0]); setSource(''); setConsent(false)
        }} /></label>
        <label className="field">Usar áudio da biblioteca<select value={sourceId} onChange={event => {
          setSource(event.target.value); setFile(undefined); setConsent(false)
        }}>
          <option value="">Selecione uma gravação</option>
          {sourceId && !media.data?.items.some(item => item.id === sourceId) && <option value={sourceId}>Gravação importada</option>}
          {media.data?.items.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
        </select></label>
        {preview && <audio controls src={preview} preload="metadata" aria-label="Conferir áudio de referência" />}
        <p className="item-meta">WAV ou MP3 de 1 a 60 segundos, até 32 MiB.</p>
        <label className="field">Transcrição exata<textarea rows={4} value={transcript} onChange={event => setTranscript(event.target.value)} maxLength={5000} required /></label>
        <label className="archive-filter"><input type="checkbox" checked={consent} required onChange={event => setConsent(event.target.checked)} />
          Confirmo que a voz é minha ou sintética sob meu controle e autorizo a clonagem neste projeto.</label>
        <label className="archive-filter"><input type="checkbox" checked={allowsConversion} onChange={event => setAllowsConversion(event.target.checked)} />
          Autorizar também a troca de voz em vídeos com esta referência de até 30 segundos.</label>
        <button className="btn-primary" type="submit" disabled={!ready}>{busy ? 'Salvando…' : 'Salvar voz'}</button>
      </fieldset>
      <Feedback error={upload.error?.message ?? action.error?.message ?? (file && !acceptableFile ? 'Escolha um áudio de até 32 MiB.' : undefined)} />
    </form>}
    {active.length > 0 && <label className="field sonus-search">Buscar voz<input type="search" value={query} onChange={event => setQuery(event.target.value)} /></label>}
    <div className="sonus-voice-grid">
      {filtered.map(voice => <article className="workspace-panel" key={voice.id}>
        <h3>{voiceLabel(voice)}</h3>
        {voice.sourceAssetId && <audio controls preload="none" className="sonus-player" src={'/v1/assets/' + voice.sourceAssetId + '/preview'} aria-label={'Ouvir ' + voiceLabel(voice)} />}
        <p className="item-meta">{voice.readyForClone ? (voice.readyForConversion ? 'Narração e troca de voz' : 'Narração com referência') : (voice.readyForConversion ? 'Troca de voz' : 'Referência aguardando transcrição')}</p>
        <div className="workspace-actions">
          {voice.readyForClone && <button className="workspace-button" type="button" onClick={() => onUseVoice(voice.id)}>Usar no roteiro</button>}
          <button className="workspace-button" type="button" disabled={busy} onClick={() => void revoke(voice)}>Revogar consentimento</button>
        </div>
      </article>)}
    </div>
    {!filtered.length && !adding && <p className="workspace-empty">{active.length ? 'Nenhuma voz encontrada.' : 'Adicione um áudio de referência para começar.'}</p>}
    {!adding && <Feedback error={action.error?.message} />}
  </section>
}

export function ConversionForm({ project, profiles, capability, ready, submit }: {
  project: Project; profiles: VoiceProfile[]; capability?: ConversionCapability; ready: boolean; submit: (value: ConversionConsent) => void
}) {
  const [file, setFile] = useState<File>()
  const [asset, setAsset] = useState<Asset>()
  const [assetId, setAssetId] = useState('')
  const [voiceId, setVoiceId] = useState('')
  const [track, setTrack] = useState<number>()
  const [title, setTitle] = useState('Troca de voz')
  const [background, setBackground] = useState(true)
  const upload = useWorkspaceAction()
  const available = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: project.id, limit: 100 }))
  const sources = available.data?.items.filter(item => item.kind === 'video' || item.kind === 'audio') ?? []
  const selected = asset?.id === assetId ? asset : sources.find(item => item.id === assetId)
  const media = useWorkspaceResource<MediaDetails>(selected ? '/v1/projects/' + project.id + '/sonus/conversion-source/' + selected.id : null)
  const tracks = media.data?.tracks ?? []
  const index = tracks.some(item => item.index === track) ? track : tracks[0]?.index
  const voices = profiles.filter(item => item.readyForConversion)
  const canSubmit = ready && !!selected && index !== undefined && voices.some(voice => voice.id === voiceId)
    && !!title.trim() && capability?.status === 'available' && (!background || capability.backgroundReady)
  const fileValid = file && file.size > 0 && file.size <= SOURCE_LIMIT

  async function importSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || !fileValid || project.archivedAt) return
    const form = event.currentTarget
    const result = await upload.run('seed source ' + file.name + ' ' + file.size + ' ' + file.lastModified,
      requestId => uploadFile(project.id, file, requestId))
    if (result) { setAsset(result); setAssetId(result.id); setTrack(undefined); setFile(undefined); available.reload(); form.reset() }
  }

  return <div className="sonus-editor-grid">
    <section className="workspace-panel sonus-script">
      <h2>Vídeo ou áudio original</h2>
      <form className="sonus-upload" aria-label="Importar vídeo ou áudio" onSubmit={event => void importSource(event)}>
        <label className="field">Arquivo<input type="file" accept={SOURCE_TYPES} onChange={event => setFile(event.target.files?.[0])} /></label>
        <button className="workspace-button" type="submit" disabled={!fileValid || upload.busy || !!project.archivedAt}>{upload.busy ? 'Importando…' : 'Importar arquivo'}</button>
      </form>
      <label className="field">Mídia da biblioteca<select value={assetId} onChange={event => { setAssetId(event.target.value); setTrack(undefined) }}>
        <option value="">Selecione um vídeo ou áudio</option>
        {asset && !sources.some(item => item.id === asset.id) && <option value={asset.id}>{asset.filename}</option>}
        {sources.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
      </select></label>
      <p className="item-meta">MP4 H.264, WAV ou MP3 de até 5 minutos e 256 MiB.</p>
      <Feedback loading={media.loading} error={media.error ?? upload.error?.message ?? (file && !fileValid ? 'O arquivo excede o limite de importação.' : undefined)} />
      {media.data && <p className="item-meta">{media.data.duration.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} s · {tracks.length} {tracks.length === 1 ? 'faixa de áudio' : 'faixas de áudio'}</p>}
      {selected?.previewUrl && (selected.kind === 'video' ?
        <video className="generation-preview" controls playsInline preload="metadata" src={selected.previewUrl} aria-label="Vídeo original selecionado" />
        : <audio className="sonus-player" controls preload="metadata" src={selected.previewUrl} aria-label="Áudio original selecionado" />)}
    </section>
    <form className="workspace-panel sonus-settings" aria-label="Trocar voz de vídeo" onSubmit={event => {
      event.preventDefault()
      if (canSubmit && selected && index !== undefined) submit({
        projectId: project.id, profileId: 'sonus_seed_vc_v1', sourceAssetId: selected.id, voiceProfileId: voiceId,
        audioTrack: index, preserveBackground: background, title: title.trim(), userApproval: true,
      })
    }}>
      <h2>Voz de destino</h2>
      <label className="field">Nome da versão<input value={title} required maxLength={120} onChange={event => setTitle(event.target.value)} /></label>
      <label className="field">Voz autorizada<select value={voiceId} onChange={event => setVoiceId(event.target.value)} required>
        <option value="">Escolha uma das suas vozes</option>
        {voices.map(voice => <option key={voice.id} value={voice.id}>{voiceLabel(voice)}</option>)}
      </select></label>
      {!voices.length && <p className="item-meta">Cadastre uma referência de até 30 segundos e autorize a troca de voz em Minhas vozes.</p>}
      <label className="field">Faixa de áudio<select value={index ?? ''} onChange={event => setTrack(Number(event.target.value))} disabled={!tracks.length}>
        {!tracks.length && <option value="">Importe um arquivo primeiro</option>}
        {tracks.map((item, ordinal) => <option key={item.index} value={item.index}>{'Faixa ' + (ordinal + 1) + (item.language ? ' · ' + item.language : '')}</option>)}
      </select></label>
      <label className="archive-filter"><input type="checkbox" checked={background} onChange={event => setBackground(event.target.checked)} /> Preservar música e ambiente</label>
      {background && capability?.status === 'available' && !capability.backgroundReady && <Feedback error="Separador de voz e fundo indisponível." />}
      <div className="sonus-engine"><strong>Seed-VC local</strong><span>Troca de voz sincronizada</span></div>
      {capability?.status === 'unavailable' && <Feedback error="O conversor Seed-VC está indisponível nesta sessão." />}
      <button type="submit" className="btn-primary" disabled={!canSubmit}>Trocar voz e sincronizar</button>
    </form>
  </div>
}

const FOLEY_PRESETS = [
  'Chuva forte e trovão distante',
  'Passos em cascalho molhado',
  'Impacto metálico cinematográfico',
  'Ambiente noturno com vento',
] as const

export function FoleyForm({ project, capability, ready, submit, initialVideo }: { initialVideo?: string;
  project: Project; capability?: FoleyCapability; ready: boolean; submit: (value: FoleyConsent) => void
}) {
  const [sourceId, setSourceId] = useState(initialVideo ?? '')
  const [title, setTitle] = useState('Efeito sonoro')
  const [prompt, setPrompt] = useState('')
  const [negativePrompt, setNegativePrompt] = useState('')
  const [durationSeconds, setDurationSeconds] = useState(8)
  const available = useWorkspaceResource<Page<Asset>>(apiUrl('/v1/assets', { projectId: project.id, kind: 'video', limit: 100 }))
  const videos = available.data?.items ?? []
  const selected = videos.find(item => item.id === sourceId)
  const limit = capability?.profile?.maxPromptCharacters ?? 600
  const minDuration = capability?.profile?.minDurationSeconds ?? 1
  const maxDuration = capability?.profile?.maxDurationSeconds ?? 15
  const validDuration = Number.isInteger(durationSeconds) && durationSeconds >= minDuration && durationSeconds <= maxDuration
  const canSubmit = (!sourceId || !!selected) && ready && capability?.status === 'available' && !!title.trim() && !!prompt.trim() && prompt.length <= limit && validDuration

  return <form className="sonus-editor-grid" aria-label="Foley e efeitos sonoros" onSubmit={event => {
    event.preventDefault()
    if (!canSubmit) return
    submit({
      projectId: project.id,
      profileId: 'sonus_foley_v1',
      ...(selected ? { sourceAssetId: selected.id } : {}),
      durationSeconds,
      title: title.trim(),
      prompt: prompt.trim(),
      negativePrompt: negativePrompt.trim(),
      userApproval: true,
    })
  }}>
    <section className="workspace-panel sonus-script">
      <h2>Descrição do efeito ou Foley</h2>
      <label className="field">Nome do áudio<input value={title} maxLength={120} required onChange={event => setTitle(event.target.value)} /></label>
      <label className="field">Descrição sonora<textarea rows={5} value={prompt} maxLength={limit} required
        onChange={event => setPrompt(event.target.value)} placeholder="Descreva os sons esperados (ex.: chuva batendo em telhado de zinco e trovão distante)." /></label>
      <div className="workspace-header"><span className="item-meta">{prompt.length} / {limit} caracteres</span><span className="item-meta">WAV estéreo · 44,1 kHz</span></div>
      <div className="workspace-actions" aria-label="Sugestões de Foley">
        {FOLEY_PRESETS.map(sample => (
          <button key={sample} type="button" className="workspace-button" onClick={() => setPrompt(sample)}>{sample}</button>
        ))}
      </div>
      <label className="field">Evitar no som (opcional)<input value={negativePrompt} maxLength={300} onChange={event => setNegativePrompt(event.target.value)} placeholder="Ex.: speech, vocals, distortion" /></label>
      <div className="workspace-actions">
        <button type="submit" className="btn-primary" disabled={!canSubmit}>Gerar Foley / SFX</button>
      </div>
    </section>
    <aside className="workspace-panel sonus-settings" aria-label="Sincronização e duração">
      <h2>Vídeo e duração</h2>
      {sourceId && !selected && !available.loading && <p role="alert">Não foi possível abrir o vídeo. Escolha outro abaixo.</p>}
      <label className="field">Vídeo do projeto (opcional)<select value={sourceId} onChange={event => setSourceId(event.target.value)}>
        <option value="">Sem vídeo · apenas efeito SFX por texto</option>
        {videos.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
      </select></label>
      {selected?.previewUrl && <video className="generation-preview" controls playsInline preload="metadata" src={selected.previewUrl} aria-label="Vídeo selecionado para Foley" />}
      <label className="field">Duração (segundos)<input type="number" min={minDuration} max={maxDuration} step={1} required
        value={Number.isNaN(durationSeconds) ? '' : durationSeconds} onChange={event => setDurationSeconds(event.target.valueAsNumber)} /></label>
      <p className="item-meta">De {minDuration} a {maxDuration} segundos. Com vídeo selecionado, o som é sincronizado à ação visual.</p>
      <div className="sonus-engine"><strong>MMAudio local</strong><span>Foley e SFX · 44,1 kHz WAV</span></div>
      {capability?.status === 'unavailable' && <Feedback error="O gerador local de Foley/SFX está indisponível nesta sessão." />}
    </aside>
  </form>
}

export type { VoiceProfile }
