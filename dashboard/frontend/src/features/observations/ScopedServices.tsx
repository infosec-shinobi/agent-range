import {useEffect,useRef,useState} from 'react';
import Topology from '../topology/Topology';
import {getObservationScopes,getScopedInventory} from './api';
import {agedInventory,receiveInventory,nodeStatus,scopeKey,scopedTopology,serviceNames,type Scope,type Observation,type Received} from './model';

const showDate=(value:string|null)=>value===null?'Not observed':new Date(value).toLocaleString();
const human=(value:string)=>value.replaceAll('_',' ');
const ingestionLabels={
  accepted:'Accepted snapshot',duplicate:'Unchanged snapshot',missing:'Snapshot missing',rejected:'Snapshot rejected',
} as const;

function ObservationDetails({row}:{row:Observation}){
  const {health,deployment}=row;
  return <dl className="observation-fields">
    <dt>Configured intent</dt><dd>{row.intent} · local operator</dd>
    <dt>Deployment</dt><dd>{deployment.state} · {deployment.freshness}<small>{human(deployment.reason)} · {showDate(deployment.observed_at)}</small></dd>
    <dt>Health</dt><dd><strong className={'service-'+health.state}>{health.state}</strong><small>{human(health.reason)} · {showDate(health.checked_at)}</small>
      {health.last_known_state!==null&&<small>Last known: {health.last_known_state}</small>}
      {health.method!==null&&<small>Internal HTTP · {health.http_status===null?'No HTTP status':'HTTP '+health.http_status} · {health.duration_ms} ms</small>}
    </dd>
    <dt>Adapter coverage</dt><dd>{row.coverage}</dd>
    <dt>Control effectiveness</dt><dd>Not assessed</dd>
  </dl>;
}

export function ScopedServices({scope}:{scope:Scope}){
  const [received,setReceived]=useState<Received|null>(null);
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState(false);
  const [attempt,setAttempt]=useState(0);
  const last=useRef<Received|null>(null);
  useEffect(()=>{
    const timer=window.setInterval(()=>{
      if(last.current){
        const aged={...last.current,inventory:agedInventory(last.current,Date.now(),performance.now())};
        last.current=aged;setReceived(current=>current?aged:null);
      }
    },1000);
    return ()=>window.clearInterval(timer);
  },[]);
  useEffect(()=>{
    let active=true, next:number|undefined, deadline:number|undefined, controller:AbortController|undefined;
    async function refresh(){
      if(!active)return;
      controller=new AbortController();
      const current=controller;
      setBusy(true);
      deadline=window.setTimeout(()=>current.abort(),8000);
      try{
        const inventory=await getScopedInventory(scope,current.signal);
        if(!active)return;
        current.signal.throwIfAborted();
        const snapshot=receiveInventory(last.current,inventory,Date.now(),performance.now());
        last.current=snapshot;setReceived(snapshot);setError(false);
      }catch{
        if(active){setReceived(null);setError(true)}
      }finally{
        window.clearTimeout(deadline);
        if(active){setBusy(false);next=window.setTimeout(refresh,10000)}
      }
    }
    void refresh();
    return ()=>{active=false;controller?.abort();window.clearTimeout(deadline);window.clearTimeout(next)};
  },[scope,attempt]);
  const view=received?.inventory??null;
  const annotations=view?Object.fromEntries(view.observations.map(row=>[row.service_id,{
    ...nodeStatus(row),details:<ObservationDetails row={row}/>,
  }])):{};
  return <section aria-label="Registered scope observations">
    <div className="lab-heading"><div><h2>{scope.scope_id}</h2><small>Generation: {scope.generation} · {scope.profile}</small></div>
      <button disabled={busy} onClick={()=>{setBusy(true);setAttempt(a=>a+1)}}>Refresh observations</button></div>
    <p>Read-only refresh every 10 seconds after each request. Deployment inspection remains a trusted terminal action; no Docker operation is triggered here.</p>
    {busy&&<p role="status">{view?'Refreshing observations…':'Loading scoped observations…'}</p>}
    {error&&<p role="alert">Scoped observations unavailable or the scope changed. Refresh registered scopes and select the current generation.</p>}
    {view&&<>
      <p role="status">Collector: {ingestionLabels[view.ingestion]}{(view.ingestion==='missing'||view.ingestion==='rejected')?' — previous accepted samples may remain until expired.':''}</p>
      <Topology data={scopedTopology} nodeAnnotations={annotations} context={<p>Node color indicates observed health only. Select a service to inspect its separate deployment, intent and coverage.</p>}/>
      <div className="cards service-grid">{view.observations.map(row=><article className="lab-card service-card" key={row.service_id}>
        <h2>{serviceNames[row.service_id]}</h2><ObservationDetails row={row}/>
      </article>)}</div>
    </>}
  </section>;
}

export default function ScopeSelector({hostView}:{hostView:React.ReactNode}){
  const [scopes,setScopes]=useState<Scope[]|null>(null);
  const [error,setError]=useState(false);
  const [attempt,setAttempt]=useState(0);
  const [selection,setSelection]=useState('host-loopback');
  useEffect(()=>{
    let active=true;const controller=new AbortController();
    const timer=window.setTimeout(()=>controller.abort(),8000);
    getObservationScopes(controller.signal).then(value=>{if(active){controller.signal.throwIfAborted();setScopes(value);setError(false)}})
      .catch(()=>{if(active){setScopes(null);setError(true)}}).finally(()=>window.clearTimeout(timer));
    return ()=>{active=false;controller.abort();window.clearTimeout(timer)};
  },[attempt]);
  const scope=scopes?.find(item=>scopeKey(item)===selection);
  return <>
    <div className="scope-picker topology-controls">
      <label htmlFor="observation-scope">Observation scope</label>
      <select id="observation-scope" value={selection} onChange={event=>setSelection(event.target.value)}>
        <option value="host-loopback">Host loopback (unscoped)</option>
        {selection!=='host-loopback'&&!scope&&<option value={selection} disabled>Previously selected scope</option>}
        {scopes?.map(item=><option key={scopeKey(item)} value={scopeKey(item)}>{item.scope_id} · {item.profile}</option>)}
      </select>
      <button disabled={scopes===null&&!error} onClick={()=>{setScopes(null);setError(false);setAttempt(n=>n+1)}}>Refresh registered scopes</button>
    </div>
    {error?<p role="alert">Registered scopes unavailable. Host-loopback observations remain independent.</p>:
      scopes===null?<p role="status">Loading registered scopes…</p>:
      scopes.length===0?<p>No registered scopes. Register an optional internal collector from the trusted terminal to enable scoped observations.</p>:null}
    {selection==='host-loopback'?hostView:scope?<ScopedServices key={scopeKey(scope)} scope={scope}/>:
      scopes!==null&&<p role="alert">This generation is no longer registered. Select a current scope or return to host loopback.</p>}
  </>;
}
