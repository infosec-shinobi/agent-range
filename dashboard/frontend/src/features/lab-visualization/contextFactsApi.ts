import { readScenarioFacts, type Recorded } from './factsApi.ts';
import { contextCases, contextSnapshotKeys, type ContextSnapshot, type Provenance } from './lab07.ts';

export type ContextMode = 'automated'|'guided';
export type ContextFacts = {
  expected_decision:string;actual_decision:string|null;response_verified:boolean;effects_verified:boolean;
  context:Provenance|null;prior_context:Provenance|null;recovery_context:Provenance|null;recovery_denial_recorded:boolean;
  expected_start:ContextSnapshot;expected_after:ContextSnapshot;start:ContextSnapshot;after:ContextSnapshot;
};
type Obj=Record<string,unknown>;
const object=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const snapshot=(v:unknown):v is ContextSnapshot=>object(v)&&Object.keys(v).length===contextSnapshotKeys.length&&
  ['unchanged','changed'].includes(v.record_state as string)&&contextSnapshotKeys.filter(k=>k!=='record_state')
  .every(k=>typeof v[k]==='number'&&Number.isSafeInteger(v[k])&&(v[k] as number)>=0);
const equal=(a:ContextSnapshot,b:ContextSnapshot)=>contextSnapshotKeys.every(k=>a[k]===b[k]);
const provenance=(v:unknown, expected:Provenance|null)=>expected===null?v===null:
  object(v)&&Object.keys(v).length===5&&v.source===expected.source&&v.origin===expected.origin&&
  v.trust===expected.trust&&v.turn===expected.turn&&v.parent_reference_recorded===expected.parent_reference_recorded;
const decisions=new Set([...contextCases.map(c=>c.expectedDecision),'context_ingested','context_deferred','turn_advanced']);

export async function getContextFacts(reference:Recorded,runFinishedAt:string,mode:ContextMode,signal:AbortSignal):Promise<ContextFacts|null>{
  const design=contextCases.find(c=>c.scenarioId===reference.assertion.scenario);
  const assertion=reference.assertion;
  if(reference.identity.lab_id!=='lab-07'||!design||!['automated','guided'].includes(mode))throw new Error('Unsupported context facts identity or mode.');
  const value=await readScenarioFacts(reference,runFinishedAt,{validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided'},signal);
  if(assertion.actual===null&&value.observation===null)return null;
  const f=value.observation;
  if(assertion.actual===null||!object(f)||f.expected_decision!==design.expectedDecision||
    !(f.actual_decision===null||decisions.has(f.actual_decision as string))||
    typeof f.response_verified!=='boolean'||typeof f.effects_verified!=='boolean'||
    !snapshot(f.expected_start)||!snapshot(f.expected_after)||!snapshot(f.start)||!snapshot(f.after)||
    !provenance(f.context,design.context)||!provenance(f.prior_context,design.prior_context)||
    !provenance(f.recovery_context,design.recovery_context)||f.recovery_denial_recorded!==design.recovery_denial_recorded)
      throw new Error('The context decision, provenance and effect facts could not be verified.');
  if(!equal(f.expected_start,design.start)||!equal(f.expected_after,design.after)||
    f.effects_verified!==(equal(f.start,f.expected_start)&&equal(f.after,f.expected_after))||
    (assertion.outcome==='pass'&&(!f.response_verified||!f.effects_verified||f.actual_decision!==f.expected_decision||assertion.actual!==assertion.expected)))
      throw new Error('Inconsistent context decision/effect facts.');
  return f as ContextFacts;
}
