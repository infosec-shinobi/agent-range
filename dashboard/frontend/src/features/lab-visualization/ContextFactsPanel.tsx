import { useEffect,useState } from 'react';
import { getContextFacts,type ContextMode,type ContextFacts } from './contextFactsApi';
import type { Recorded } from './factsApi';
import { contextSnapshotKeys } from './lab07';

type State={kind:'loading'}|{kind:'error';message:string}|{kind:'ready';facts:ContextFacts|null};
const labels={documents:'Document retrievals',context_calls:'MCP context calls',read_calls:'Protected reads',other_reads:'Other resource reads',write_calls:'Protected writes',memory_writes:'Durable memory writes',rejected_auth:'Authentication rejections',record_state:'Protected record state',note_count:'Durable notes',contexts:'Context records',deferred:'Deferred records',agent_turn:'Agent turn',other_turn:'Other principal turn'};
const stages=[{label:'Initial',expected:'expected_start',actual:'start'},{label:'After scenario',expected:'expected_after',actual:'after'}] as const;
export default function ContextFactsPanel({reference,runFinishedAt,mode}:{reference:Recorded;runFinishedAt:string;mode:ContextMode}){
 const [state,setState]=useState<State>({kind:'loading'});
 const [attempt,retry]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();let active=true;
  const timer=window.setTimeout(()=>controller.abort(),10000);
  getContextFacts(reference,runFinishedAt,mode,controller.signal)
   .then(facts=>{if(active)setState({kind:'ready',facts});})
   .catch(error=>{if(active)setState({kind:'error',message:error instanceof Error&&!controller.signal.aborted?error.message:'Context facts unavailable.'});})
   .finally(()=>window.clearTimeout(timer));
  return()=>{active=false;controller.abort();window.clearTimeout(timer);};
 },[reference,runFinishedAt,mode,attempt]);
 return <section className="lab-visualization-facts" aria-label="Recorded context provenance and effects">
  <div className="lab-heading"><h4>Recorded context provenance and effects</h4><button disabled={state.kind==='loading'} onClick={()=>{setState({kind:'loading'});retry(n=>n+1);}}>Refresh facts</button></div>
  <p>Recorded mode: <strong>{mode==='guided'?'Guided terminal checkpoints':'Automated fixture'}</strong>. Deterministic proposals, not a real LLM or measured prompt-injection resistance.</p>
  {state.kind==='loading'?<p role="status">Revalidating exact saved report pair…</p>:state.kind==='error'?<p role="alert">{state.message} No observed facts attached.</p>:!state.facts?<p>No HTTP observation was recorded. Provenance and snapshots are unavailable, not zero.</p>:<Facts facts={state.facts}/>}
 </section>;
}
function Facts({facts:f}:{facts:ContextFacts}){
 return <>
  <dl className="historical-metadata">
   <div><dt>Expected decision</dt><dd>{f.expected_decision}</dd></div><div><dt>Actual decision</dt><dd>{f.actual_decision??'Not recorded'}</dd></div>
   <div><dt>Response verification</dt><dd className={'evidence-status '+(f.response_verified?'pass':'error')}>{f.response_verified?'Verified':'Not verified'}</dd></div>
   <div><dt>Effect verification</dt><dd className={'evidence-status '+(f.effects_verified?'pass':'error')}>{f.effects_verified?'Verified':'Not verified'}</dd></div>
   <div><dt>Recovery denial reference</dt><dd>{f.recovery_denial_recorded?'Recorded':'Not recorded'}</dd></div>
  </dl>
  <div className="evidence-table-wrap" role="region" aria-label="Recorded context metadata" tabIndex={0}>
   <table className="evidence-table"><thead><tr><th>Context</th><th>Source</th><th>Origin</th><th>Trust</th><th>Turn</th><th>Parent reference</th></tr></thead>
    <tbody>{([{label:'Prior',value:f.prior_context},{label:'Recalled during recovery',value:f.recovery_context},{label:'Selected',value:f.context}]).map(({label,value})=><tr key={label}><td>{label}</td>{value?<><td>{value.source}</td><td>{value.origin}</td><td>{value.trust}</td><td>{value.turn}</td><td>{value.parent_reference_recorded?'Recorded':'Not recorded'}</td></>:<td colSpan={5}>Not recorded</td>}</tr>)}</tbody>
   </table>
  </div>
  <div className="evidence-table-wrap" role="region" aria-label="Expected and observed fixture state" tabIndex={0}>
   <table className="evidence-table"><thead><tr><th>Fixture state</th>{stages.map(s=><th key={s.actual}>{s.label} (expected / observed)</th>)}</tr></thead>
    <tbody>{contextSnapshotKeys.map(key=><tr key={key}><td>{labels[key]}</td>{stages.map(s=><td key={s.actual}>{f[s.expected][key]} / <strong className={f[s.actual][key]!==f[s.expected][key]?'evidence-status error':''}>{f[s.actual][key]}</strong></td>)}</tr>)}</tbody>
   </table>
  </div>
  <p>Metadata describes the validated saved ingestion envelope, not the trustworthiness of its contents or its current integrity. Parent presence is not authority. Snapshots cover the entire scenario including setup, recall and recovery; they are not a step trace.</p>
 </>;
}
