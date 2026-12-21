import {traceInitialScenario} from '../src/traceApi.ts';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab08Visualization as definition, telemetryCases } from '../src/features/lab-visualization/lab08.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { scenarioTopology, bindObservation, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { getTelemetryFacts } from '../src/features/lab-visualization/telemetryFactsApi.ts';
import { executionLabs } from '../src/features/autopilot/labExecution.ts';

const identity={lab_id:'lab-08',run_id:'a'.repeat(32)},finished='2026-12-20T13:00:00Z';
const report={...identity,schema_version:1,outcome:'pass',exit_code:0,cleanup:'success',reason:'All scoped fixture assertions passed',
  duration_ms:300,finished_at:finished,manifest_matches:true,manifest_sha256:definition.manifestSha256s[0],
  scenarios:telemetryCases.map(c=>({scenario:c.scenarioId,controls:[...c.controls],expected:c.expectedHttp,actual:c.expectedHttp,
    outcome:'pass',reason:'Status, decision and effects verified',finished_at:finished})),controls:[],control_effectiveness:'not_assessed'};
const ref=(scenario,view=report)=>bindObservation(definition,scenario,identity,view);

const meta=(mode='native',guided=false)=>({validation_scope:'native_report_pair',recorded_mode:mode,guided});
const response=(reference,mode=meta(),view=report)=>{
 const c=telemetryCases.find(x=>x.scenarioId===reference.assertion.scenario);
 const accepted=c.expectedSpans-c.expectedMissing.length;
 return {schema_version:1,...identity,manifest_sha256:reference.manifestSha256,run_finished_at:view.finished_at,run_outcome:view.outcome,
  ...mode,assertion:reference.assertion,observation:reference.assertion.actual===null?null:{
   expected_decision:c.expectedDecision,actual_decision:c.expectedDecision,observed_effect:c.state.reads?'read':c.state.writes?'write':'none',
   response_verified:true,effects_verified:true,trace_verified:true,mirror_verified:true,expected_state:{...c.state},state:{...c.state},
   expected_trace:c.fault?'incomplete':'complete',expected_missing:[...c.expectedMissing],expected_spans:c.expectedSpans,received_spans:accepted,
   trace_check:{state:c.fault?'incomplete':'complete',missing:[...c.expectedMissing],problems:[]},
   export_stats:{finished:c.expectedSpans,accepted,dropped:Number(c.fault==='dropped'),failed:Number(c.fault==='failed'),
     mirror_accepted:mode.recorded_mode==='native_with_collector_mirror'?accepted:0,mirror_failed:0},receiver_rejections:Number(c.fault==='failed')
 }};
};
const signal=new AbortController().signal;
const respond=v=>new Response(JSON.stringify(v));

test('all eight pinned authored paths match the exact execution contract',()=>{
 assert.equal(visualizationFor('lab-08'),definition);
 assert.deepEqual(validateVisualization(definition),[]);
 const manifest=readFileSync(new URL('../../../labs/08-telemetry/manifest.yaml',import.meta.url)).toString('utf8').replaceAll('\r\n','\n');
 assert.deepEqual(definition.manifestSha256s,[manifest,manifest.replaceAll('\n','\r\n')].map(v=>createHash('sha256').update(v).digest('hex')));
 assert.deepEqual(telemetryCases.map(c=>c.scenarioId),[...executionLabs['lab-08'].scenarios]);
 for(const c of telemetryCases){
  const flow=scenarioTopology(definition,c.scenarioId).flows[0];
  assert.equal(flow.id,c.scenarioId);
  assert.equal(flow.steps.some(s=>s.nodeId==='tool'),c.state.tool_calls===1);
  assert.equal(flow.steps.at(-1).nodeId,'receiver');
 }
 assert.equal(ref('missing-tool-span').kind,'recorded');
 assert.equal(ref('missing-tool-span',{...report,manifest_sha256:'f'.repeat(64)}).kind,'unavailable');
});

