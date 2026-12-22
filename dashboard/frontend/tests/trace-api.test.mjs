import { test } from 'node:test';
import assert from 'node:assert/strict';
import { getTraceList, getTraceRun, exportTraceRun, validRunId, traceHandoffId } from '../src/traceApi.ts';

const id='a'.repeat(32);
const signal=new AbortController().signal;
const summary={run_id:id,finished_at:'2026-12-18T13:00:00Z',outcome:'error',observed_scenarios:0,mode:'native'};
const scenario={id:'approved-read',title:'Read',controls:['OBS-01'],outcome:'not_run',expected_http:200,expected_decision:'read_completed',
  expected_state:{reads:1},expected_trace:'complete',expected_missing:[],expected_spans:[],observed:null};
const run={...summary,schema_version:1,lab_id:'lab-08',manifest_sha256:'b'.repeat(64),manifest_matches:true,scope:'local_http_otlp_trace_fixture',policy_revision:'lab08-policy-v1',
  transport:'otlp_http_json_w3c_sampled_v00',guided:false,started_at:'2026-12-18T12:59:00Z',cleanup:'success',control_effectiveness:'not_assessed',collector_debug_verified:false,
  integrity:'structural_consistency_only',scenarios:Array.from({length:8},(_,i)=>({...scenario,id:'test-'+i}))};

test('only fixed Lab 08 run IDs and routes accepted',async t=>{
  assert.equal(validRunId(id),true);
  for(const invalid of ['../history','0'.repeat(32),'A'.repeat(32),'a'.repeat(31),'/api/v1/runs']) assert.equal(validRunId(invalid),false);
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response(JSON.stringify(run)));
  await assert.rejects(getTraceRun('../history',signal));
  await assert.rejects(exportTraceRun('../history',signal));
  assert.equal(fetch.mock.callCount(),0);
  assert.deepEqual(await getTraceRun(id,signal),run);
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/telemetry/lab-08/runs/'+id);
  assert.equal(fetch.mock.calls[0].arguments[1].cache,'no-store');
});

test('list handles an empty or bounded archive and rejects malformed rows',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response(JSON.stringify({runs:[],invalid_pairs:0,pending_pairs:0,scan_limit_reached:true})));
  assert.equal((await getTraceList(signal)).scan_limit_reached,true);
  fetch.mock.mockImplementation(async()=>new Response(JSON.stringify({runs:[{...summary,run_id:'invalid'}],invalid_pairs:0,pending_pairs:0,scan_limit_reached:false})));
  await assert.rejects(getTraceList(signal));
  fetch.mock.mockImplementation(async()=>new Response(JSON.stringify({runs:[],invalid_pairs:0,pending_pairs:1,scan_limit_reached:false})));
  assert.equal((await getTraceList(signal)).pending_pairs,1);
  fetch.mock.mockImplementation(async()=>new Response(JSON.stringify({runs:[],invalid_pairs:0,scan_limit_reached:false})));
  await assert.rejects(getTraceList(signal));
});

test('rejects mismatched identities, missing values and forged collector verification',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response(JSON.stringify(run)));
  for(const bad of [{...run,run_id:'b'.repeat(32)},{...run,collector_debug_verified:true},{...run,manifest_matches:false},{...run,scenarios:[scenario]}, {...run,scenarios:run.scenarios.map(s=>({...s,observed:{spans:[]}}))}]){
    fetch.mock.mockImplementation(async()=>new Response(JSON.stringify(bad)));
    await assert.rejects(getTraceRun(id,signal));
  }
});

test('export goes through the revalidation endpoint and fails on stale evidence',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response(JSON.stringify(run)));
  assert.equal(JSON.parse(await (await exportTraceRun(id,signal)).text()).run_id,id);
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/telemetry/lab-08/runs/'+id+'/export');
  fetch.mock.mockImplementation(async()=>new Response('{}',{status:404}));
  await assert.rejects(exportTraceRun(id,signal),/invalid or stale/);
  for(const [status,reason] of [[409,/completion unconfirmed/],[422,/invalid or inconsistent/],[503,/unavailable/]]){
    fetch.mock.mockImplementation(async()=>new Response('{}',{status}));
    await assert.rejects(getTraceRun(id,signal),reason);
    await assert.rejects(exportTraceRun(id,signal),reason);
  }
});


test('Autopilot trace navigation targets only the exact validated terminal Lab 08 run', () => {
  const latest={lab_id:'lab-08',run_id:id,project:'ar-telemetry-local-'+id,status:'pass',evidence_path:'data/lab-08/evidence/'+id+'.json'};
  assert.equal(traceHandoffId(latest),id);
  assert.equal(traceHandoffId({...latest,status:'fail'}),id); // failed assertions may still have audit evidence
  for(const change of [{status:'running'},{lab_id:'lab-07'},{evidence_path:null},
    {evidence_path:'data/lab-08/evidence/'+'b'.repeat(32)+'.json'},
    {project:'ar-context-local-'+id},{run_id:'../history'},{run_id:'0'.repeat(32)}]){
    assert.equal(traceHandoffId({...latest,...change}),null);
  }
});
