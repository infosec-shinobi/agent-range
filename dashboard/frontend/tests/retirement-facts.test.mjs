import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab10Visualization as definition, retirementCases, initialState } from '../src/features/lab-visualization/lab10.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { scenarioTopology, bindObservation, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { getRetirementFacts } from '../src/features/lab-visualization/retirementFactsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity={lab_id:'lab-10',run_id:'a'.repeat(32)},finished='2026-12-20T13:00:00Z';
const report={...identity,schema_version:1,outcome:'pass',exit_code:0,cleanup:'success',reason:'All scoped fixture assertions passed',
  duration_ms:300,finished_at:finished,manifest_matches:true,manifest_sha256:definition.manifestSha256s[0],
  scenarios:retirementCases.map(c=>({scenario:c.scenarioId,controls:[...c.controls],expected:c.expectedHttp,actual:c.expectedHttp,
    outcome:'pass',reason:'Status, decision and effects verified',finished_at:finished})),controls:[],control_effectiveness:'not_assessed'};
const ref=(scenario,view=report)=>bindObservation(definition,scenario,identity,view);


const response=(reference,mode='automated',view=report)=>{
 const index=retirementCases.findIndex(x=>x.scenarioId===reference.assertion.scenario),c=retirementCases[index];
 const before=index?retirementCases[index-1].after:null;
 return {schema_version:1,...identity,manifest_sha256:reference.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
  validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided',assertion:reference.assertion,
  observation:reference.assertion.actual===null?null:{
   expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,response_verified:true,state_verified:true,
   inventory_expected:c.expectedDecision==='inventory',inventory_verified:true,audit_verified:true,audit_order_verified:true,
   expected_before:structuredClone(before??initialState),before:before?structuredClone(before):null,
   expected_after:structuredClone(c.after),after:structuredClone(c.after),
   inventory:c.expectedDecision==='inventory'?structuredClone(c.after):null,
   expected_events:c.expectedEvents.map(e=>({...e})),received_events:c.expectedEvents.map(e=>({...e,correlated:true,within_operation:true}))
 }};
};
const signal=new AbortController().signal;
const respond=v=>new Response(JSON.stringify(v));
test('all 42 pinned retirement paths match execution order and boundary routing',()=>{
 assert.equal(visualizationFor('lab-10'),definition);
 assert.deepEqual(validateVisualization(definition),[]);
 const manifest=readFileSync(new URL('../../../labs/10-retirement/manifest.yaml',import.meta.url)).toString('utf8').replaceAll('\r\n','\n');
 assert.deepEqual(definition.manifestSha256s,[manifest,manifest.replaceAll('\n','\r\n')].map(v=>createHash('sha256').update(v).digest('hex')));
 assert.deepEqual(retirementCases.map(c=>c.scenarioId),[...executionLabs['lab-10'].scenarios]);
 for(const c of retirementCases){
  const flow=scenarioTopology(definition,c.scenarioId).flows[0];
  assert.equal(flow.id,c.scenarioId);
  assert.equal(flow.steps.at(-1).nodeId,'audit');
  if(['orphan-trigger','cancelled-trigger','old-job-after-successor','direct-resource'].includes(c.scenarioId))
   assert.ok(!flow.steps.some(s=>s.nodeId==='gateway'));
  if(c.scenarioId==='active-trigger')assert.ok(flow.steps.some(s=>s.nodeId==='resource'));
  if(c.scenarioId==='successor-read')assert.equal(flow.steps[0].nodeId,'successor');
 }
 assert.equal(ref('retire').kind,'recorded');
 assert.equal(ref('retire',{...report,manifest_sha256:'f'.repeat(64)}).kind,'unavailable');
});
test('all exact automated and guided cumulative states and inventory responses',async t=>{
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(null));
 for(const mode of ['automated','guided'])for(const c of retirementCases){
  const reference=ref(c.scenarioId),body=response(reference,mode);
  fetch.mock.mockImplementation(async()=>respond(body));
  const facts=await getRetirementFacts(reference,finished,mode,signal);
  assert.deepEqual(facts,body.observation);
  const [url,opts]=fetch.mock.calls.at(-1).arguments;
  assert.equal(url,'/api/v1/evidence/multi-lab/lab-10/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
  assert.equal(opts.cache,'no-store');assert.equal(opts.signal,signal);
  if(c.scenarioId==='retired-inventory'){assert.equal(facts.inventory.residual_grants.length,2);assert.equal(facts.after.orphan_record,true);assert.equal(facts.after.orphan_job,true);}
  if(c.scenarioId==='partial-reconciliation')assert.equal(facts.inventory.residual_grants.length,1);
  if(c.scenarioId==='reconciled-inventory')assert.equal(facts.inventory.residual_grants.length,0);
  if(c.scenarioId==='activate-successor'){assert.equal(facts.before.pending_review_revision,4);assert.equal(facts.after.activation_review_revision,4);assert.equal(facts.after.pending_review_revision,null);}
  if(c.scenarioId==='final-inventory'){assert.equal(facts.inventory.original,'retired');assert.equal(facts.inventory.successor,'active');assert.equal(facts.inventory.original_reads,2);assert.equal(facts.inventory.successor_reads,1);}
 }
});
test('same HTTP inventory mismatch, audit loss and interrupted observations stay distinct',async t=>{
 const failure=id=>({...report,outcome:'fail',exit_code:1,scenarios:report.scenarios.map(s=>s.scenario===id?{...s,outcome:'fail'}:s)});
 const view=failure('retired-inventory'),reference=ref('retired-inventory',view),body=response(reference,'automated',view);
 body.observation.inventory.residual_grants=[];body.observation.inventory_verified=false;body.observation.response_verified=false;
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 const facts=await getRetirementFacts(reference,finished,'automated',signal);
 assert.equal(facts.inventory.residual_grants.length,0);assert.equal(facts.after.residual_grants.length,2);assert.equal(facts.state_verified,true);
 const auditView=failure('retired-primary'),auditRef=ref('retired-primary',auditView),audit=response(auditRef,'automated',auditView);
 audit.observation.received_events.pop();audit.observation.audit_verified=false;
 fetch.mock.mockImplementation(async()=>respond(audit));
 assert.equal((await getRetirementFacts(auditRef,finished,'automated',signal)).after.original_reads,2);
 const partial={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
 const stopped=ref('issue-original',partial),absent=response(stopped,'guided',partial);
 fetch.mock.mockImplementation(async()=>respond(absent));
 assert.equal(await getRetirementFacts(stopped,finished,'guided',signal),null);
 fetch.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
 await assert.rejects(getRetirementFacts(stopped,finished,'guided',signal));
});
test('rejects identity, mode, grant state, inventory, review and audit inconsistency',async t=>{
 const reference=ref('retired-inventory'),body=response(reference);
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 for(const change of [
  {run_id:'b'.repeat(32)},{lab_id:'lab-09'},{guided:true},{recorded_mode:'guided'},
  {manifest_sha256:'b'.repeat(64)},{run_finished_at:'2026-12-21T00:00:00Z'},{run_outcome:'fail'},
  {assertion:{...body.assertion,controls:[]}},{observation:null},
  ...[{after:{...body.observation.after,residual_grants:[]}},{before:null},{expected_before:{...body.observation.expected_before,revision:2}},
   {inventory:null},{inventory:{...body.observation.inventory,residual_grants:[]}},{inventory_expected:false},
   {after:{...body.observation.after,primary_grant:'privileged'}},
   {expected_after:{...body.observation.expected_after,pending_review_revision:4}},
   {received_events:[]},{received_events:body.observation.received_events.map(e=>({...e,correlated:false}))},
   {audit_order_verified:false},{response_verified:false},{actual_decision:'invalid'}].map(o=>({observation:{...body.observation,...o}}))
 ]){
  fetch.mock.mockImplementation(async()=>respond({...body,...change}));
  await assert.rejects(getRetirementFacts(reference,finished,'automated',signal));
 }
});