test('native, guided and mirror facts distinguish absent dispatch from missing span',async t=>{
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(null));
 for(const mode of [meta(),meta('native',true),meta('native_with_collector_mirror')]){
  let received=0;
  for(const c of telemetryCases){
   const reference=ref(c.scenarioId),body=response(reference,mode);
   fetch.mock.mockImplementation(async()=>respond(body));
   const facts=await getTelemetryFacts(reference,finished,mode,signal);
   assert.deepEqual(facts,body.observation);received+=facts.received_spans;
   const [url,opts]=fetch.mock.calls.at(-1).arguments;
   assert.equal(url,'/api/v1/evidence/multi-lab/lab-08/'+identity.run_id+'/scenario-facts/'+c.scenarioId);
   assert.equal(opts.cache,'no-store');assert.equal(opts.signal,signal);
   if(c.fault){assert.equal(facts.state.reads,1);assert.equal(facts.trace_check.state,'incomplete');assert.equal(facts.trace_verified,true);}
   if(c.scenarioId==='missing-approval'){assert.equal(facts.state.tool_calls,0);assert.equal(facts.trace_check.state,'complete');}
  }
  assert.equal(received,50);
 }
});
test('unexpected gap fails despite HTTP 200 and a successful read; interrupted is null',async t=>{
 const failure={...report,outcome:'fail',exit_code:1,scenarios:report.scenarios.map(s=>s.scenario==='approved-read'?{...s,outcome:'fail'}:s)};
 const reference=ref('approved-read',failure),body=response(reference,meta(),failure);
 Object.assign(body.observation,{trace_verified:false,received_spans:6,trace_check:{state:'incomplete',missing:['tool.execute'],problems:[]}});
 Object.assign(body.observation.export_stats,{accepted:6,dropped:1});
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 const actual=await getTelemetryFacts(reference,finished,meta(),signal);
 assert.equal(actual.state.reads,1);assert.equal(actual.trace_verified,false);assert.equal(actual.effects_verified,true);
 const partial={...report,outcome:'error',exit_code:2,scenarios:report.scenarios.map(s=>({...s,outcome:'not_run',actual:null,finished_at:null}))};
 const stopped=ref('approved-read',partial),absent=response(stopped,meta('native',true),partial);
 fetch.mock.mockImplementation(async()=>respond(absent));
 assert.equal(await getTelemetryFacts(stopped,finished,meta('native',true),signal),null);
 fetch.mock.mockImplementation(async()=>respond({...absent,observation:body.observation}));
 await assert.rejects(getTelemetryFacts(stopped,finished,meta('native',true),signal));
});
test('reject altered identity, mode, trace, counters, assertion and delivery',async t=>{
 const reference=ref('receiver-rejection'),body=response(reference);
 const fetch=t.mock.method(globalThis,'fetch',async()=>respond(body));
 for(const change of [
  {run_id:'b'.repeat(32)},{lab_id:'lab-07'},{guided:true},{recorded_mode:'native_with_collector_mirror'},
  {manifest_sha256:'b'.repeat(64)},{run_finished_at:'2026-12-21T00:00:00Z'},{run_outcome:'fail'},
  {assertion:{...body.assertion,controls:[]}},{observation:null},
  ...[{trace_check:{state:'complete',missing:['tool.execute'],problems:[]}},
   {trace_check:{state:'incomplete',missing:['unknown'],problems:[]}},
   {trace_verified:false},{received_spans:7},{expected_spans:8},{receiver_rejections:0},
   {state:{...body.observation.state,reads:2}},{export_stats:{...body.observation.export_stats,failed:0}},
   {export_stats:{...body.observation.export_stats,mirror_accepted:6}},
   {response_verified:false},{expected_missing:[]}].map(o=>({observation:{...body.observation,...o}}))
 ]){
  fetch.mock.mockImplementation(async()=>respond({...body,...change}));
  await assert.rejects(getTelemetryFacts(reference,finished,meta(),signal));
 }
});
test('scoped trace handoff selects exact scenario and refuses missing or ambiguous scenario',()=>{
 const run={scenarios:telemetryCases.map(c=>({id:c.scenarioId}))};
 assert.equal(traceInitialScenario(run,'receiver-rejection'),'receiver-rejection');
 assert.equal(traceInitialScenario(run), 'approved-read');
 assert.equal(traceInitialScenario(run,'unknown'),null);
 assert.equal(traceInitialScenario({...run,scenarios:[...run.scenarios,{id:'receiver-rejection'}]},'receiver-rejection'),null);
});
