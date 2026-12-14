import { MotionStudio } from '../workspace/MotionStudio'
import { LoRALicense } from '../workspace/ModelLicenses'
import type { LoraLicenseEvidence } from '../workspace/ModelLicenses'
import { defaultMotion, emptyAnchors } from '../workspace/generation'
import { ReferencePicker } from './ReferencePicker'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { apiUrl, useWorkspaceResource } from '../workspace/api'
import type { TextVideoConsent } from '../workspace/generation'

type Mode = NonNullable<TextVideoConsent['clipMode']> | 'fixed'
type Tier = NonNullable<TextVideoConsent['videoTier']>
type ModeOption = { available: boolean; reasons: string[]; referenceCounts?: number[] }
export interface CinemaOptions {
  workerReady: boolean
  engines: { profileId: TextVideoConsent['profileId']; engineId: string; name: string; frames?: number; fps?: number; fixedSteps: number | null;
    cameraProfiles?: { center_zoom_125?: { available: boolean; reasons: string[];
      savedPlan?: { videoTier: Tier; orientation: ShotDraft['orientation']; contentKind: ShotDraft['contentKind']; targetScale: number } } }
    modes: Partial<Record<Mode, ModeOption>> }[]
  tiers: Record<Tier, { width: number; height: number; steps: number }>
}
export interface ShotDraft {
  profileId: TextVideoConsent['profileId']; mode: Mode; tier: Tier; orientation: 'landscape' | 'portrait'
  motion?: TextVideoConsent['motion']
  cameraProfile?: TextVideoConsent['cameraProfile']
  lightingAnchorAssetIds?: string[]
  fifteenSeconds?: boolean
  spectrum?: boolean
  useSavedCameraPlan?: boolean
  refs: string[]; guide: string; contentKind: TextVideoConsent['contentKind'] | ''
}
const modeLabels: Record<Mode,string> = {
  text: 'Texto para vídeo', first: 'Animar uma âncora', pair: 'Âncoras de abertura e encerramento',
  reference: 'Vídeo por referência visual', fixed: 'Câmera fixa com quadro-guia',
}
const tierLabels: Record<Tier,string> = { draft: 'Draft', production: 'Production', hero: 'Hero', master: 'Master' }
const adapterState = {bound:'Vinculada ao workflow deste modo', other_profile:'Reservada a outro perfil ou modo',
  hash_mismatch:'Arquivo diferente da versão qualificada', incompatible:'Família incompatível', unqualified:'Família H3 sem perfil qualificado', unknown:'Família sem confirmação'}
