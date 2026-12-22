import {readScenarioFacts,type Recorded} from './factsApi.ts';
import {retirementCases,retirementStateKeys,initialState,type RetirementState,type AuditEvent} from './lab10.ts';

export type RetirementMode='automated'|'guided';
export type ReceivedAudit=AuditEvent&{correlated:boolean;within_operation:boolean};
export type RetirementFacts={
 expected_decision:string;actual_decision:string|null;response_verified:boolean;state_verified:boolean;
 inventory_expected:boolean;inventory_verified:boolean;audit_verified:boolean;audit_order_verified:boolean;
 expected_before:RetirementState;before:RetirementState|null;expected_after:RetirementState;after:RetirementState;
 inventory:RetirementState|null;expected_events:AuditEvent[];received_events:ReceivedAudit[];
};
type Obj=Record<string,unknown>;
const object=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const count=(v:unknown,max=128):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0&&v<=max;
const grant=(v:unknown)=>v===null||['valid','revoked','expired'].includes(v as string);
const review=(v:unknown)=>v===null||count(v,10);
const state=(v:unknown):v is RetirementState=>object(v)&&Object.keys(v).length===retirementStateKeys.length&&
 ['active','retired'].includes(v.original as string)&&['pending','active'].includes(v.successor as string)&&
 count(v.revision,10)&&review(v.pending_review_revision)&&review(v.activation_review_revision)&&
 ['approved','record_archived','successor_record_active','job_cancelled','orphan_record','orphan_job'].every(k=>typeof v[k]==='boolean')&&
 ['primary_grant','deferred_grant','successor_grant'].every(k=>grant(v[k]))&&
 Array.isArray(v.residual_grants)&&v.residual_grants.length<=3&&v.residual_grants.every(x=>['original-primary','original-job','successor'].includes(x))&&
 ['original','custodian'].includes(v.record_owner as string)&&['original_reads','successor_reads','job_dispatches'].every(k=>count(v[k]));
export const equalRetirementField=(a:RetirementState,b:RetirementState,k:typeof retirementStateKeys[number])=>
 k==='residual_grants'?a.residual_grants.length===b.residual_grants.length&&a.residual_grants.every((v,i)=>v===b.residual_grants[i]):a[k]===b[k];
const equal=(a:RetirementState,b:RetirementState)=>retirementStateKeys.every(k=>equalRetirementField(a,b,k));
const decisions=new Set([...retirementCases.map(c=>c.expectedDecision),'allowed','invalid_token','expired','resource_unavailable','gateway_unavailable','invalid_request']);
const event=(v:unknown):v is AuditEvent=>object(v)&&['registry','gateway','resource','scheduler'].includes(v.source as string)&&
 count(v.status,599)&&v.status>=100&&decisions.has(v.decision as string);
const received=(v:unknown):v is ReceivedAudit=>object(v)&&Object.keys(v).length===5&&
 typeof v.correlated==='boolean'&&typeof v.within_operation==='boolean'&&event(v);
const sameEvent=(a:AuditEvent,b:AuditEvent)=>a.source===b.source&&a.status===b.status&&a.decision===b.decision;
const sameEvents=(a:AuditEvent[],b:AuditEvent[])=>a.length===b.length&&a.every((e,i)=>sameEvent(e,b[i]));

export async function getRetirementFacts(reference:Recorded,runFinishedAt:string,mode:RetirementMode,signal:AbortSignal):Promise<RetirementFacts|null>{
 const {identity,assertion}=reference;
 const index=retirementCases.findIndex(c=>c.scenarioId===assertion.scenario),design=retirementCases[index];
 if(identity.lab_id!=='lab-10'||!design||!['automated','guided'].includes(mode))throw new Error('Unsupported retirement identity or mode.');
 const value=await readScenarioFacts(reference,runFinishedAt,{validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided'},signal);
 if(assertion.actual===null&&value.observation===null)return null;
 const f=value.observation;
 if(assertion.actual===null||!object(f)||f.expected_decision!==design.expectedDecision||
   !(f.actual_decision===null||decisions.has(f.actual_decision as string))||
   !['response_verified','state_verified','inventory_expected','inventory_verified','audit_verified','audit_order_verified'].every(k=>typeof f[k]==='boolean')||
   !state(f.expected_before)||!state(f.expected_after)||!state(f.after)||(index===0?f.before!==null:!state(f.before))||
   !equal(f.expected_before,index?retirementCases[index-1].after:initialState)||!equal(f.expected_after,design.after)||
   !(f.inventory===null||state(f.inventory))||f.inventory_expected!==(design.expectedDecision==='inventory')||
   !Array.isArray(f.expected_events)||f.expected_events.length>128||!f.expected_events.every(e=>event(e)&&Object.keys(e).length===3)||
   !sameEvents(f.expected_events,design.expectedEvents)||!Array.isArray(f.received_events)||f.received_events.length>128||!f.received_events.every(received))
   throw new Error('The retirement facts could not be verified.');
 const inventoryOk=f.inventory_expected?f.inventory!==null&&equal(f.inventory,design.after):f.inventory===null;
 const auditOk=f.audit_order_verified&&sameEvents(f.received_events,f.expected_events)&&f.received_events.every(e=>e.correlated&&e.within_operation);
 const responseOk=assertion.actual===assertion.expected&&f.actual_decision===design.expectedDecision&&inventoryOk;
 if((f.response_verified&&!responseOk)||f.audit_verified!==auditOk||f.state_verified!==equal(f.after,design.after)||
   f.inventory_verified!==inventoryOk||
   (assertion.outcome==='pass'&&(!responseOk||!f.response_verified||!f.state_verified||!f.audit_verified||!f.inventory_verified)))
   throw new Error('Inconsistent retirement state, inventory or audit facts.');
 return f as RetirementFacts;
}
