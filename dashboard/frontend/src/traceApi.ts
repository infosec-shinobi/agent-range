export type Outcome = 'pass' | 'fail' | 'error' | 'not_run';
export type TraceSummary = {run_id:string; finished_at:string; outcome:Outcome; observed_scenarios:number; mode:string};
type Attributes = Record<string, string | number>;
export type ExpectedSpan = {name:string; parent:string|null; service:string; attributes:Attributes; events:string[]; status_code:number};
export type Span = {name:string; service:string; span_id:string; trace_id:string; parent_span_id:string|null;
  start_unix_nano:string; end_unix_nano:string; attributes:Attributes; events:{name:string;time_unix_nano:string}[]; status_code:number;kind:number};
type Counters = Record<string,number|string>;
export type Observation = {trace_id:string;actual:number;actual_decision:string|null;observed_effect:string|null;state:Counters;
  response_verified:boolean;effects_verified:boolean;trace_verified:boolean;mirror_verified:boolean;
  trace_check:{state:'complete'|'incomplete'|'invalid';missing:string[];problems:string[]};
  export_stats:Record<string,number>;receiver_rejections:number;spans:Span[]};
export type Scenario = {id:string;title:string;controls:string[];outcome:Outcome;expected_http:number;expected_decision:string;
  expected_state:Counters;expected_trace:string;expected_missing:string[];expected_spans:ExpectedSpan[];observed:Observation|null};
export type TraceRun = TraceSummary & {schema_version:1;lab_id:'lab-08';manifest_sha256:string;manifest_matches:true;
  scope:string;policy_revision:string;transport:string;guided:boolean;started_at:string;cleanup:string;
  control_effectiveness:'not_assessed';collector_debug_verified:false;integrity:'structural_consistency_only';scenarios:Scenario[]};
export type TraceList = {runs:TraceSummary[];invalid_pairs:number;pending_pairs:number;scan_limit_reached:boolean};

const prefix='/api/v1/telemetry/lab-08/runs';
export const validRunId=(v:string)=>/^[0-9a-f]{32}$/.test(v)&&v!=='0'.repeat(32);
// A handoff is for the exact completed dashboard-owned Lab 08 report,
// not whichever saved report happens to be newest in the independent explorer.
export function traceHandoffId(run:{lab_id:string;run_id:string;project:string;status:string;evidence_path:string|null}):string|null {
  return run.lab_id==='lab-08' && validRunId(run.run_id) &&
    run.project==='ar-telemetry-local-'+run.run_id && ['pass','fail','error'].includes(run.status) &&
    run.evidence_path==='data/lab-08/evidence/'+run.run_id+'.json' ? run.run_id : null;
}
/** No implicit scenario substitution when a scoped walkthrough hands off a selection. */
export function traceInitialScenario(run:TraceRun,requested?:string):string|null {
  if(requested===undefined)return run.scenarios[0]?.id??null;
  return run.scenarios.filter(s=>s.id===requested).length===1?requested:null;
}
type Obj=Record<string,unknown>;
const object=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const string=(v:unknown):v is string=>typeof v==='string';
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(string);
const fields=(v:Obj,ks:string[])=>ks.every(k=>string(v[k]));
const int=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
const nullable=(v:unknown)=>v===null||string(v);
const attrs=(v:unknown)=>object(v)&&Object.values(v).every(x=>string(x)||int(x));
const outcome=(v:unknown)=>['pass','fail','error','not_run'].includes(String(v));
const date=(v:unknown)=>string(v)&&Number.isFinite(Date.parse(v));
const nanos=(v:unknown):v is string=>string(v)&&/^[1-9][0-9]{0,19}$/.test(v);
const summary=(v:unknown):v is TraceSummary=>object(v)&&fields(v,['run_id','mode'])&&validRunId(v.run_id as string)&&date(v.finished_at)&&outcome(v.outcome)&&int(v.observed_scenarios)&&v.observed_scenarios<=8;
const expected=(v:unknown)=>object(v)&&fields(v,['name','service'])&&nullable(v.parent)&&attrs(v.attributes)&&strings(v.events)&&int(v.status_code);
const span=(v:unknown)=>object(v)&&fields(v,['name','service','span_id','trace_id'])&&nullable(v.parent_span_id)&&nanos(v.start_unix_nano)&&nanos(v.end_unix_nano)&&BigInt(v.end_unix_nano)>=BigInt(v.start_unix_nano)&&attrs(v.attributes)&&int(v.kind)&&int(v.status_code)&&Array.isArray(v.events)&&v.events.every(e=>object(e)&&string(e.name)&&nanos(e.time_unix_nano));
const observed=(v:unknown)=>object(v)&&string(v.trace_id)&&int(v.actual)&&nullable(v.actual_decision)&&nullable(v.observed_effect)&&attrs(v.state)&&['response_verified','effects_verified','trace_verified','mirror_verified'].every(k=>typeof v[k]==='boolean')&&object(v.trace_check)&&['complete','incomplete','invalid'].includes(String(v.trace_check.state))&&strings(v.trace_check.missing)&&strings(v.trace_check.problems)&&object(v.export_stats)&&Object.values(v.export_stats).every(int)&&int(v.receiver_rejections)&&Array.isArray(v.spans)&&v.spans.length<=32&&v.spans.every(span);
const scenario=(v:unknown)=>object(v)&&fields(v,['id','title','expected_decision','expected_trace'])&&strings(v.controls)&&outcome(v.outcome)&&int(v.expected_http)&&attrs(v.expected_state)&&strings(v.expected_missing)&&Array.isArray(v.expected_spans)&&v.expected_spans.length<=9&&v.expected_spans.every(expected)&&(v.observed===null||observed(v.observed));