export function CinemaControls({ options, draft, change, destination, destinationField, capsuleExtras, fixedReady, direction, savedZoom }: {
  options: CinemaOptions; draft: ShotDraft; change: (value: ShotDraft) => void; destination: string; destinationField?: ReactNode; capsuleExtras?: ReactNode; fixedReady: boolean; direction: ReactNode
  savedZoom?: {ready: boolean}
}) {
  const engine = options.engines.find(e => e.profileId === draft.profileId)
  const tier = options.tiers[draft.tier]
  const directed = draft.profileId === 'h3_choreography_v1'
  const fixed = draft.mode === 'fixed'
  const modeState = engine?.modes[draft.mode]
  const referenceCounts = modeState?.referenceCounts ?? []
  const [showAdapters, setShowAdapters] = useState(false)
  const adapters = useWorkspaceResource<{items:{filename:string;sha256:string;compatibility:keyof typeof adapterState;licenseEvidence?:LoraLicenseEvidence}[]}>(
    showAdapters && !fixed ? apiUrl('/v1/loras',{profileId:draft.profileId,clipMode:draft.mode}) : null)
  const modes: Partial<Record<Mode, ModeOption>> = {...engine?.modes, ...(engine?.profileId === 'h3_base_native_v1' ? {fixed:{available: fixedReady, reasons:[]}} : {})}
  function initialRefs(mode: Mode, state?: ModeOption) {
    return mode === 'reference' ? Array<string>(state?.referenceCounts?.[0] ?? 1).fill('') : emptyAnchors(mode)
  }
  function switchMode(mode: Mode) {
    change({...draft, mode, cameraProfile: undefined, useSavedCameraPlan: false, refs: initialRefs(mode, modes[mode]), guide: ''})
  }
  function changeFormat(values: Partial<Pick<ShotDraft, 'tier' | 'orientation' | 'contentKind'>>) {
    change({...draft, ...values, ...(draft.useSavedCameraPlan ? {cameraProfile: undefined, useSavedCameraPlan: false} : {})})
  }
  const engineSelect = <label className="field">Motor de vídeo<select aria-label="Motor de vídeo" value={draft.profileId} onChange={e => {
      const next = options.engines.find(item => item.profileId === e.target.value)
      if (!next) return
      const choreo = next.profileId === 'h3_choreography_v1'
      const keep = !choreo && !directed && draft.mode !== 'fixed' && !!next.modes[draft.mode]?.available
      const mode = keep ? draft.mode : Object.entries(next.modes).find(([,v]) => v.available)?.[0] as Mode
      change({...draft, profileId: next.profileId, mode, cameraProfile: undefined, useSavedCameraPlan: false, refs: keep ? draft.refs : initialRefs(mode, next.modes[mode]), guide: '', motion:choreo ? {...defaultMotion} : undefined})
    }}>{options.engines.map(e => <option key={e.profileId} value={e.profileId} disabled={!Object.values(e.modes).some(m => m.available)}>
      {e.name}{Object.values(e.modes).some(m => m.available) ? '' : ' · indisponível'}
    </option>)}</select></label>
  const tierSelect = !fixed && <label className="field flow-pill-field"><span>Perfil do vídeo</span><select aria-label="Perfil do vídeo" value={draft.tier} onChange={e => changeFormat({tier:e.target.value as Tier})}>
    {Object.entries(options.tiers).map(([id,t])=> <option key={id} value={id}>{tierLabels[id as Tier]} · {draft.orientation === 'portrait' ? t.height+' × '+t.width : t.width+' × '+t.height} · {engine?.fixedSteps ?? t.steps} passos</option>)}
  </select></label>
  const hasNativeAudio = draft.profileId === 'h3_omni_willian_v1' || ['h3_singularity_v2', 'h3_singularity_abiray_int8', 'h3_singularity_abiray_turbo4'].includes(draft.profileId)
  return <>
    <div className="cinema-basic-controls flow-capsule-pills">
    <label className="field flow-pill-field"><span>Modo de vídeo</span><select aria-label="Modo de vídeo" value={draft.mode} onChange={e => switchMode(e.target.value as Mode)}>
      {Object.entries(modes).map(([id, row]) => <option key={id} value={id} disabled={!row.available}>{directed ? 'Quatro poses na timeline' : modeLabels[id as Mode]}{row.available ? '' : ' · indisponível'}</option>)}
    </select></label>
    {['h3_singularity_abiray_int8','h3_singularity_abiray_turbo4'].includes(draft.profileId) && <label className="field flow-pill-field"><span>Duração do take</span>
      <select value={draft.fifteenSeconds ? 'long' : 'short'} onChange={e=>change({...draft,fifteenSeconds:e.target.value==='long'})}>
        <option value="short">124 quadros · 5,17 s</option><option value="long">15 s · {draft.profileId==='h3_singularity_abiray_turbo4' && draft.tier==='draft' ? (draft.orientation==='portrait'?'576 × 1024':'1024 × 576') : (draft.orientation==='portrait'?'864 × 1536':'1536 × 864')}</option></select></label>}
    <label className="field flow-pill-field"><span>Tipo de produção</span><select aria-label="Tipo de produção" value={draft.contentKind} onChange={e => changeFormat({contentKind:e.target.value as ShotDraft['contentKind']})}>
      <option value="">Selecione o tipo</option><option value="live_action">Filmagem real</option><option value="animation">Animação</option><option value="mixed">Misturar os dois</option>
    </select></label>
    {destinationField && <div className="flow-pill-slot">{destinationField}</div>}
    {capsuleExtras}
    {tier && <span className="flow-spec-badge">{draft.orientation === 'portrait' ? `${tier.height}×${tier.width}` : `${tier.width}×${tier.height}`} · {engine?.fixedSteps ?? tier.steps}p · 24fps{hasNativeAudio ? ' · áudio' : ''}</span>}
    </div>
    {(!options.workerReady || (fixed ? !fixedReady : !modeState?.available)) && <p className="panel-note" role="status">
      {options.workerReady ? 'Confira o motor e o modo de vídeo disponíveis.' : 'A geração de vídeo está temporariamente indisponível.'}
    </p>}
    {draft.refs.map((id,i) => <ReferencePicker key={`${destination}/${draft.mode}/${i}`} projectId={destination}
      label={directed ? ['Preparação','Contato','Separação','Recuperação'][i] : draft.mode === 'reference' ? 'Referência '+(i+1) : i === 0 ? 'Âncora inicial' : 'Âncora final'} value={id}
      exclude={draft.refs.filter((_,n) => n !== i).concat(draft.guide)} onChange={id => change({...draft,refs:draft.refs.map((old,n)=> n === i ? id : old)})} />)}
    {directed && draft.motion && <MotionStudio key={draft.refs.join('/')} refs={draft.refs} motion={draft.motion} change={motion=>change({...draft,motion})} />}
    {draft.mode === 'reference' && !directed && <>
      {referenceCounts.length > 0 && <p className="panel-note">{referenceCounts.length === 1
        ? `Este modo aceita ${referenceCounts[0]} ${referenceCounts[0] === 1 ? 'referência' : 'referências'}.`
        : `Este modo aceita ${referenceCounts[0]} a ${referenceCounts.at(-1)} referências.`}</p>}
      {modeState?.reasons.includes('VIDEO_REFERENCE_INPUTS_UNVERIFIED') && <p className="panel-note">As entradas de referência do motor não puderam ser confirmadas.</p>}
      {modeState?.reasons.some(reason => ['PIKA_LORA_HASH_MISMATCH', 'OMNI_WILLIAN_LORA_HASH_MISMATCH'].includes(reason)) && <p className="panel-note">O arquivo LoRA deste modo diverge da versão conferida.</p>}
      <div className="workspace-actions">
        {draft.refs.length < (referenceCounts.at(-1) ?? 0) && <button type="button" onClick={() => change({...draft, refs:[...draft.refs,'']})}>Adicionar referência</button>}
        {draft.refs.length > (referenceCounts[0] ?? 1) && <button type="button" onClick={() => change({...draft, refs:draft.refs.slice(0,-1)})}>Remover última referência</button>}
      </div>
    </>}
    {draft.mode === 'reference' && draft.refs.filter(Boolean).length >= 2 && <details><summary>Função das imagens na continuidade</summary>
      {['Âncora inicial','Âncora final','Guia do meio'].map((label,i)=>{
        const chosen=draft.lightingAnchorAssetIds ?? []
        return <label key={label} className="field">{label}<select value={draft.refs.includes(chosen[i]) ? chosen[i] : ''}
          disabled={i>0 && !draft.refs.includes(chosen[i-1])}
          onChange={e=>change({...draft,lightingAnchorAssetIds:e.target.value ? [...chosen.slice(0,i),e.target.value] : chosen.slice(0,i)})}>
          <option value="">Sem vínculo</option>{draft.refs.map((id,n)=>id && !chosen.slice(0,i).includes(id) && <option key={id} value={id}>Imagem {n+1}</option>)}</select></label>})}
      {draft.profileId === 'h3_singularity_abiray_turbo4' && <p className="panel-note">O H3 recebe as âncoras nos quadros de abertura, encerramento e meio do take.</p>}
    </details>}
    {fixed && <><p className="panel-note">Use três quadros 16:9 alinhados do mesmo plano. O guia entra no meio do take.</p>
      <ReferencePicker key={destination} projectId={destination} label="Quadro-guia" value={draft.guide} exclude={draft.refs} onChange={guide => change({...draft,guide})} /></>}
    <details className="cinema-options">
      <summary>Opções de vídeo {engine && <span>· {engine.name}</span>}</summary>
      <div className="cinema-options-fields">
      {engineSelect}
    {['h3_singularity_abiray_int8','h3_singularity_abiray_turbo4'].includes(draft.profileId) && <label className="field flow-pill-field"><span>Aceleração com realismo 1,5</span>
      <select value={draft.spectrum === false ? 'sage' : 'both'} onChange={e=>change({...draft,spectrum:e.target.value==='both'})}>
        <option value="both">Sage + Spectrum</option><option value="sage">Sage</option></select></label>}
    {!(['h3_singularity_abiray_int8','h3_singularity_abiray_turbo4'].includes(draft.profileId) && draft.fifteenSeconds) && tierSelect}
      {direction}
      {draft.profileId === 'h3_base_native_v1' && draft.mode === 'first' && <label className="field">Enquadramento final
      <select aria-label="Enquadramento final" value={draft.useSavedCameraPlan ? 'saved' : draft.cameraProfile ?? ''} onChange={e => change({...draft,
        cameraProfile: e.target.value ? 'center_zoom_125' : undefined, useSavedCameraPlan: e.target.value === 'saved'})}>
        <option value="">Livre</option>
        <option value="center_zoom_125" disabled={!engine?.cameraProfiles?.center_zoom_125?.available}>Zoom central de 1,25×</option>
        {(savedZoom || draft.useSavedCameraPlan) && <option value="saved" disabled={!savedZoom?.ready}>Zoom do plano salvo · 1,25×</option>}
      </select>
      {savedZoom && !savedZoom.ready && <span className="panel-note">O zoom do plano salvo usa Animação, Draft e orientação Horizontal.</span>}
      {draft.cameraProfile && <span className="panel-note">O H3 recebe a imagem inicial e um recorte central para o último quadro. O movimento entre os dois é gerado.</span>}
    </label>}
    {draft.cameraProfile && draft.refs[0] && tier && <div className="camera-guides">
      {['Guia inicial', 'Guia final · 1,25×'].map((label, i) => <figure key={label}>
        <div style={{ aspectRatio: draft.orientation === 'landscape' ? tier.width / tier.height : tier.height / tier.width }}>
          <img src={'/v1/assets/' + draft.refs[0] + '/thumbnail'} alt="" style={{transform: i ? 'scale(1.25)' : undefined}} />
        </div><figcaption>{label}</figcaption>
      </figure>)}
    </div>}
      {!fixed && <label className="field">Orientação do vídeo<select aria-label="Orientação do vídeo" value={draft.orientation} onChange={e => changeFormat({orientation:e.target.value as ShotDraft['orientation']})}>
        <option value="landscape">Horizontal</option><option value="portrait">Vertical</option></select></label>}
    {!fixed && <details onToggle={e=>setShowAdapters(e.currentTarget.open)}><summary>Compatibilidade de LoRAs deste modo</summary>
      {adapters.loading && <p role="status">Consultando arquivos locais…</p>}
      {adapters.error && <button type="button" onClick={adapters.reload}>Consultar LoRAs novamente</button>}
      {adapters.data?.items.map(item=><p key={item.filename}>{item.filename} · {adapterState[item.compatibility]}
        {item.compatibility === 'bound' && item.sha256 && <> · SHA-256 <code title={item.sha256}>{item.sha256.slice(0, 12)}</code></>}
        <LoRALicense evidence={item.licenseEvidence} /></p>)}
      {adapters.data?.items.length === 0 && <p>Nenhuma LoRA indexada.</p>}
    </details>}
      </div>
    </details>
  </>
}
