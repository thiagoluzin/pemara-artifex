import { useState } from 'react'
import { useWorkspaceAction, useWorkspaceResource } from './api'
import type { Asset } from './types'

type Point = {name: string; x: number; y: number}
type Profile = {version: string; direction: string; master: {source: string; sha256: string; points: Point[]}}

export function SceneLighting({projectId, assets, writable}: {projectId:string; assets: Asset[]; writable:boolean}) {
  const url = '/v1/projects/' + projectId + '/scene-lighting'
  const state = useWorkspaceResource<{profile: Profile | null}>(url)
  const action = useWorkspaceAction()
  const profile = state.data?.profile
  const [id, select] = useState('')
  const [mode, setMode] = useState('master')
  const [points, setPoints] = useState<Point[]>([])
  const [direction, setDirection] = useState('')
  const images = assets.filter(a => a.kind === 'image' && a.previewUrl)
  const image = images.find(a => a.id === id)
  return <details className="workspace-panel"><summary>Continuidade de luz</summary>
    <p>{profile ? 'Mestre · ' + (images.find(a=>a.id === profile.master.source)?.filename ?? profile.master.sha256) : 'Escolha o quadro de referência da luz do cenário.'}</p>
    {writable && <><label className="field">Referência<select value={id} onChange={e=>{ select(e.target.value); setPoints([]) }}>
      <option value="">Escolher imagem</option>{images.map(a=><option key={a.id} value={a.id}>{a.filename}</option>)}</select></label>
    {profile && <label className="field">Aplicação<select value={mode} onChange={e=>{setMode(e.target.value); setPoints([])}}>
      <option value="master">Definir mestre</option><option value="angle">Calibrar outro ângulo</option></select></label>}
    {image?.previewUrl && <><p>Clique em três superfícies fixas e identifique cada material.</p><img src={image.previewUrl} alt="Marcar superfícies na referência de luz" style={{width:'100%',height:'auto',cursor:'crosshair'}} onClick={e=>{
      if(points.length===3) return
      const box=e.currentTarget.getBoundingClientRect()
      setPoints([...points,{name:mode==='angle' ? profile?.master.points[points.length].name ?? '' : '',x:(e.clientX-box.left)/box.width,y:(e.clientY-box.top)/box.height}])
    }}/>
    {points.map((p,i)=><label className="field" key={i}>Material {i+1} · {Math.round(p.x*100)}%, {Math.round(p.y*100)}%
      <input value={p.name} maxLength={80} readOnly={mode==='angle'} onChange={e=>setPoints(points.map((v,j)=>j===i?{...v,name:e.target.value}:v))}/></label>)}
    <button type="button" onClick={()=>setPoints([])}>Remarcar superfícies</button>
    <label className="field">Fontes, sombras e mudanças de luz previstas<textarea value={direction} maxLength={1200} onChange={e=>setDirection(e.target.value)}/></label>
    <button type="button" disabled={!state.data || action.busy || points.length!==3 || !points.every(p=>p.name.trim()) || !direction.trim()} onClick={async()=>{
      if(await action.json(url,'POST',{assetId:id,mode,direction,points,expectedVersion:profile?.version ?? null})) {setPoints([]); select(''); state.reload()}
    }}>Salvar referência de luz</button></>}</>}
    {(state.error || action.error) && <p role="alert">{state.error || action.error?.message}</p>}
  </details>
}
