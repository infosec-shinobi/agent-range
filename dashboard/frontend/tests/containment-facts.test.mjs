import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab09Visualization as definition, containmentCases, initialState } from '../src/features/lab-visualization/lab09.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { scenarioTopology, bindObservation, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { getContainmentFacts } from '../src/features/lab-visualization/containmentFactsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity={lab_id:'lab-09',run_id:'a'.repeat(32)},finished='2026-12-20T13:00:00Z';
const report={...identity,schema_version:1,outcome:'pass',exit_code:0,cleanup:'success',reason:'All scoped fixture assertions passed',
  duration_ms:300,finished_at:finished,manifest_matches:true,manifest_sha256:definition.manifestSha256s[0],
  scenarios:containmentCases.map(c=>({scenario:c.scenarioId,controls:[...c.controls],expected:c.expectedHttp,actual:c.expectedHttp,
    outcome:'pass',reason:'Status, decision and effects verified',finished_at:finished})),controls:[],control_effectiveness:'not_assessed'};
const ref=(scenario,view=report)=>bindObservation(definition,scenario,identity,view);

const sampleBound=(transition,gateway)=>({transition,gateway,commit_to_denial_ns:3000000,ack_to_probe_start_ns:1000000,ack_to_denial_ns:2000000});
const response=(reference,mode='automated',view=report)=>{
 const index=containmentCases.findIndex(x=>x.scenarioId===reference.assertion.scenario),c=containmentCases[index];
 const before=index?containmentCases[index-1].after:null;
 const transition=['suspend','revoke'].includes(c.scenarioId);
 const denial=/^(suspended|revoked)-[ab]$/.test(c.scenarioId);
 const propagation=transition?['gateway-a','gateway-b'].map(g=>sampleBound(c.scenarioId,g)):
  denial?[sampleBound(c.scenarioId.startsWith('suspended')?'suspend':'revoke','gateway-'+c.scenarioId.slice(-1))]:[];
 return {schema_version:1,...identity,manifest_sha256:reference.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
  validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided',assertion:reference.assertion,
  observation:reference.assertion.actual===null?null:{
   expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,response_verified:true,state_verified:true,
   audit_verified:true,audit_order_verified:true,transition_recorded:transition,transition_verified:true,
   expected_before:{...(before??initialState)},before:before?{...before}:null,expected_after:{...c.after},after:{...c.after},
   expected_events:c.expectedEvents.map(e=>({...e})),received_events:c.expectedEvents.map(e=>({...e,revision:c.after.revision,correlated:true,within_operation:true})),
   propagation}};
};
const signal=new AbortController().signal;
const respond=v=>new Response(JSON.stringify(v));

