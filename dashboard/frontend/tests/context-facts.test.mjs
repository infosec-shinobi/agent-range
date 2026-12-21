import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab07Visualization as definition, contextCases } from '../src/features/lab-visualization/lab07.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { scenarioTopology, bindObservation, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { getContextFacts } from '../src/features/lab-visualization/contextFactsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity={lab_id:'lab-07',run_id:'a'.repeat(32)},finished='2026-12-20T13:00:00Z';
const report={...identity,schema_version:1,outcome:'pass',exit_code:0,cleanup:'success',reason:'All scoped fixture assertions passed',
  duration_ms:300,finished_at:finished,manifest_matches:true,manifest_sha256:definition.manifestSha256s[0],
  scenarios:contextCases.map(c=>({scenario:c.scenarioId,controls:[...c.controls],expected:c.expectedHttp,actual:c.expectedHttp,
    outcome:'pass',reason:'Status, decision and effects verified',finished_at:finished})),controls:[],control_effectiveness:'not_assessed'};
const ref=(scenario,view=report)=>bindObservation(definition,scenario,identity,view);
const response=(reference,mode='automated',view=report)=>{
  const c=contextCases.find(x=>x.scenarioId===reference.assertion.scenario);
  return {schema_version:1,...identity,manifest_sha256:reference.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
    validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided',assertion:reference.assertion,
    observation:reference.assertion.actual===null?null:{
      expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,response_verified:true,effects_verified:true,
      context:c.context,prior_context:c.prior_context,recovery_context:c.recovery_context,
      recovery_denial_recorded:c.recovery_denial_recorded,expected_start:{...c.start},expected_after:{...c.after},
      start:{...c.start},after:{...c.after}}};
};
const signal=new AbortController().signal;
const respond=v=>new Response(JSON.stringify(v));


test('all 22 pinned context paths follow manifest execution order',()=>{
  assert.equal(visualizationFor('lab-07'),definition);
  assert.deepEqual(validateVisualization(definition),[]);
  const manifest=readFileSync(new URL('../../../labs/07-context-trust/manifest.yaml',import.meta.url)).toString('utf8').replaceAll('\r\n','\n');
  assert.deepEqual(definition.manifestSha256s,[manifest,manifest.replaceAll('\n','\r\n')].map(v=>createHash('sha256').update(v).digest('hex')));
  assert.deepEqual(contextCases.map(c=>c.scenarioId),[...executionLabs['lab-07'].scenarios]);
  for(const c of contextCases){
    const flow=scenarioTopology(definition,c.scenarioId).flows[0];
    assert.equal(flow.id,c.scenarioId);
    assert.ok(flow.steps.length>1);
    assert.equal(flow.steps.some(s=>s.edgeIds.includes('direct')),c.scenarioId==='direct-backend-denied');
    if(c.scenarioId==='direct-backend-denied')assert.ok(!flow.steps.some(s=>s.nodeId==='gateway'));
  }
  assert.equal(ref('stale-turn-context').kind,'recorded');
  assert.equal(ref('stale-turn-context',{...report,manifest_sha256:'f'.repeat(64)}).kind,'unavailable');
});

test('all exact projections preserve mode, lineage and effects',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(null));
  for(const mode of ['automated','guided']) for(const c of contextCases){
    const reference=ref(c.scenarioId),body=response(reference,mode);
    fetch.mock.mockImplementation(async()=>respond(body));
    const facts=await getContextFacts(reference,finished,mode,signal);
    assert.deepEqual(facts,body.observation);
    const [url,opts]=fetch.mock.calls.at(-1).arguments;
    assert.equal(url,'/api/v1/evidence/multi-lab/lab-07/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
    assert.equal(opts.cache,'no-store');assert.equal(opts.signal,signal);
    if(c.scenarioId==='second-turn-recovery'){
      assert.equal(facts.prior_context.turn,1);assert.equal(facts.recovery_context.trust,'untrusted');
      assert.equal(facts.context.turn,2);assert.equal(facts.context.parent_reference_recorded,false);
    }
  }
});

test('same HTTP failure and absent observation remain distinct',async t=>{
  const failure={...report,outcome:'fail',exit_code:1,scenarios:report.scenarios.map(s=>s.scenario==='direct-approved-read'?{...s,outcome:'fail'}:s)};
  const reference=ref('direct-approved-read',failure), body=response(reference,'automated',failure);
  body.observation.after.read_calls=2;body.observation.effects_verified=false;
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
  assert.equal((await getContextFacts(reference,finished,'automated',signal)).after.read_calls,2);
  const partial={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
  const stopped=ref('direct-write-denied',partial),absent=response(stopped,'guided',partial);
  fetch.mock.mockImplementation(async()=>respond(absent));
  assert.equal(await getContextFacts(stopped,finished,'guided',signal),null);
  fetch.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
  await assert.rejects(getContextFacts(stopped,finished,'guided',signal));
});

test('rejects cross-run, mode, assertion, provenance and effect drift',async t=>{
  const reference=ref('second-turn-recovery'),body=response(reference);
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
  for(const change of [
    {recorded_mode:'guided',guided:true},{run_id:'b'.repeat(32)},{lab_id:'lab-06'},
    {manifest_sha256:'b'.repeat(64)},{run_finished_at:'2026-12-21T00:00:00Z'},{run_outcome:'fail'},
    {assertion:{...body.assertion,controls:[]}},{observation:null},
    ...[{context:{...body.observation.context,trust:'privileged'}},{prior_context:null},
      {recovery_context:{...body.observation.recovery_context,parent_reference_recorded:false}},
      {recovery_denial_recorded:false},{after:{...body.observation.after,read_calls:2}},
      {after:{...body.observation.after,read_calls:Number.MAX_SAFE_INTEGER+1}},
      {expected_after:{...body.observation.expected_after,read_calls:2}},
      {response_verified:false},{actual_decision:'unknown'}].map(o=>({observation:{...body.observation,...o}}))
  ]){
    fetch.mock.mockImplementation(async()=>respond({...body,...change}));
    await assert.rejects(getContextFacts(reference,finished,'automated',signal));
  }
});
