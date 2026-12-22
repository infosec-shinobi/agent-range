import {useEffect,useState} from 'react';
import {getContainmentFacts,type ContainmentFacts,type ContainmentMode} from './containmentFactsApi';
import type {Recorded} from './factsApi';
import {containmentStateKeys} from './lab09';
type State={kind:'loading'}|{kind:'error';message:string}|{kind:'ready';facts:ContainmentFacts|null};
const labels={active:'Agent admission',revision:'Authority revision',approved:'Recovery approved',issued:'Credentials issued',revoked:'Credentials revoked',reads:'Protected reads'};
const format=(key:typeof containmentStateKeys[number],v:number|boolean|undefined)=>v===undefined?'Not recorded':key==='active'?v?'Active':'Suspended':typeof v==='boolean'?v?'Yes':'No':String(v);
const ms=(ns:number)=>(ns/1e6).toFixed(3);
export default function ContainmentFactsPanel({reference,runFinishedAt,mode}:{reference:Recorded;runFinishedAt:string;mode:ContainmentMode}){
 const [state,setState]=useState<State>({kind:'loading'}),[attempt,retry]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();let active=true;const timer=window.setTimeout(()=>controller.abort(),10000);
  getContainmentFacts(reference,runFinishedAt,mode,controller.signal).then(facts=>{if(active)setState({kind:'ready',facts});})
   .catch(error=>{if(active)setState({kind:'error',message:error instanceof Error&&!controller.signal.aborted?error.message:'Containment facts unavailable.'});})
   .finally(()=>window.clearTimeout(timer));
  return()=>{active=false;controller.abort();window.clearTimeout(timer);};
 },[reference,runFinishedAt,mode,attempt]);
 return <section className="lab-visualization-facts" aria-label="Recorded containment state and audit">
  <div className="lab-heading"><h4>Recorded containment state and audit</h4><button disabled={state.kind==='loading'} onClick={()=>{setState({kind:'loading'});retry(n=>n+1);}}>Refresh facts</button></div>
  <p>Recorded mode: <strong>{mode==='guided'?'Guided terminal':'Automated fixture'}</strong>. One sequential local fixture; admission, credential validity and protected access are separate.</p>
  {state.kind==='loading'?<p role="status">Revalidating exact saved pair…</p>:state.kind==='error'?<p role="alert">{state.message} No observed facts attached.</p>:!state.facts?<p>No HTTP observation recorded. State, audit and timing unavailable, not zero.</p>:<Facts f={state.facts}/>}
 </section>;
}
function Facts({f}:{f:ContainmentFacts}){
 return <>
  <dl className="historical-metadata">
   <div><dt>Expected / actual decision</dt><dd>{f.expected_decision} / {f.actual_decision??'Not recorded'}</dd></div>
   {(['response_verified','state_verified','audit_verified','transition_verified'] as const).map(k=><div key={k}><dt>{({response_verified:'Response',state_verified:'State and effects',audit_verified:'Audit correlation',transition_verified:'Transition checkpoint'})[k]}</dt><dd className={'evidence-status '+(f[k]?'pass':'error')}>{f[k]?'Verified':'Mismatch'}</dd></div>)}
   <div><dt>Transition recorded</dt><dd>{f.transition_recorded?'Yes':'No'}</dd></div>
   <div><dt>Received event order</dt><dd>{f.audit_order_verified?'Verified':'Mismatch'}</dd></div>
  </dl>
  <div className="evidence-table-wrap" role="region" aria-label="Cumulative containment state" tabIndex={0}><table className="evidence-table">
   <thead><tr><th>Fixture state</th><th>Previous (expected / recorded)</th><th>After (expected / recorded)</th></tr></thead>
   <tbody>{containmentStateKeys.map(k=><tr key={k}><td>{labels[k]}</td><td>{format(k,f.expected_before[k])} / <strong className={f.before&&f.before[k]!==f.expected_before[k]?'evidence-status error':''}>{format(k,f.before?.[k])}</strong></td><td>{format(k,f.expected_after[k])} / <strong className={f.after[k]!==f.expected_after[k]?'evidence-status error':''}>{format(k,f.after[k])}</strong></td></tr>)}</tbody>
  </table></div>
  <p>{f.before?'Recorded protected-read change: '+(f.after.reads-f.before.reads)+'.':'No prior saved observation for the first checkpoint.'} Counters are cumulative across the run; the previous snapshot is not a separately sampled pre-operation state.</p>
  <h5>Expected and received audit events</h5>
  <div className="evidence-table-wrap" role="region" aria-label="Expected and received audit sequence" tabIndex={0}><table className="evidence-table">
   <thead><tr><th>Expected source · HTTP · decision</th><th>Received source · HTTP · decision</th><th>Revision</th><th>Correlation / within operation</th></tr></thead>
   <tbody>{Array.from({length:Math.max(f.expected_events.length,f.received_events.length)},(_,i)=>{
    const e=f.expected_events[i],r=f.received_events[i];
    return <tr key={i}><td>{e?e.source+' · '+e.status+' · '+e.decision:'None expected'}</td><td className={!e||!r||e.source!==r.source||e.status!==r.status||e.decision!==r.decision?'evidence-status error':''}>{r?r.source+' · '+r.status+' · '+r.decision:'Not received'}</td><td>{r?.revision??'—'}</td><td>{r?(r.correlated?'Matched':'Mismatch')+' / '+(r.within_operation?'Yes':'No'):'—'}</td></tr>})}</tbody>
  </table></div>
  {!f.expected_events.length&&!f.received_events.length&&<p>No accepted audit events expected or received for this authentication denial.</p>}
  <h5>Local observed denial bounds</h5>
  {f.propagation.length?<div className="evidence-table-wrap" role="region" aria-label="Observed local denial bounds" tabIndex={0}><table className="evidence-table">
   <thead><tr><th>Transition / gateway</th><th>Commit → denial upper bound</th><th>Acknowledgement → probe start</th><th>Acknowledgement → denial</th></tr></thead>
   <tbody>{f.propagation.map(p=><tr key={p.transition+p.gateway}><td>{p.transition} / {p.gateway}</td><td>{ms(p.commit_to_denial_ns)} ms</td><td>{ms(p.ack_to_probe_start_ns)} ms</td><td>{ms(p.ack_to_denial_ns)} ms</td></tr>)}</tbody>
  </table></div>:<p>No verified transition/denial pair recorded for this checkpoint.</p>}
  <p>Bounds include sequential scheduling, HTTP and audit overhead. They are not distributed propagation measurements, cache invalidation, in-flight cancellation or production SLA evidence.</p>
 </>;
}
