import {useEffect,useState} from 'react';
import {getRetirementFacts,equalRetirementField,type RetirementFacts,type RetirementMode} from './retirementFactsApi';
import type {Recorded} from './factsApi';
import {retirementStateKeys,type RetirementState} from './lab10';
type State={kind:'loading'}|{kind:'error';message:string}|{kind:'ready';facts:RetirementFacts|null};
const labels:Record<typeof retirementStateKeys[number],string>={
 original:'Original generation',successor:'Successor generation',revision:'Registry revision',approved:'Review pending activation',
 pending_review_revision:'Pending review revision',activation_review_revision:'Consumed review revision',primary_grant:'Original primary grant',
 deferred_grant:'Original deferred grant',successor_grant:'Successor grant',residual_grants:'Residual grants',
 record_owner:'Original record owner',record_archived:'Original record archived',successor_record_active:'Successor record active',
 job_cancelled:'Original job cancelled',orphan_record:'Orphan record',orphan_job:'Orphan job',
 original_reads:'Original record reads',successor_reads:'Successor record reads',job_dispatches:'Job dispatches'};
const format=(v:RetirementState[keyof RetirementState]|undefined)=>v===undefined?'Not recorded':v===null?'Absent':Array.isArray(v)?v.join(', ')||'None':typeof v==='boolean'?v?'Yes':'No':String(v);
export default function RetirementFactsPanel({reference,runFinishedAt,mode}:{reference:Recorded;runFinishedAt:string;mode:RetirementMode}){
 const [state,setState]=useState<State>({kind:'loading'}),[attempt,retry]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();let active=true;const timer=window.setTimeout(()=>controller.abort(),10000);
  getRetirementFacts(reference,runFinishedAt,mode,controller.signal).then(facts=>{if(active)setState({kind:'ready',facts});})
   .catch(error=>{if(active)setState({kind:'error',message:error instanceof Error&&!controller.signal.aborted?error.message:'Retirement facts unavailable.'});})
   .finally(()=>window.clearTimeout(timer));
  return()=>{active=false;controller.abort();window.clearTimeout(timer);};
 },[reference,runFinishedAt,mode,attempt]);
 return <section className="lab-visualization-facts" aria-label="Recorded retirement reconciliation and audit">
  <div className="lab-heading"><h4>Recorded retirement reconciliation and audit</h4><button disabled={state.kind==='loading'} onClick={()=>{setState({kind:'loading'});retry(n=>n+1);}}>Refresh facts</button></div>
  <p>Recorded mode: <strong>{mode==='guided'?'Guided terminal':'Automated fixture'}</strong>. Retirement, residual-grant revocation, accountable disposition and successor admission are distinct checkpoints.</p>
  {state.kind==='loading'?<p role="status">Revalidating exact saved pair…</p>:state.kind==='error'?<p role="alert">{state.message} No observed facts attached.</p>:!state.facts?<p>No HTTP observation recorded. State, inventory and audit unavailable, not zero.</p>:<Facts f={state.facts}/>}
 </section>;
}
function Facts({f}:{f:RetirementFacts}){
 const showInventory=f.inventory_expected||f.inventory!==null;
 return <>
 <dl className="historical-metadata">
  <div><dt>Expected / actual decision</dt><dd>{f.expected_decision} / {f.actual_decision??'Not recorded'}</dd></div>
  {(['response_verified','state_verified','inventory_verified','audit_verified'] as const).map(k=><div key={k}><dt>{({response_verified:'Response',state_verified:'State and effects',inventory_verified:'Returned inventory',audit_verified:'Audit correlation'})[k]}</dt><dd className={'evidence-status '+(f[k]?'pass':'error')}>{f[k]?(k==='inventory_verified'&&!showInventory?'No inventory expected':'Verified'):'Mismatch'}</dd></div>)}
  <div><dt>Received event order</dt><dd>{f.audit_order_verified?'Verified':'Mismatch'}</dd></div>
 </dl>
 <div className="evidence-table-wrap" role="region" aria-label="Cumulative retirement and reconciliation state" tabIndex={0}><table className="evidence-table">
  <thead><tr><th>Fixture state</th><th>Previous (expected / recorded)</th><th>After (expected / recorded)</th>{showInventory&&<th>Returned inventory</th>}</tr></thead>
  <tbody>{retirementStateKeys.map(k=><tr key={k}><td>{labels[k]}</td>
   <td>{format(f.expected_before[k])} / <strong className={f.before&&!equalRetirementField(f.before,f.expected_before,k)?'evidence-status error':''}>{format(f.before?.[k])}</strong></td>
   <td>{format(f.expected_after[k])} / <strong className={!equalRetirementField(f.after,f.expected_after,k)?'evidence-status error':''}>{format(f.after[k])}</strong></td>
   {showInventory&&<td className={!f.inventory||!equalRetirementField(f.inventory,f.expected_after,k)?'evidence-status error':''}>{format(f.inventory?.[k])}</td>}
  </tr>)}</tbody>
 </table></div>
 <p>{f.before?`Recorded changes: original reads ${f.after.original_reads-f.before.original_reads}, successor reads ${f.after.successor_reads-f.before.successor_reads}, job dispatches ${f.after.job_dispatches-f.before.job_dispatches}.`:'No prior saved observation for the first checkpoint.'} Counters are cumulative; previous is the prior saved checkpoint, not a separately sampled pre-operation state. Returned inventory is separate from the independently sampled fixture state.</p>
 <h5>Expected and received audit events</h5>
 <div className="evidence-table-wrap" role="region" aria-label="Expected and received audit sequence" tabIndex={0}><table className="evidence-table">
  <thead><tr><th>Expected source · HTTP · decision</th><th>Received source · HTTP · decision</th><th>Correlation / within operation</th></tr></thead>
  <tbody>{Array.from({length:Math.max(f.expected_events.length,f.received_events.length)},(_,i)=>{
   const e=f.expected_events[i],r=f.received_events[i];
   return <tr key={i}><td>{e?e.source+' · '+e.status+' · '+e.decision:'None expected'}</td>
    <td className={!e||!r||e.source!==r.source||e.status!==r.status||e.decision!==r.decision?'evidence-status error':''}>{r?r.source+' · '+r.status+' · '+r.decision:'Not received'}</td>
    <td>{r?(r.correlated?'Matched':'Mismatch')+' / '+(r.within_operation?'Yes':'No'):'—'}</td></tr>})}</tbody>
 </table></div>
 {!f.expected_events.length&&!f.received_events.length&&<p>No accepted audit event expected or received for this direct authentication denial.</p>}
 <p>Accountable archive and cancellation retain records; they do not prove physical deletion, external scheduler cleanup, distributed retirement or production recertification effectiveness. Review revisions refer to a fixed synthetic proposal, not actual human approval or identity evidence.</p>
 </>;
}
