import { test } from 'node:test';
import assert from 'node:assert/strict';
import { lab05Visualization as definition, mcpCases, mcpCounterKeys } from '../src/features/lab-visualization/lab05.ts';
import { scenarioTopology, bindObservation } from '../src/features/lab-visualization/model.ts';
import { getMcpFacts } from '../src/features/lab-visualization/factsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity = { lab_id: 'lab-05', run_id: 'a'.repeat(32) }, finished = '2026-12-20T13:00:00Z';
const report = { ...identity, schema_version: 1, outcome: 'pass', exit_code: 0, cleanup: 'success',
  reason: 'All scoped fixture assertions passed', duration_ms: 99, finished_at: finished,
  manifest_matches: true, manifest_sha256: definition.manifestSha256s[0],
  scenarios: mcpCases.map(c=>({scenario:c.scenarioId, controls:[...c.controls], expected:c.expectedHttp, actual:c.expectedHttp,
    outcome:'pass', reason:'Expected status, decision and fixture counters verified', finished_at:finished})),
  controls:[], control_effectiveness:'not_assessed' };
const reference = (scenario, view=report) => bindObservation(definition, scenario, identity, view);
const empty = Object.fromEntries(mcpCounterKeys.map(key=>[key,0]));
const response = (ref, view=report) => {
  const c=mcpCases.find(c=>c.scenarioId===ref.assertion.scenario);
  return {schema_version:1,...identity,manifest_sha256:ref.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
    validation_scope:'native_report_pair',recorded_mode:'not_recorded',guided:null,assertion:ref.assertion,
    observation:ref.assertion.actual===null?null:{expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,
      response_verified:true,effects_verified:true,expected_counters:{...c.counters},actual_counters:{...c.counters},
      unregistered_endpoint_counters:{...empty}}};
};
const signal = new AbortController().signal;
const respond = value=>new Response(JSON.stringify(value));

test('all eleven checkpoint paths are in runner order with distinct enforcing boundaries', () => {
  assert.deepEqual(mcpCases.map(c=>c.scenarioId), [...executionLabs['lab-05'].scenarios]);
  for(const c of mcpCases) {
    const flow=scenarioTopology(definition,c.scenarioId).flows[0];
    assert.equal(flow.steps.some(s=>s.nodeId==='record'),c.counters.reads===1);
    assert.equal(flow.steps.some(s=>s.nodeId==='mcp'),c.counters.requests>0||c.counters.rejected_auth>0);
    assert.equal(flow.steps.some(s=>s.nodeId==='alternate'),false);
    if(c.scenarioId==='direct-endpoint-denied') {
      assert.ok(flow.steps.some(s=>s.edgeIds.includes('direct-probe')));
      assert.ok(!flow.steps.some(s=>s.nodeId==='gateway'));
    }
    assert.equal(flow.steps.at(-1).nodeId,'agent');
  }
});

test('fact client reads exact no-store composite route for every scenario', async t => {
  const mock=t.mock.method(globalThis,'fetch',async()=>respond(null));
  for(const c of mcpCases) {
    const ref=reference(c.scenarioId), body=response(ref);
    mock.mock.mockImplementation(async()=>respond(body));
    assert.deepEqual(await getMcpFacts(ref,finished,signal),body.observation);
    const [url,options]=mock.mock.calls.at(-1).arguments;
    assert.equal(url,'/api/v1/evidence/multi-lab/lab-05/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
    assert.equal(options.cache,'no-store');
    assert.equal(options.signal,signal);
  }
});

test('equal HTTP error preserves extra effects and no observation is not zero', async t => {
  const error={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>s.scenario==='approved-read'
    ? {...s,outcome:'error',reason:'Response or effect verification failed'} : s)};
  const ref=reference('approved-read',error), body=response(ref,error);
  body.observation.actual_counters.calls=2; body.observation.actual_counters.reads=2; body.observation.effects_verified=false;
  const mock=t.mock.method(globalThis,'fetch',async()=>respond(body));
  assert.equal((await getMcpFacts(ref,finished,signal)).actual_counters.reads,2);
  const partial={...error,scenarios:error.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
  const skip=reference('approved-read',partial);
  const absent=response(skip,partial);
  mock.mock.mockImplementation(async()=>respond(absent));
  assert.equal(await getMcpFacts(skip,finished,signal),null);
  mock.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
  await assert.rejects(getMcpFacts(skip,finished,signal));
});

test('rejects identity/manifest/outcome drift, fabricated facts, inconsistent counters, non-JSON or failed requests', async t => {
  const ref=reference('approved-read'), body=response(ref);
  const mock=t.mock.method(globalThis,'fetch',async()=>respond(body));
  for(const change of [
    {lab_id:'lab-06'}, {run_id:'b'.repeat(32)}, {manifest_sha256:'f'.repeat(64)},
    {run_finished_at:'2026-12-21T00:00:00Z'}, {run_outcome:'error'}, {guided:false}, {observation:null},
    {assertion:{...body.assertion,scenario:'recovery-read'}}, {assertion:{...body.assertion,actual:403}},
    {assertion:{...body.assertion,reason:'Different reason'}},
    {observation:{...body.observation,actual_decision:'not-a-decision'}},
    {observation:{...body.observation,expected_decision:'discovery_allowed'}},
    {observation:{...body.observation,expected_counters:{...empty}}},
    {observation:{...body.observation,actual_counters:{...body.observation.actual_counters,reads:2}}},
    {observation:{...body.observation,actual_counters:{...body.observation.actual_counters,reads:-1}}},
    {observation:{...body.observation,actual_counters:{...body.observation.actual_counters,reads:2**53}}},
    {observation:{...body.observation,unregistered_endpoint_counters:{...empty,requests:1}}},
    {observation:{...body.observation,effects_verified:false}},
    {observation:{...body.observation,response_verified:false}},
  ]) {
    mock.mock.mockImplementation(async()=>respond({...body,...change}));
    await assert.rejects(getMcpFacts(ref,finished,signal));
  }
  mock.mock.mockImplementation(async()=>new Response('unavailable',{status:409}));
  await assert.rejects(getMcpFacts(ref,finished,signal),/unavailable/);
  mock.mock.mockImplementation(async()=>new Response('invalid json'));
  await assert.rejects(getMcpFacts(ref,finished,signal));
  const before=mock.mock.callCount();
  await assert.rejects(getMcpFacts({...ref,identity:{...identity,lab_id:'lab-06'}},finished,signal));
  assert.equal(mock.mock.callCount(),before);
});
