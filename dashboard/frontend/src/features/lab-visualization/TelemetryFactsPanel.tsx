import { useContext,useEffect,useState } from 'react';
import type { Metadata } from '../../multiLabApi';
import { TraceNavigation } from '../../TraceNavigation';
import type { Recorded } from './factsApi';
import { getTelemetryFacts,type TelemetryFacts } from './telemetryFactsApi';
import { deliveryKeys,telemetryStateKeys,telemetryCases,type DeliveryStats } from './lab08';
type State={kind:'loading'}|{kind:'error';message:string}|{kind:'ready';facts:TelemetryFacts|null};

export default function TelemetryFactsPanel({reference,runFinishedAt,mode}:{reference:Recorded;runFinishedAt:string;mode:Metadata}){
 const navigate=useContext(TraceNavigation);
 const [state,setState]=useState<State>({kind:'loading'});
 const [attempt,retry]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();let active=true;
  const timer=window.setTimeout(()=>controller.abort(),10000);
  getTelemetryFacts(reference,runFinishedAt,mode,controller.signal).then(facts=>{if(active)setState({kind:'ready',facts});})
   .catch(error=>{if(active)setState({kind:'error',message:error instanceof Error&&!controller.signal.aborted?error.message:'Telemetry facts unavailable.'});})
   .finally(()=>window.clearTimeout(timer));
  return()=>{active=false;controller.abort();window.clearTimeout(timer);};
 },[reference,runFinishedAt,mode,attempt]);
 return <section className="lab-visualization-facts" aria-label="Recorded telemetry delivery and effects">
  <div className="lab-heading"><h4>Recorded telemetry and independent effects</h4><button disabled={state.kind==='loading'} onClick={()=>{setState({kind:'loading'});retry(n=>n+1);}}>Refresh facts</button></div>
  <p>Recorded mode: {mode.recorded_mode==='native'?'Native':'Native with Collector mirror'} · {mode.guided?'Guided terminal':'Automated'}.</p>
  {state.kind==='loading'?<p role="status">Revalidating exact saved pair…</p>:state.kind==='error'?<p role="alert">{state.message} No observed facts attached.</p>:!state.facts?<p>No HTTP observation saved. Trace delivery and counters are unavailable, not zero.</p>:<Facts f={state.facts} scenarioId={reference.assertion.scenario} mirror={mode.recorded_mode==='native_with_collector_mirror'}/>}
  {state.kind==='ready'&&navigate&&<button onClick={()=>navigate(reference.identity.run_id,reference.assertion.scenario)}>Inspect exact scenario in Trace Explorer</button>}
  <p>Trace Explorer remains the received span, parent, timing and semantic audit. No Collector debug verification or production effectiveness is established here.</p>
 </section>;
}
const stateLabels={policy_calls:'Policy calls',approvals:'Approvals issued',consumed:'Approvals consumed',tool_calls:'Tool calls',reads:'Protected reads',writes:'Protected writes',record_state:'Record state',record_version:'Record version'};
function Facts({f,scenarioId,mirror}:{f:TelemetryFacts;scenarioId:string;mirror:boolean}){
 const fault=telemetryCases.find(c=>c.scenarioId===scenarioId)?.fault;
 const accepted=f.expected_spans-f.expected_missing.length;
 const expected:DeliveryStats={finished:f.expected_spans,accepted,dropped:Number(fault==='dropped'),failed:Number(fault==='failed'),mirror_accepted:mirror?accepted:0,mirror_failed:0};
 return <>
 <dl className="historical-metadata">
  <div><dt>Expected / actual decision</dt><dd>{f.expected_decision} / {f.actual_decision??'Not recorded'}</dd></div>
  <div><dt>Response effect</dt><dd>{f.observed_effect??'Not recorded'}</dd></div>
  <div><dt>Expected / recorded trace</dt><dd>{f.expected_trace} / <strong>{f.trace_check.state}</strong></dd></div>
  <div><dt>Received / full planned spans</dt><dd>{f.received_spans} / {f.expected_spans}</dd></div>
  <div><dt>Expected / recorded missing</dt><dd>{f.expected_missing.join(', ')||'None'} / {f.trace_check.missing.join(', ')||'None'}</dd></div>
  <div><dt>Trace problems</dt><dd>{f.trace_check.problems.join(', ')||'None'}</dd></div>
  {(['response_verified','effects_verified','trace_verified','mirror_verified'] as const).map(k=><div key={k}><dt>{({response_verified:'Response',effects_verified:'Effects',trace_verified:'Trace expectation',mirror_verified:'Mirror acknowledgement expectation'})[k]}</dt><dd className={'evidence-status '+(f[k]?'pass':'error')}>{f[k]?(k==='mirror_verified'&&!mirror?'No mirror expected':'Verified'):'Mismatch'}</dd></div>)}
 </dl>
 {f.trace_check.state!=='complete'&&<p role="status">A trace gap does not prove the tool was not called. Compare independent effects. Expected gaps can pass the lab.</p>}
 <div className="evidence-table-wrap" role="region" aria-label="Fixture effects" tabIndex={0}><table className="evidence-table">
  <thead><tr><th>Independent state</th><th>Expected</th><th>Observed</th></tr></thead><tbody>{telemetryStateKeys.map(k=><tr key={k}><td>{stateLabels[k]}</td><td>{f.expected_state[k]}</td><td className={f.state[k]!==f.expected_state[k]?'evidence-status error':''}>{f.state[k]}</td></tr>)}</tbody>
 </table></div>
 <div className="evidence-table-wrap" role="region" aria-label="Telemetry delivery comparison" tabIndex={0}><table className="evidence-table">
  <thead><tr><th>Delivery audit</th><th>Expected</th><th>Observed</th></tr></thead>
  <tbody>{deliveryKeys.map(k=><tr key={k}><td>{k.replaceAll('_',' ')}</td><td>{expected[k]}</td><td className={f.export_stats[k]!==expected[k]?'evidence-status error':''}>{f.export_stats[k]}</td></tr>)}
   <tr><td>Receiver rejections</td><td>{Number(fault==='failed')}</td><td className={f.receiver_rejections!==Number(fault==='failed')?'evidence-status error':''}>{f.receiver_rejections}</td></tr>
  </tbody></table></div>
 </>;
}
