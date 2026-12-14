import { useState } from 'react'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import { useWorkspaceResource } from './api'
import { ProjectGenerations } from './GenerationJobs'
import type { MusicConsent } from './generation'
import { Feedback } from './Shared'
import type { Page, ProjectCard, ProjectDetail } from './types'
import './sonus.css'

interface MusicOptions {
  collectionId: string
  engines: { id: MusicConsent['profileId']; name: string; available: boolean; minDurationSeconds: number; maxDurationSeconds: number; reasons: string[] }[]
  genres: { id: MusicConsent['genre']; name: string }[]
}

export function MusicWorkspace({ projectId }: { projectId?: string }) {
  const projects = useWorkspaceResource<Page<ProjectCard>>('/v1/projects?status=all&limit=100')
  const selected = useWorkspaceResource<ProjectDetail>(projectId ? '/v1/projects/' + projectId : null)
  const options = useWorkspaceResource<MusicOptions>('/v1/music')
  const bridge = useCapabilities()
  const chat = useCodexConversation(() => {}, bridge.markUnavailable, `musica-${projectId ?? 'avulsa'}`)
  const turn = chat.turns.music.at(-1)
  const [profileId, setEngine] = useState<MusicConsent['profileId']>()
  const [selectedGenre, setGenre] = useState<MusicConsent['genre']>('heavy_metal')
  const [title, setTitle] = useState('Nova música')
  const [style, setStyle] = useState('')
  const [instrumental, setInstrumental] = useState(true)
  const [lyrics, setLyrics] = useState('')
  const [duration, setDuration] = useState('30')
  const [review, setReview] = useState(false)
  const genres = options.data?.genres ?? []
  const genre = genres.find(item => item.id === selectedGenre)?.id ?? genres[0]?.id
  const engines = options.data?.engines ?? []
  const engine = engines.find(item => item.id === profileId) ?? engines.find(item => item.available) ?? engines[0]
  const project = selected.data?.project
  const destination = projectId ?? options.data?.collectionId
  const seconds = Number(duration)
  const canSend = genre && destination && (!projectId || (project?.id === projectId && !project.archivedAt)) && engine?.available && bridge.state.status === 'available'
    && !chat.active && turn?.status !== 'unconfirmed' && review && title.trim() && (genre !== 'from_prompt' || style.trim().length >= 8)
    && Number.isInteger(seconds) && seconds >= engine.minDurationSeconds && seconds <= engine.maxDurationSeconds

  return <>
    <header className="workspace-header"><h1>Compor música</h1>
      {projectId ? <a className="workspace-button" href={'#biblioteca/' + projectId + '/audio'}>Biblioteca de áudio</a>
        : <a className="workspace-button" href="#avulsos">Galeria de criações</a>}
    </header>
    <label className="workspace-panel field sonus-project">Salvar em<select value={projectId ?? ''} onChange={e => {
      window.location.hash = e.target.value ? '#musica/' + e.target.value : '#musica'
    }}><option value="">Galeria de criações · sem projeto</option>
      {project && !projects.data?.items.some(item => item.project.id === project.id) && <option value={project.id}>{project.name}</option>}
      {projects.data?.items.map(({ project: p }) => <option key={p.id} value={p.id}>{p.name}{p.archivedAt ? ' · Arquivado' : ''}</option>)}
    </select></label>
    <Feedback loading={options.loading || projects.loading || selected.loading} error={options.error ?? projects.error ?? selected.error}
      onRetry={() => { options.reload(); projects.reload(); selected.reload() }} />
    <div className="sonus-narration-grid"><form className="workspace-panel workspace-form sonus-form" aria-label="Compor música" onSubmit={e => {
      e.preventDefault()
      if (!canSend) return
      chat.send('music', 'Componha a faixa no Qwen e gere o áudio no motor e no perfil autorizados em Musica.', {}, {
        projectId: destination, profileId: engine.id, genre, style: style.trim(), title: title.trim(), durationSeconds: seconds,
        instrumental, lyrics: instrumental ? '' : lyrics.trim(), userApproval: true, reviewApproval: true,
      })
    }}>
      <h2>Composição</h2>
      <label className="field">Título da faixa<input required maxLength={120} value={title} onChange={e => setTitle(e.target.value)} /></label>
      <label className="field">Gênero musical<select value={genre ?? ''} onChange={e => setGenre(e.target.value as MusicConsent['genre'])}>
        {genres.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>

      <label className="field">Motor de áudio<select value={engine?.id ?? ''} onChange={e => setEngine(e.target.value as MusicConsent['profileId'])}>
        {engines.map(item => <option key={item.id} value={item.id} disabled={!item.available}>{item.name}{item.available ? '' : ' · indisponível'}</option>)}
      </select></label>
      {engine && !engine.available && <div role="status">Este serviço está indisponível. Seu texto continua nesta tela.
        <button type="button" className="workspace-button" onClick={options.reload}>Verificar novamente</button>
        <details><summary>Detalhes técnicos</summary><code>{engine.reasons.join(', ')}</code></details>
      </div>}
      <p className="item-meta">{engine?.id === 'music_yue2_v1' ? 'Qwen compõe o arranjo. YuE2 cria a partitura e o áudio. Modelo YuE2 para uso não comercial (CC BY-NC 4.0).' : 'Qwen compõe o arranjo. ACE-Step gera o áudio a partir do plano, do andamento e da letra.'}</p>
      <label className="field">{genre === 'from_prompt' ? 'Direção musical' : 'Direção musical (opcional)'}<textarea rows={2} maxLength={1500}
        placeholder="Tema, instrumentos ou clima da faixa" value={style} onChange={e => setStyle(e.target.value)} /></label>
      <label className="field">Tipo de música<select value={instrumental ? 'instrumental' : 'vocals'}
        onChange={e => setInstrumental(e.target.value === 'instrumental')}><option value="instrumental">Instrumental</option><option value="vocals">Com vocal</option></select></label>
      {!instrumental && <label className="field">Letra (opcional)<textarea rows={5} maxLength={4096} value={lyrics}
        placeholder="Deixe em branco para o Qwen compor a letra" onChange={e => setLyrics(e.target.value)} /></label>}
      <label className="field">Duração máxima (segundos)<input type="number" required step={1} min={engine?.minDurationSeconds ?? 6}
        max={engine?.maxDurationSeconds ?? 120} value={duration} onChange={e => setDuration(e.target.value)} /></label>
      <label className="archive-filter"><input type="checkbox" checked={review} onChange={e => setReview(e.target.checked)} />
        Autorizar uma consulta ao Gemini Decision para conferir o gênero pelo plano textual. Pode consumir cota Google.</label>
      <button className="btn-primary" type="submit" disabled={!canSend}>Gerar música</button>
      {chat.active && <p role="status">Registrando o pedido pelo Codex…</p>}
      {turn?.error && <Feedback error={'Falha ao registrar a composição · ' + turn.error} />}
      {turn?.status === 'unconfirmed' && <button type="button" onClick={() => chat.recover(turn)}>Consultar pedido</button>}
      {bridge.state.status !== 'available' && <Feedback loading={bridge.state.status === 'checking'}
        error={bridge.state.status === 'checking' ? undefined : 'A ponte do Codex está indisponível.'} onRetry={bridge.retry} />}
    </form>
    {destination && <ProjectGenerations key={turn?.jobId ?? destination} projectId={destination} mediaType="audio" musicOnly />}
    </div>
  </>
}
