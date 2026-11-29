import { useEffect, useRef, useState } from 'react'
import { apiRequest } from './api'
import { defaultMotion } from './generation'
import type { MotionTiming } from './generation'
import type { Asset } from './types'

type Point = [number, number]
type Actor = { joints: (Point | null)[]; hip?: Point | null }
type Probe = { fps: number; frames: number; sampleStride: number; samples: {frame:number; actors:Actor[]}[]; extended: [number,number][]; extensionWindows?: [number,number][]; uncertain:number[] }
const labels = ['Preparação','Contato','Separação','Recuperação']
const bones = [[0,5],[0,6],[5,6],[5,7],[7,9],[6,8],[8,10],[5,11],[6,12],[11,12],[11,13],[13,15],[12,14],[14,16]]
function mix(a:Point,b:Point,t:number):Point { return [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t] }
function Pose({actors,prop}:{actors:Actor[];prop?:Point}) {
  return <svg viewBox="0 0 320 180" role="img" aria-label="Silhuetas dos dois intérpretes" className="motion-poses">
    <rect width="320" height="180" fill="#132438" />
    {actors.map((actor,i)=><g key={i} stroke={i ? '#ffc457' : '#87c8fa'} strokeWidth="3.5" strokeLinecap="round">
      {bones.map(([j,k])=>{const a=actor.joints[j], b=actor.joints[k]; return a&&b ? <line key={j+'-'+k} x1={320*a[0]} y1={180*a[1]} x2={320*b[0]} y2={180*b[1]} /> : null})}
    </g>)}
    {prop && <circle cx={320*prop[0]} cy={180*prop[1]} r="5" fill="#ff7543" />}
    {!actors.length && <text x="160" y="90" fill="white" fontSize="10" textAnchor="middle">Pose dos dois intérpretes incerta</text>}
  </svg>
}
async function probe(id:string) {
  return apiRequest<Probe>('/v1/assets/'+id+'/motion-review',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})
}
export function MotionStudio({refs,motion=defaultMotion,change,video}:{refs:string[];motion?:MotionTiming;change?:(value:MotionTiming)=>void;video?:Asset}) {
  const [guides,setGuides]=useState<Actor[][]>([])
  const [measured,setMeasured]=useState<Probe>()
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [frame,setFrame]=useState(0)
  const [playing,setPlaying]=useState(false)
  const [mark,setMark]=useState(0)
  const player=useRef<HTMLVideoElement>(null)
  const initial=useRef(0)
  const inFlight=useRef(false)
  const fps=measured?.fps || 24
  const last=measured ? measured.frames-1 : 123
  const knots=[0,motion.contact,motion.release,123]
  const idx=frame < knots[1] ? 0 : frame < knots[2] ? 1 : 2
  const ratio=Math.max(0,Math.min(1,(frame-knots[idx])/(knots[idx+1]-knots[idx])))
  const start=guides[idx],end=guides[idx+1]
  const actors=start?.length===2 && end?.length===2 ? start.map((a,i)=>({joints:a.joints.map((p,k)=>{
    const q=end[i].joints[k]; return p&&q ? mix(p,q,ratio) : null
  })})) : []
  const sample=measured?.samples[Math.min(measured.samples.length-1,Math.round(frame/(measured?.sampleStride||1)))]
  const origin=measured?.samples.find(s=>s.actors.length===2 && s.actors.every(a=>a.hip))
  const travel=sample?.actors.map((a,i)=>{
    const from=origin?.actors[i]?.hip
    return a.hip && from ? Math.round(100*(a.hip[0]-from[0])) : null
  })
  const early=guides.length && motion.action==='travel' && measured
    ? measured.extensionWindows?.filter(([a,b])=>b-a>=measured.sampleStride && b<motion.contact-measured.sampleStride)
    : undefined
  const prop=motion.propPoints && mix(motion.propPoints[idx],motion.propPoints[idx+1],ratio)
  function seek(n:number) {
    const f=Math.min(last,Math.max(0,n));setPlaying(false);setFrame(f)
    if(player.current?.readyState) {player.current.pause();player.current.currentTime=f/fps}
  }
  useEffect(()=>{
    if(!playing)return
    let id=0
    const at=performance.now()
    function tick(now:number) {
      const f=Math.min(last,player.current ? Math.floor(player.current.currentTime*fps) : initial.current+Math.floor((now-at)*fps/1000))
      setFrame(f)
      if(f>=last || player.current?.ended)setPlaying(false)
      else id=requestAnimationFrame(tick)
    }
    id=requestAnimationFrame(tick); return ()=>cancelAnimationFrame(id)
  },[playing,fps,last])
  async function analyze() {
    if(inFlight.current)return
    inFlight.current=true;setBusy(true);setError('')
    try {
      if(refs.length===4 && refs.every(Boolean)){
        const poses:Actor[][]=[]
        for(const id of refs) poses.push((await probe(id)).samples[0].actors)
        setGuides(poses)
      }
      if(video)setMeasured(await probe(video.id))
    }catch(e){setError(e instanceof Error?e.message:'Falha na leitura das poses.')}
    finally{inFlight.current=false;setBusy(false)}
  }
  return <section className="motion-studio" aria-label="Direção e análise do movimento">
    <strong>{video ? 'Comparar direção e movimento' : 'Ensaio dos dois intérpretes'}</strong>
    {change && <>
      <label className="field">Ação<select value={motion.action} onChange={e=>change({...motion,action:e.target.value as MotionTiming['action'],propPoints:undefined})}>
        <option value="travel">Deslocamento e reação</option><option value="lift">Receber o peso de um adereço</option></select></label>
      <div className="workspace-actions">{(['contact','release'] as const).map((k,i)=><label className="field" key={k}>{labels[i+1]} · quadro
        <input type="number" min={k==='contact'?1:motion.contact+1} max={k==='contact'?motion.release-1:122} value={motion[k]}
          onChange={e=>{const n=e.target.valueAsNumber;if(Number.isInteger(n)&&n>=Number(e.target.min)&&n<=Number(e.target.max))change({...motion,[k]:n})}} /></label>)}</div>
      {motion.action==='lift' && <><label className="field">Marcar centro do adereço<select value={mark} onChange={e=>setMark(Number(e.target.value))}>{labels.map((v,i)=><option value={i} key={v}>{v}</option>)}</select></label>
        {refs[mark] && <button type="button" className="motion-guide" aria-label="Indicar posição do adereço na guia" onClick={e=>{
          const r=e.currentTarget.getBoundingClientRect()
          const points:Point[]=motion.propPoints?.map(v=>[...v]) || [[.5,.5],[.5,.5],[.5,.5],[.5,.5]]
          points[mark]=[Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))]
          change({...motion,propPoints:points})
        }}><img src={'/v1/assets/'+refs[mark]+'/preview'} alt={labels[mark]} />
          {motion.propPoints && <span className="prop-marker" aria-hidden="true" style={{left:100*motion.propPoints[mark][0]+'%',top:100*motion.propPoints[mark][1]+'%'}} />}</button>}</>}
    </>}
    <button className="workspace-button" type="button" disabled={busy || (!video && (refs.length!==4||!refs.every(Boolean)))} onClick={()=>void analyze()}>
      {busy?'Lendo poses na CPU…':video?'Medir movimento do take':'Preparar ensaio de movimento'}</button>
    {error && <p role="alert">{error}</p>}
    {(guides.length>0 || measured) && <>
      <div className="motion-comparison">
        {!!guides.length && <figure><figcaption>Ensaio · poses interpoladas</figcaption><Pose actors={actors} prop={prop} /></figure>}
        {video && <figure><figcaption>Take gerado</figcaption><video ref={player} src={video.previewUrl??undefined} muted playsInline preload="metadata" /></figure>}
        {measured && <figure><figcaption>Poses medidas · quadro {sample?.frame} (a cada {measured.sampleStride} quadros)</figcaption><Pose actors={sample?.actors||[]} /></figure>}
      </div>
      <label className="field">Quadro {frame} · {(frame/fps).toFixed(2)} s<input type="range" min="0" max={last} step="1" value={frame} onChange={e=>seek(Number(e.target.value))} /></label>
      <div className="workspace-actions"><button type="button" onClick={()=>{
        if(playing){player.current?.pause();setPlaying(false);return}
        const n=frame>=last?0:frame;initial.current=n
        if(player.current){player.current.currentTime=n/fps;void player.current.play().catch(()=>setPlaying(false))}
        setPlaying(true)
      }}>{playing?'Pausar':'Reproduzir a 1×'}</button>
        {!!guides.length && knots.map((f,i)=><button type="button" key={labels[i]} onClick={()=>seek(f)}>{labels[i]} · {f}</button>)}</div>
      {measured && <>{travel?.length===2 && travel.every(n=>n!==null) && <p>Deslocamento horizontal desde o quadro {origin?.frame}, em % da largura da imagem · azul {travel[0]}% · amarelo {travel[1]}%.</p>}{!!early?.length && <div>Extensão antes do contato marcado no quadro {motion.contact}. Confira se houve uma ação extra.
        <div className="workspace-actions">{early.map(([a,b])=><button key={a} type="button" onClick={()=>seek(a)}>Ver extensão antecipada · {a}–{b}</button>)}</div></div>}<p>{measured.extended.length ? 'Perna elevada e estendida por pelo menos 0,35 s. Confira o contato nestes intervalos.' : 'Nenhum intervalo longo de extensão nas amostras legíveis.'}</p>
        <div className="workspace-actions">{measured.extended.map(([a,b])=><button type="button" key={a} onClick={()=>seek(a)}>Quadros {a}–{b}</button>)}</div>
        {!!measured.uncertain.length && <p>Leitura incerta em {measured.uncertain.length} amostras. <button type="button" onClick={()=>seek(measured.uncertain[0])}>Ver primeira</button></p>}</>}
    </>}
  </section>
}
