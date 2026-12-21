import type { Metadata } from '../../multiLabApi.ts';
import { readScenarioFacts,type Recorded } from './factsApi.ts';
import { telemetryCases,telemetryStateKeys,deliveryKeys,spanNames,type TelemetryState,type DeliveryStats,type SpanName } from './lab08.ts';

export type TelemetryMode='native'|'native_with_collector_mirror';
export type TelemetryFacts={
 expected_decision:string;actual_decision:string|null;observed_effect:'none'|'read'|'write'|null;
 response_verified:boolean;effects_verified:boolean;trace_verified:boolean;mirror_verified:boolean;
 expected_state:TelemetryState;state:TelemetryState;expected_trace:'complete'|'incomplete';expected_missing:SpanName[];
 expected_spans:number;received_spans:number;trace_check:{state:'complete'|'incomplete'|'invalid';missing:SpanName[];problems:string[]};
 export_stats:DeliveryStats;receiver_rejections:number;
};
type Obj=Record<string,unknown>;
const object=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const count=(v:unknown,max=Number.MAX_SAFE_INTEGER):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0&&v<=max;
const state=(v:unknown):v is TelemetryState=>object(v)&&Object.keys(v).length===telemetryStateKeys.length&&
 ['unchanged','changed'].includes(v.record_state as string)&&telemetryStateKeys.filter(k=>k!=='record_state').every(k=>count(v[k]));
const equal=(a:TelemetryState,b:TelemetryState)=>telemetryStateKeys.every(k=>a[k]===b[k]);
const delivery=(v:unknown):v is DeliveryStats=>object(v)&&Object.keys(v).length===deliveryKeys.length&&deliveryKeys.every(k=>count(v[k],32));
const decisions=new Set([...telemetryCases.map(c=>c.expectedDecision),'allowed','approval_granted']);
const problems=['unexpected_span','duplicate_span','trace_id_mismatch','run_scope_mismatch','semantic_mismatch','invalid_span','parent_mismatch','time_order_mismatch'];
const enumeration=(v:unknown,allowed:readonly string[]):v is string[]=>Array.isArray(v)&&v.every(x=>typeof x==='string'&&allowed.includes(x))&&new Set(v).size===v.length;
const same=(a:readonly string[],b:readonly string[])=>a.length===b.length&&a.every((v,i)=>v===b[i]);
export function isTelemetryMetadata(v:Metadata|undefined):v is Metadata&{recorded_mode:TelemetryMode;guided:boolean}{
 return v?.validation_scope==='native_report_pair'&&['native','native_with_collector_mirror'].includes(v.recorded_mode)&&typeof v.guided==='boolean';
}
export async function getTelemetryFacts(reference:Recorded,runFinishedAt:string,mode:Metadata,signal:AbortSignal):Promise<TelemetryFacts|null>{
 const {identity,assertion}=reference;
 const design=telemetryCases.find(c=>c.scenarioId===assertion.scenario);
 if(identity.lab_id!=='lab-08'||!design||!isTelemetryMetadata(mode))throw new Error('Unsupported telemetry identity or mode.');
 const value=await readScenarioFacts(reference,runFinishedAt,mode,signal);
 if(assertion.actual===null&&value.observation===null)return null;
 const f=value.observation;
 if(assertion.actual===null||!object(f)||f.expected_decision!==design.expectedDecision||
   !(f.actual_decision===null||decisions.has(f.actual_decision as string))||!(f.observed_effect===null||['none','read','write'].includes(f.observed_effect as string))||
   !['response_verified','effects_verified','trace_verified','mirror_verified'].every(k=>typeof f[k]==='boolean')||
   !state(f.expected_state)||!state(f.state)||!equal(f.expected_state,design.state)||
   f.expected_spans!==design.expectedSpans||f.expected_trace!==(design.fault?'incomplete':'complete')||
   !enumeration(f.expected_missing,spanNames)||!same(f.expected_missing,design.expectedMissing)||
   !count(f.received_spans,32)||!delivery(f.export_stats)||!count(f.receiver_rejections,32)||
   !object(f.trace_check)||!['complete','incomplete','invalid'].includes(f.trace_check.state as string)||
   !enumeration(f.trace_check.missing,spanNames)||!enumeration(f.trace_check.problems,problems))
   throw new Error('The telemetry facts could not be verified.');
 const check=f.trace_check,stats=f.export_stats,missing=check.missing as string[],issues=check.problems as string[];
 const accepted=design.expectedSpans-design.expectedMissing.length;
 const traceOk=check.state===f.expected_trace&&same(missing,design.expectedMissing)&&!issues.length&&
   f.receiver_rejections===Number(design.fault==='failed')&&f.received_spans===stats.accepted&&
   stats.finished===design.expectedSpans&&stats.accepted===accepted&&stats.dropped===Number(design.fault==='dropped')&&stats.failed===Number(design.fault==='failed');
 const mirrorOk=stats.mirror_failed===0&&stats.mirror_accepted===(mode.recorded_mode==='native_with_collector_mirror'?accepted:0);
 const responseOk=assertion.actual===assertion.expected&&f.actual_decision===design.expectedDecision&&
   f.observed_effect===(design.state.reads?'read':design.state.writes?'write':'none');
 if(check.state!==(issues.length?'invalid':missing.length?'incomplete':'complete')||
   f.effects_verified!==equal(f.state,design.state)||f.trace_verified!==traceOk||f.mirror_verified!==mirrorOk||
   (f.response_verified&&!responseOk)||(assertion.outcome==='pass'&&(!f.response_verified||!f.effects_verified||!f.trace_verified||!f.mirror_verified)))
   throw new Error('Inconsistent telemetry/effect facts.');
 return f as TelemetryFacts;
}