async function fetchLocal(path:string,signal:AbortSignal){
  const response=await fetch(path,{signal,cache:'no-store'});
  if(!response.ok) throw new Error(response.status===404?'Report pair unavailable, invalid or stale.':response.status===409?'Run completion unconfirmed. Wait for verified completion.':response.status===422?'Report pair invalid or inconsistent.':'Trace evidence unavailable.');
  return response;
}
export async function getTraceList(signal:AbortSignal):Promise<TraceList>{
  const v:unknown=await (await fetchLocal(prefix,signal)).json();
  if(!object(v)||!Array.isArray(v.runs)||v.runs.length>100||!v.runs.every(summary)||!int(v.invalid_pairs)||!int(v.pending_pairs)||typeof v.scan_limit_reached!=='boolean')throw new Error('Unexpected trace list.');
  return {runs:v.runs,invalid_pairs:v.invalid_pairs,pending_pairs:v.pending_pairs,scan_limit_reached:v.scan_limit_reached};
}
export async function getTraceRun(id:string,signal:AbortSignal):Promise<TraceRun>{
  if(!validRunId(id))throw new Error('Enter a valid Lab 08 run ID.');
  const v:unknown=await (await fetchLocal(prefix+'/'+id,signal)).json();
  if(!object(v)||!summary(v)||v.run_id!==id)throw new Error('Unexpected run identity.');
  const data=v as TraceSummary & Obj;
  if(data.schema_version!==1||data.lab_id!=='lab-08'||data.manifest_matches!==true||data.control_effectiveness!=='not_assessed'||data.collector_debug_verified!==false||data.integrity!=='structural_consistency_only'||!fields(data,['manifest_sha256','scope','policy_revision','transport','cleanup'])||!date(data.started_at)||typeof data.guided!=='boolean'||!Array.isArray(data.scenarios)||data.scenarios.length!==8||!data.scenarios.every(scenario))throw new Error('Unexpected trace report.');
  return data as TraceRun;
}
export async function exportTraceRun(id:string,signal:AbortSignal){
  if(!validRunId(id))throw new Error('Invalid run ID.');
  return (await fetchLocal(prefix+'/'+id+'/export',signal)).blob();
}
