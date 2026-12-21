import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab06Visualization as definition, approvalCases } from '../src/features/lab-visualization/lab06.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { scenarioTopology, bindObservation, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { getApprovalFacts } from '../src/features/lab-visualization/approvalFactsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity={lab_id:'lab-06',run_id:'a'.repeat(32)},finished='2026-12-20T13:00:00Z';
const report={...identity,schema_version:1,outcome:'pass',exit_code:0,cleanup:'success',reason:'All scoped fixture assertions passed',
  duration_ms:300,finished_at:finished,manifest_matches:true,manifest_sha256:definition.manifestSha256s[0],
  scenarios:approvalCases.map(c=>({scenario:c.scenarioId,controls:[...c.controls],expected:c.expectedHttp,actual:c.expectedHttp,
    outcome:'pass',reason:'Status, decision and effects verified',finished_at:finished})),controls:[],control_effectiveness:'not_assessed'};
const ref=(scenario,view=report)=>bindObservation(definition,scenario,identity,view);
const response=(reference,mode='scripted_reviewer',view=report)=>{
  const c=approvalCases.find(x=>x.scenarioId===reference.assertion.scenario);
  return {schema_version:1,...identity,manifest_sha256:reference.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
    validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided_terminal_reviewer',assertion:reference.assertion,
    observation:reference.assertion.actual===null?null:{
      expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,response_verified:true,effects_verified:true,
      reviewer_verified:c.hasPreview,preview_reference_recorded:c.hasPreview,approval_reference_recorded:c.hasApproval,
      reviewer_reference_recorded:c.hasApproval,expected_start:{...c.start},expected_before:{...c.before},expected_after:{...c.after},
      start:{...c.start},before:{...c.before},after:{...c.after}}};
};
const signal=new AbortController().signal;
const respond=v=>new Response(JSON.stringify(v));

test('all sixteen manifest-pinned flows are valid and checkpoint order matches execution',()=>{
  assert.equal(visualizationFor('lab-06'),definition);
  assert.deepEqual(validateVisualization(definition),[]);
  const manifest=readFileSync(new URL('../../../labs/06-human-approval/manifest.yaml',import.meta.url)).toString('utf8').replaceAll('\r\n','\n');
  assert.deepEqual(definition.manifestSha256s,[manifest,manifest.replaceAll('\n','\r\n')].map(v=>createHash('sha256').update(v).digest('hex')));
  assert.deepEqual(approvalCases.map(c=>c.scenarioId),[...executionLabs['lab-06'].scenarios]);
  for(const c of approvalCases){
    const flow=scenarioTopology(definition,c.scenarioId).flows[0];
    assert.equal(flow.id,c.scenarioId);
    assert.ok(flow.steps.length>1);
    assert.equal(flow.steps.some(s=>s.edgeIds.includes('direct-request')),c.scenarioId==='direct-backend');
    if(c.scenarioId==='direct-backend') assert.ok(!flow.steps.some(s=>s.nodeId==='gateway'));
    if(c.scenarioId==='reviewer-execution') assert.equal(flow.steps.at(-1).nodeId,'reviewer');
  }
  assert.equal(ref('stale-preview').kind,'recorded');
  assert.equal(ref('stale-preview',{...report,manifest_sha256:'f'.repeat(64)}).kind,'unavailable');
});

test('read exact approval facts in scripted and guided modes, preserve setup vs selected effects',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(null));
  for(const mode of ['scripted_reviewer','guided_terminal_reviewer']) for(const c of approvalCases){
    const reference=ref(c.scenarioId),body=response(reference,mode);
    fetch.mock.mockImplementation(async()=>respond(body));
    const value=await getApprovalFacts(reference,finished,mode,signal);
    assert.deepEqual(value,body.observation);
    const [url,opts]=fetch.mock.calls.at(-1).arguments;
    assert.equal(url,'/api/v1/evidence/multi-lab/lab-06/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
    assert.equal(opts.cache,'no-store');
    assert.equal(opts.signal,signal);
    if(c.scenarioId==='replayed-approval'||c.scenarioId==='stale-preview'){
      assert.equal(value.before.mutations,1);
      assert.equal(value.after.mutations-value.before.mutations,0);
    }
  }
});

test('equal HTTP failure preserves actual unexpected state and interrupted observation remains null',async t=>{
  const failure={...report,outcome:'fail',exit_code:1,scenarios:report.scenarios.map(s=>s.scenario==='approved-execution'
    ?{...s,outcome:'fail',reason:'Fixture assertion mismatch'}:s)};
  const reference=ref('approved-execution',failure),body=response(reference,'scripted_reviewer',failure);
  body.observation.after={...body.observation.after,attempts:2,mutations:2,version:2};
  body.observation.effects_verified=false;
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
  const value=await getApprovalFacts(reference,finished,'scripted_reviewer',signal);
  assert.equal(value.after.mutations,2);assert.equal(value.effects_verified,false);assert.equal(value.response_verified,true);
  const partial={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
  const stopped=ref('changed-action',partial),absent=response(stopped,'guided_terminal_reviewer',partial);
  fetch.mock.mockImplementation(async()=>respond(absent));
  assert.equal(await getApprovalFacts(stopped,finished,'guided_terminal_reviewer',signal),null);
  fetch.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
  await assert.rejects(getApprovalFacts(stopped,finished,'guided_terminal_reviewer',signal));
});

test('rejects mode, identity, assertion, expected state, inconsistent facts and unsafe counter drift',async t=>{
  const reference=ref('approved-execution'),body=response(reference);
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
  for(const change of [
    {recorded_mode:'guided_terminal_reviewer',guided:true},{guided:true},{lab_id:'lab-05'},{run_id:'b'.repeat(32)},
    {manifest_sha256:'b'.repeat(64)},{run_finished_at:'2026-12-21T00:00:00Z'},{run_outcome:'fail'}, {observation:null},
    {assertion:{...body.assertion,scenario:'replayed-approval'}},{assertion:{...body.assertion,actual:403}},
    {assertion:{...body.assertion,controls:[]}},{assertion:{...body.assertion,reason:'Different'}},
    ...[
      {expected_decision:'approval_consumed'},{actual_decision:'unknown'},{response_verified:false},
      {effects_verified:false},{reviewer_verified:false},{approval_reference_recorded:false},
      {reviewer_reference_recorded:false},{preview_reference_recorded:false},
      {expected_before:{...body.observation.expected_before,version:1}},
      {after:{...body.observation.after,version:2}},
      {after:{...body.observation.after,attempts:2**53}},
      {after:{...body.observation.after,mutations:-1}},
      {after:{...body.observation.after,status:'unknown'}},
    ].map(change=>({observation:{...body.observation,...change}})),
  ]){
    fetch.mock.mockImplementation(async()=>respond({...body,...change}));
    await assert.rejects(getApprovalFacts(reference,finished,'scripted_reviewer',signal));
  }
  fetch.mock.mockImplementation(async()=>new Response('unavailable',{status:409}));
  await assert.rejects(getApprovalFacts(reference,finished,'scripted_reviewer',signal));
  const count=fetch.mock.callCount();
  await assert.rejects(getApprovalFacts(reference,finished,'not_recorded',signal));
  assert.equal(fetch.mock.callCount(),count);
});
