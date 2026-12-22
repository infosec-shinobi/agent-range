import {useEffect,useRef,useState} from 'react';
import {downloadBlob} from './download';
import {exportTraceRun,getTraceList,getTraceRun,traceInitialScenario,validRunId,type ExpectedSpan,type Span,type Scenario,type TraceList,type TraceRun} from './traceApi';

const value=(v:unknown)=>v===null||v===undefined?'—':String(v);
const duration=(s:Span)=>Number(BigInt(s.end_unix_nano)-BigInt(s.start_unix_nano))/1e6;
const pretty=(s:string)=>s.replaceAll('_',' ');
function Facts({items}:{items:[string,unknown][]}){
  return <dl className="trace-facts">{items.map(([k,v])=><div key={k}><dt>{pretty(k)}</dt><dd>{value(v)}</dd></div>)}</dl>;
}
function Check({label,passed}:{label:string;passed:boolean}){
  return <span className={passed?'trace-good':'trace-bad'}>{label}: {passed?'Verified':'Mismatch'}</span>;
}
function spanDepth(node:ExpectedSpan,graph:ExpectedSpan[]){
  let depth=0,current=node;
  while(current.parent&&depth<graph.length){const parent=graph.find(n=>n.name===current.parent);if(!parent)break;depth++;current=parent}
  return depth;
}
function TraceDetail({scenario}:{scenario:Scenario}){
  const o=scenario.observed;
  const spans=o?.spans??[];
  const [selection,setSelection]=useState<number|null>(null);
  const selected=selection===null?undefined:spans[selection];
  const earliest=spans.reduce<bigint|null>((m,s)=>m===null||BigInt(s.start_unix_nano)<m?BigInt(s.start_unix_nano):m,null)??0n;
  const latest=spans.reduce((m,s)=>BigInt(s.end_unix_nano)>m?BigInt(s.end_unix_nano):m,earliest);
  const range=Number(latest-earliest)||1;
  const graph=scenario.expected_spans;
  const inTree=(parent:string|null,seen:string[]=[]):ExpectedSpan[]=>graph.filter(s=>s.parent===parent&&!seen.includes(s.name)).flatMap(s=>[s,...inTree(s.name,[...seen,s.name])]);
  // The server supplies the fixed acyclic expectation. For invalid traces the observed IDs still remain separate.
  const tree=inTree(null);
  return <section className="lab-card trace-detail">
    <div className="lab-heading"><h2>{scenario.title}</h2><b className={'evidence-status '+scenario.outcome}>{scenario.outcome.replace('_',' ').toUpperCase()}</b></div>
    <p>Native controls: {scenario.controls.join(' · ')} · Scoped fixture assertions, not assessed control effectiveness.</p>
    <div className="trace-comparison">
      <div><h3>Expected</h3><Facts items={[[ 'HTTP',scenario.expected_http],['Decision',pretty(scenario.expected_decision)],['Trace',scenario.expected_trace],['Missing spans',scenario.expected_missing.join(', ')||'None']]}/></div>
      <div><h3>Observed</h3>{o?<><Facts items={[[ 'HTTP',o.actual],['Decision',pretty(o.actual_decision??'unknown')],['Trace',o.trace_check.state],['Response effect',o.observed_effect]]}/><div className="trace-checks"><Check label="Response" passed={o.response_verified}/><Check label="Effects" passed={o.effects_verified}/><Check label="Trace expectation" passed={o.trace_verified}/></div></>:<p>No observation was saved. Expected behavior is not evidence.</p>}</div>
    </div>
    {o&&<><p className="trace-id">Trace ID: <code>{o.trace_id}</code></p>
      {o.trace_check.state!=='complete'&&<div className="trace-alert" role="status"><strong>{o.trace_check.state==='invalid'?'Inconsistent telemetry':'Incomplete telemetry'}</strong><p>Missing: {o.trace_check.missing.join(', ')||'None identified'}. {o.trace_check.problems.length?'Problems: '+o.trace_check.problems.map(pretty).join(', ')+'. ':''}Missing spans do not prove a tool was not called or that no effect occurred.</p></div>}
    </>}
    <h3>Expected topology and received span timing</h3>
    <p>{o?'Select a received span to inspect its actual parent, decision, attributes and events. Solid bars show recorded timing relative to the first received span; missing nodes have no invented timing.':'This is the scenario design only; no received span timing is available.'}</p>
    <div className="trace-waterfall">
      <div className="trace-waterfall-head"><span>Expected span / parent</span><span>Receiver record</span><span>{o?'Relative timing (ms)':'Timing unavailable'}</span></div>
      {tree.map(node=>{
        const hits=spans.filter(s=>s.name===node.name);
        return <div className="trace-waterfall-row" key={node.name}>
          <div style={{paddingLeft:spanDepth(node,graph)*10}}><strong>{node.name}</strong><small>{node.parent?'↳ '+node.parent:'Root'} · {node.service}</small></div>
          <div className={!o?'':!hits.length?'trace-warning':hits.length>1?'trace-bad':'trace-good'}>{!o?'Not observed':!hits.length?'Missing':hits.length>1?'Duplicate':'Received'}</div>
          <div>{hits.map((s,i)=><button key={s.span_id+'-'+i} className="trace-timing" aria-pressed={selection===spans.indexOf(s)} onClick={()=>setSelection(spans.indexOf(s))} title={s.span_id}>
            <span className="trace-track"><span className="trace-bar" style={{left:100*Number(BigInt(s.start_unix_nano)-earliest)/range+'%',width:Math.max(.5,100*Number(BigInt(s.end_unix_nano)-BigInt(s.start_unix_nano))/range)+'%'}}/></span><span>{duration(s).toFixed(2)} ms</span></button>)}{!hits.length&&<span className="trace-no-timing">—</span>}</div>
        </div>
      })}
      {spans.filter(s=>!graph.some(n=>n.name===s.name)).map((s,i)=><div className="trace-waterfall-row" key={'unexpected-'+i}><span>{s.name}</span><span className="trace-bad">Unexpected</span><button onClick={()=>setSelection(spans.indexOf(s))}>Inspect {duration(s).toFixed(2)} ms</button></div>)}
    </div>
    {!graph.some(s=>s.name==='tool.execute')&&<p>Tool dispatch is not expected in this scenario. {o?'Check the independently recorded tool-call count below.':'No observed count is available.'}</p>}
    {selected&&<div className="trace-span-detail"><div className="lab-heading"><h3>Received span · {selected.name}</h3><button onClick={()=>setSelection(null)}>Close</button></div>
      <Facts items={[[ 'Span ID',selected.span_id],['Trace ID',selected.trace_id],['Parent span ID',selected.parent_span_id],['Service',selected.service],['OTLP status',selected.status_code],['Start (Unix ns)',selected.start_unix_nano],['End (Unix ns)',selected.end_unix_nano],...Object.entries(selected.attributes)]}/>
      {graph.find(n=>n.name===selected.name)&&<details><summary>Expected span semantics (design)</summary><Facts items={Object.entries(graph.find(n=>n.name===selected.name)!.attributes)}/><p>Expected events: {graph.find(n=>n.name===selected.name)!.events.join(', ')||'None'}</p></details>}
      <h4>Recorded events</h4>{selected.events.length?<ul>{selected.events.map((e,i)=><li key={i}>{e.name} · <code>{e.time_unix_nano}</code></li>)}</ul>:<p>No recorded events.</p>}
    </div>}
    <h3>Independent fixture state and effects</h3>
    <div className="trace-state-grid"><div><h4>Expected</h4><Facts items={Object.entries(scenario.expected_state)}/></div><div><h4>Observed</h4>{o?<Facts items={Object.entries(o.state)}/>:<p>No observed counters.</p>}</div></div>
    {o&&<><h3>Delivery audit</h3><Facts items={[...Object.entries(o.export_stats),['receiver rejections',o.receiver_rejections],['receiver spans',spans.length],['expected spans',graph.length]]}/>
      <p>Mirror acknowledgement: {o.export_stats.mirror_accepted||o.export_stats.mirror_failed?(o.mirror_verified?'matches expectation':'mismatch'):'not recorded as attempted'}. This is not Collector debug verification.</p></>}
  </section>;
}

