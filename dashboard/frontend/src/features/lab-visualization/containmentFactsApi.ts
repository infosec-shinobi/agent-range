import {readScenarioFacts,type Recorded} from './factsApi.ts';
import {containmentCases,containmentStateKeys,initialState,type ContainmentState,type AuditEvent,type Gateway} from './lab09.ts';

export type ContainmentMode='automated'|'guided';
export type ReceivedAudit=AuditEvent&{revision:number;correlated:boolean;within_operation:boolean};
export type PropagationBound={transition:'suspend'|'revoke';gateway:Gateway;commit_to_denial_ns:number;ack_to_probe_start_ns:number;ack_to_denial_ns:number};
export type ContainmentFacts={
 expected_decision:string;actual_decision:string|null;response_verified:boolean;state_verified:boolean;
 audit_verified:boolean;audit_order_verified:boolean;transition_recorded:boolean;transition_verified:boolean;
 expected_before:ContainmentState;before:ContainmentState|null;expected_after:ContainmentState;after:ContainmentState;
 expected_events:AuditEvent[];received_events:ReceivedAudit[];propagation:PropagationBound[];
};
type Obj=Record<string,unknown>;
const object=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const count=(v:unknown,max=128):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0&&v<=max;
const state=(v:unknown):v is ContainmentState=>object(v)&&Object.keys(v).length===containmentStateKeys.length&&
 typeof v.active==='boolean'&&typeof v.approved==='boolean'&&['revision','issued','revoked','reads'].every(k=>count(v[k]));
const equal=(a:ContainmentState,b:ContainmentState)=>containmentStateKeys.every(k=>a[k]===b[k]);
const decisions=new Set([...containmentCases.map(c=>c.expectedDecision),'invalid_token','resource_unavailable','invalid_request']);
const sources=['authority','gateway-a','gateway-b','resource'];
const event=(v:unknown):v is AuditEvent=>object(v)&&sources.includes(v.source as string)&&
 count(v.status,599)&&v.status>=100&&decisions.has(v.decision as string);
const received=(v:unknown):v is ReceivedAudit=>object(v)&&Object.keys(v).length===6&&
 count(v.revision,10)&&typeof v.correlated==='boolean'&&typeof v.within_operation==='boolean'&&event(v);
const sameEvent=(a:AuditEvent,b:AuditEvent)=>a.source===b.source&&a.status===b.status&&a.decision===b.decision;
const sameEvents=(a:AuditEvent[],b:AuditEvent[])=>a.length===b.length&&a.every((e,i)=>sameEvent(e,b[i]));
const bound=(v:unknown):v is PropagationBound=>object(v)&&Object.keys(v).length===5&&
 ['suspend','revoke'].includes(v.transition as string)&&['gateway-a','gateway-b'].includes(v.gateway as string)&&
 count(v.commit_to_denial_ns,Number.MAX_SAFE_INTEGER)&&count(v.ack_to_probe_start_ns,Number.MAX_SAFE_INTEGER)&&
 count(v.ack_to_denial_ns,Number.MAX_SAFE_INTEGER)&&v.commit_to_denial_ns>=v.ack_to_denial_ns&&v.ack_to_denial_ns>=v.ack_to_probe_start_ns;
const denialId=(p:PropagationBound)=>(p.transition==='suspend'?'suspended':'revoked')+'-'+p.gateway.slice(-1);

export async function getContainmentFacts(reference:Recorded,runFinishedAt:string,mode:ContainmentMode,signal:AbortSignal):Promise<ContainmentFacts|null>{
 const {identity,assertion}=reference;
 const index=containmentCases.findIndex(c=>c.scenarioId===assertion.scenario),design=containmentCases[index];
 if(identity.lab_id!=='lab-09'||!design||!['automated','guided'].includes(mode))throw new Error('Unsupported containment identity or mode.');
 const value=await readScenarioFacts(reference,runFinishedAt,{validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided'},signal);
 if(assertion.actual===null&&value.observation===null)return null;
 const f=value.observation;
 if(assertion.actual===null||!object(f)||f.expected_decision!==design.expectedDecision||
   !(f.actual_decision===null||decisions.has(f.actual_decision as string))||
   !['response_verified','state_verified','audit_verified','audit_order_verified','transition_recorded','transition_verified'].every(k=>typeof f[k]==='boolean')||
   !state(f.expected_before)||!state(f.expected_after)||!state(f.after)||(index===0?f.before!==null:!state(f.before))||
   !equal(f.expected_before,index?containmentCases[index-1].after:initialState)||!equal(f.expected_after,design.after)||
   !Array.isArray(f.expected_events)||f.expected_events.length>128||!f.expected_events.every(e=>event(e)&&Object.keys(e).length===3)||
   !sameEvents(f.expected_events,design.expectedEvents)||!Array.isArray(f.received_events)||f.received_events.length>128||!f.received_events.every(received)||
   !Array.isArray(f.propagation)||f.propagation.length>2||!f.propagation.every(bound))
   throw new Error('The containment facts could not be verified.');
 const expectedTransition=['suspend','revoke'].includes(design.scenarioId);
 const auditOk=f.audit_order_verified&&sameEvents(f.received_events,f.expected_events)&&
   f.received_events.every(e=>e.correlated&&e.within_operation&&e.revision===design.after.revision);
 const responseOk=assertion.actual===assertion.expected&&f.actual_decision===design.expectedDecision;
 const propagation=f.propagation as PropagationBound[];
 if((f.response_verified&&!responseOk)||f.audit_verified!==auditOk||f.state_verified!==equal(f.after,design.after)||
   (f.transition_verified&&f.transition_recorded!==expectedTransition)||
   (!expectedTransition&&!f.transition_recorded&&!f.transition_verified)||
   (propagation.length>0&&assertion.outcome!=='pass')||
   new Set(propagation.map(p=>p.transition+'/'+p.gateway)).size!==propagation.length||
   !propagation.every(p=>p.transition===design.scenarioId||denialId(p)===design.scenarioId)||
   (assertion.outcome==='pass'&&/^(suspended|revoked)-[ab]$/.test(design.scenarioId)&&propagation.length!==1)||
   (assertion.outcome==='pass'&&(!responseOk||!f.response_verified||!f.state_verified||!f.audit_verified||!f.transition_verified)))
   throw new Error('Inconsistent containment state/audit facts.');
 return f as ContainmentFacts;
}