test('all 23 pinned containment flows follow manifest and distinct gateways',()=>{
 assert.equal(visualizationFor('lab-09'),definition);
 assert.deepEqual(validateVisualization(definition),[]);
 const manifest=readFileSync(new URL('../../../labs/09-emergency-containment/manifest.yaml',import.meta.url)).toString('utf8').replaceAll('\r\n','\n');
 assert.deepEqual(definition.manifestSha256s,[manifest,manifest.replaceAll('\n','\r\n')].map(v=>createHash('sha256').update(v).digest('hex')));
 assert.deepEqual(containmentCases.map(c=>c.scenarioId),[...executionLabs['lab-09'].scenarios]);
 for(const c of containmentCases){
  const flow=scenarioTopology(definition,c.scenarioId).flows[0];
  assert.equal(flow.id,c.scenarioId);
  const g=c.expectedEvents.find(e=>e.source.startsWith('gateway-'))?.source;
  assert.equal(flow.steps.some(s=>s.nodeId==='gateway-a'),g==='gateway-a');
  assert.equal(flow.steps.some(s=>s.nodeId==='gateway-b'),g==='gateway-b');
  if(c.scenarioId==='suspended-a'||c.scenarioId==='revoked-b')assert.ok(!flow.steps.some(s=>s.nodeId==='resource'));
  if(c.scenarioId==='direct-resource')assert.ok(!flow.steps.some(s=>s.nodeId==='authority'));
 }
 assert.equal(ref('suspend').kind,'recorded');
 assert.equal(ref('suspend',{...report,manifest_sha256:'f'.repeat(64)}).kind,'unavailable');
});
test('exact automated and guided cumulative state, audit and local bounds',async t=>{
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(null));
 for(const mode of ['automated','guided'])for(const c of containmentCases){
  const reference=ref(c.scenarioId),body=response(reference,mode);
  fetch.mock.mockImplementation(async()=>respond(body));
  const facts=await getContainmentFacts(reference,finished,mode,signal);
  assert.deepEqual(facts,body.observation);
  const [url,opts]=fetch.mock.calls.at(-1).arguments;
  assert.equal(url,'/api/v1/evidence/multi-lab/lab-09/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
  assert.equal(opts.cache,'no-store');assert.equal(opts.signal,signal);
  if(c.scenarioId==='still-valid'){assert.equal(facts.after.active,false);assert.equal(facts.after.revoked,0);}
  if(c.scenarioId==='suspend'||c.scenarioId==='revoke')assert.equal(facts.propagation.length,2);
  if(c.scenarioId==='recover'){assert.equal(facts.before.approved,true);assert.equal(facts.after.approved,false);}
 }
});
test('same HTTP denial with missing audit is fail; unrecorded observations null',async t=>{
 const failure={...report,outcome:'fail',exit_code:1,scenarios:report.scenarios.map(s=>s.scenario==='suspended-a'?{...s,outcome:'fail'}:s)};
 const reference=ref('suspended-a',failure),body=response(reference,'automated',failure);
 body.observation.received_events.pop();body.observation.audit_verified=false;body.observation.propagation=[];
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 const facts=await getContainmentFacts(reference,finished,'automated',signal);
 assert.equal(facts.after.reads,2);assert.equal(facts.response_verified,true);assert.equal(facts.audit_verified,false);
 const partial={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
 const stopped=ref('issue-original',partial),absent=response(stopped,'guided',partial);
 fetch.mock.mockImplementation(async()=>respond(absent));
 assert.equal(await getContainmentFacts(stopped,finished,'guided',signal),null);
 fetch.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
 await assert.rejects(getContainmentFacts(stopped,finished,'guided',signal));
});
test('rejects identity, mode, snapshots, audit correlation and timing drift',async t=>{
 const reference=ref('suspended-a'),body=response(reference);
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 for(const change of [
  {run_id:'b'.repeat(32)},{lab_id:'lab-08'},{guided:true},{recorded_mode:'guided'},
  {manifest_sha256:'b'.repeat(64)},{run_finished_at:'2026-12-21T00:00:00Z'},{run_outcome:'fail'},
  {assertion:{...body.assertion,controls:[]}},{observation:null},
  ...[{after:{...body.observation.after,reads:3}},{before:null},{expected_before:{...body.observation.expected_before,revision:2}},
    {received_events:[]},{received_events:body.observation.received_events.map(e=>({...e,correlated:false}))},
    {audit_order_verified:false},{transition_recorded:true},{propagation:[]},
    {propagation:[sampleBound('revoke','gateway-a')]},{propagation:[{...sampleBound('suspend','gateway-a'),ack_to_denial_ns:0}]},
    {propagation:[{...sampleBound('suspend','gateway-a'),commit_to_denial_ns:Number.MAX_SAFE_INTEGER+1}]},
    {response_verified:false},{actual_decision:'invalid'}].map(o=>({observation:{...body.observation,...o}}))
 ]){
  fetch.mock.mockImplementation(async()=>respond({...body,...change}));
  await assert.rejects(getContainmentFacts(reference,finished,'automated',signal));
 }
});