export default function TraceExplorer({initialRunId=null,initialScenarioId}:{initialRunId?:string|null;initialScenarioId?:string}){
  const [list,setList]=useState<TraceList|null>(null);
  const [listError,setListError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const initial=initialRunId&&validRunId(initialRunId)?initialRunId:null;
  const [id,setId]=useState(initial??'');
  const [requested,setRequested]=useState<{id:string;scenarioId?:string}|null>(initial?{id:initial,scenarioId:initialScenarioId}:null);
  const [run,setRun]=useState<TraceRun|null>(null);
  const [error,setError]=useState('');
  const [scenarioId,setScenarioId]=useState('');
  const [filter,setFilter]=useState<'all'|'gaps'>('all');
  const [busy,setBusy]=useState(false);
  const [exportError,setExportError]=useState('');
  const exporting=useRef<AbortController|null>(null);
  useEffect(()=>{
    const c=new AbortController();let active=true;
    const timeout=window.setTimeout(()=>c.abort(),15000);
    getTraceList(c.signal).then(v=>{if(active)setList(v)}).catch(()=>{if(active)setListError('Saved run discovery unavailable. You can still try a specific run ID.')}).finally(()=>window.clearTimeout(timeout));
    return()=>{active=false;c.abort();window.clearTimeout(timeout)};
  },[refresh]);
  useEffect(()=>{
    if(!requested)return;
    const c=new AbortController();let active=true;
    const timeout=window.setTimeout(()=>c.abort(),8000);
    getTraceRun(requested.id,c.signal).then(v=>{if(active){const selected=traceInitialScenario(v,requested.scenarioId);if(selected===null){setError('Requested scenario is unavailable in this exact run.');return;}setRun(v);setScenarioId(selected)}}).catch(e=>{if(active)setError(e instanceof Error?e.message:'Report unavailable.')}).finally(()=>window.clearTimeout(timeout));
    return()=>{active=false;c.abort();window.clearTimeout(timeout)};
  },[requested]);
  useEffect(()=>()=>exporting.current?.abort(),[]);
  function open(value:string){
    exporting.current?.abort();exporting.current=null;setBusy(false);setExportError('');
    setRun(null);setError('');setScenarioId('');setFilter('all');setId(value);setRequested({id:value});
  }
  function refreshAudits(){
    setList(null);setListError('');setRefresh(v=>v+1);
    if(requested){
      exporting.current?.abort();exporting.current=null;setBusy(false);setExportError('');
      const retry={id:requested.id,scenarioId:scenarioId||requested.scenarioId};
      setRun(null);setError('');setRequested(retry);
    }
  }
  async function download(){
    if(!run||exporting.current)return;
    const c=new AbortController();exporting.current=c;setBusy(true);setExportError('');
    const timeout=window.setTimeout(()=>c.abort(),8000);
    try{const blob=await exportTraceRun(run.run_id,c.signal);c.signal.throwIfAborted();downloadBlob(blob,'agent-range-lab-08-'+run.run_id+'.json')}
    catch{if(exporting.current===c)setExportError('Export unavailable. Reopen the run to verify its current report pair.')}
    finally{window.clearTimeout(timeout);if(exporting.current===c){exporting.current=null;setBusy(false)}}
  }
  const visible=run?.scenarios.filter(s=>filter==='all'||(s.observed!==null&&s.observed.trace_check.state!=='complete'))??[];
  const selected=visible.find(s=>s.id===scenarioId)??visible[0];
  const received=run?.scenarios.reduce((n,s)=>n+(s.observed?.spans.length??0),0)??0;
  const expected=run?.scenarios.reduce((n,s)=>n+s.expected_spans.length,0)??0;
  const observed=run?.scenarios.filter(s=>s.observed!==null)??[];
  const complete=observed.filter(s=>s.observed?.trace_check.state==='complete').length;
  const gaps=observed.length-complete;
  return <section className="trace-explorer" aria-label="Lab 08 trace explorer">
    <div className="lab-card"><h2>Lab 08 · Saved telemetry</h2><p>Read-only audit of native synthetic HTTP/OTLP runs. Generate a native run in Autopilot or execute <code>python -m tools.run_telemetry_lab</code> from the repository root. Saved pairs use the same validation gates as Autopilot and Multi-lab history; current or retained incomplete runs are not shown until completion is confirmed. Historical CLI runs retain their recorded mode.</p>
      <form className="trace-form" onSubmit={e=>{e.preventDefault();if(validRunId(id.trim()))open(id.trim())}}>
        <label>Run ID<input value={id} onChange={e=>setId(e.target.value)} placeholder="32-character run ID" maxLength={32} /></label><button disabled={!validRunId(id.trim())} type="submit">Open trace</button>
      </form>
      <div className="lab-heading"><h3>Saved runs</h3><button onClick={refreshAudits}>Refresh</button></div>
      {listError&&<p role="alert">{listError}</p>}{!list&&!listError&&<p role="status">Checking saved reports…</p>}
      {list&&<>{list.scan_limit_reached?<p>Discovery limit reached. Open a specific run ID instead.</p>:list.runs.length?<div className="trace-run-list">{list.runs.map(r=><button key={r.run_id} aria-pressed={requested?.id===r.run_id} onClick={()=>open(r.run_id)}><code>{r.run_id}</code><span>{new Date(r.finished_at).toLocaleString()} · {r.outcome.toUpperCase()} · {r.observed_scenarios}/8 observed</span></button>)}</div>:<p>No verified saved runs found.</p>}{list.pending_pairs>0&&<p role="status">{list.pending_pairs} report pair(s) awaiting confirmed completion.</p>}{list.invalid_pairs>0&&<p role="status">{list.invalid_pairs} unavailable, invalid or stale report pair(s) excluded.</p>}</>}
    </div>
    {requested&&!run&&!error&&<p role="status">Validating report pair…</p>}{error&&<p role="alert">{error}</p>}
    {run&&<><div className="lab-card"><div className="lab-heading"><h2>Run audit</h2><button disabled={busy} onClick={()=>void download()}>{busy?'Verifying export…':'Download audit JSON'}</button></div>
      <p><code>{run.run_id}</code> · <b className={'evidence-status '+run.outcome}>{run.outcome.toUpperCase()}</b> · {pretty(run.mode)}</p>
      <div className="trace-kpis">{[['Received / full plan',received+'/'+expected],['Complete traces',complete],['Incomplete / invalid',gaps],['Scenarios observed',observed.length+'/8']].map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
      <p>Span completeness is separate from assertion outcome. Expected telemetry faults can pass the lab. This run pair was structurally checked at the last open or refresh against the current manifest; authenticity, production control effectiveness and actual Collector debug export are not established.</p>
      <details><summary>Evidence provenance</summary><Facts items={[[ 'Manifest SHA-256',run.manifest_sha256],['Scope',run.scope],['Policy revision',run.policy_revision],['Transport',run.transport],['Started',run.started_at],['Finished',run.finished_at],['Cleanup',run.cleanup],['Mode',run.guided?'guided':'automated']]}/></details>
      {exportError&&<p role="alert">{exportError}</p>}
      <div className="trace-filter"><button aria-pressed={filter==='all'} onClick={()=>setFilter('all')}>All scenarios</button><button aria-pressed={filter==='gaps'} onClick={()=>setFilter('gaps')}>Telemetry gaps ({gaps})</button></div>
      <div className="trace-scenario-list">{visible.map(s=><button key={s.id} aria-pressed={selected?.id===s.id} onClick={()=>setScenarioId(s.id)}><strong>{s.id}</strong><small>{s.outcome.toUpperCase()} · {s.observed?.trace_check.state??'not observed'}</small></button>)}</div>
      {!visible.length&&<p>No observed incomplete or invalid traces.</p>}
    </div>{selected&&<TraceDetail key={run.run_id+selected.id} scenario={selected}/>}</>}
  </section>;
}
