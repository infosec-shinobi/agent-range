import { test } from 'node:test';
import assert from 'node:assert/strict';
import { getRunEvidence } from '../src/api.ts';
import { historicalLabs, runKey, getMultiLabPage, getHistoricalDetail, getHistoricalExport, historicalTraceId } from '../src/multiLabApi.ts';

const id='a'.repeat(32), signal=new AbortController().signal;
const legacy={lab_id:'lab-01',run_id:id,finished_at:'2026-12-20T13:00:00Z',outcome:'pass',manifest_matches:true,
  passed_assertions:5,total_assertions:5,validation_scope:'legacy_http_report',recorded_mode:'not_recorded',guided:null};
const native={...legacy,lab_id:'lab-08',passed_assertions:7,total_assertions:8,outcome:'fail',
  validation_scope:'native_report_pair',recorded_mode:'native',guided:false};
const counts=historicalLabs.map(lab_id=>({lab_id,valid_reports:['lab-01','lab-08'].includes(lab_id)?1:0,invalid_reports:0,pending_reports:0}));
const page={schema_version:1,lab_ids:historicalLabs,counts,runs:[legacy,native],matching_reports:2,next_cursor:null};
const identity={lab_id:'lab-08',run_id:id};
const detail={schema_version:1,validation_scope:'native_report_pair',recorded_mode:'native',guided:false,
  evidence:{schema_version:1,run_id:id,lab_id:'lab-08',outcome:'fail',exit_code:1,cleanup:'success',reason:'Security assertion mismatch',
    duration_ms:300,finished_at:native.finished_at,manifest_matches:true,manifest_sha256:'c'.repeat(64),
    scenarios:[{scenario:'audit-lost',controls:['OBS-01'],outcome:'fail',expected:403,actual:403,reason:'Security assertion mismatch'}],
    controls:[],control_effectiveness:'not_assessed'}};
const respond=value=>new Response(JSON.stringify(value));
const empty={lab_id:'',outcome:''};

test('same run ID across two labs is distinct; query uses current filters and opaque cursor', async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(page));
  const result=await getMultiLabPage(empty,null,signal);
  assert.equal(result.runs.length,2);
  assert.notEqual(runKey(result.runs[0]),runKey(result.runs[1]));
  const filtered={...page,runs:[native],counts:counts.filter(c=>c.lab_id==='lab-08'),matching_reports:1};
  fetch.mock.mockImplementation(async()=>respond(filtered));
  await getMultiLabPage({lab_id:'lab-08',outcome:'fail'},'opaque|cursor',signal);
  const [path,options]=fetch.mock.calls[1].arguments;
  assert.equal(path,'/api/v1/evidence/multi-lab?limit=20&lab_id=lab-08&outcome=fail&cursor=opaque%7Ccursor');
  assert.equal(options.cache,'no-store');
});

test('rejects duplicate composite identities, invalid scope/mode, inconsistent counts and forged rows', async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(page));
  for(const bad of [
    {...page,runs:[native,native]}, {...page,runs:[{...native,validation_scope:'legacy_http_report'}]},
    {...page,runs:[{...native,guided:null}]}, {...page,runs:[{...native,manifest_matches:false}]},
    {...page,runs:[{...native,run_id:'0'.repeat(32)}]}, {...page,matching_reports:0},
    {...page,counts:counts.slice(1)}, {...page,counts:[...counts.slice(1),counts[1]]},
  ]){
    fetch.mock.mockImplementation(async()=>respond(bad));
    await assert.rejects(getMultiLabPage(empty,null,signal),/could not be verified/);
  }
});

test('exact detail checks both identities and native scope before rendering or trace handoff', async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(detail));
  assert.deepEqual(await getHistoricalDetail(identity,signal),detail);
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/evidence/multi-lab/lab-08/'+id);
  assert.equal(historicalTraceId(identity,detail),id);
  for(const bad of [
    {...detail,evidence:{...detail.evidence,lab_id:'lab-07'}},
    {...detail,evidence:{...detail.evidence,run_id:'b'.repeat(32)}}, {...detail,recorded_mode:'scripted_reviewer'},
    {...detail,evidence:{...detail.evidence,manifest_matches:false}}, {...detail,validation_scope:'legacy_http_report'},
  ]){
    fetch.mock.mockImplementation(async()=>respond(bad));
    await assert.rejects(getHistoricalDetail(identity,signal));
  }
  assert.equal(historicalTraceId({...identity,lab_id:'lab-07'},detail),null);
  assert.equal(historicalTraceId({...identity,run_id:'b'.repeat(32)},detail),null);
  const before=fetch.mock.callCount();
  await assert.rejects(getHistoricalDetail({...identity,lab_id:'../runs'},signal));
  await assert.rejects(getHistoricalExport({...identity,run_id:'../runs'},'json',signal));
  assert.equal(fetch.mock.callCount(),before);
});

test('explicit unavailable, bounded, pending, invalid and not-found states are distinct',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response('{}',{status:503}));
  await assert.rejects(getMultiLabPage(empty,null,signal),/unavailable/);
  fetch.mock.mockImplementation(async()=>new Response(JSON.stringify({detail:'Multi-lab evidence exceeds the scan limits'}),{status:503}));
  await assert.rejects(getMultiLabPage(empty,null,signal),/select one lab or look up an exact run/i);
  for(const [status,pattern] of [[404,/not found/],[409,/not confirmed/],[422,/invalid, incomplete/]]){
    fetch.mock.mockImplementation(async()=>new Response('{}',{status}));
    await assert.rejects(getHistoricalDetail(identity,signal),pattern);
    await assert.rejects(getHistoricalExport(identity,'json',signal),pattern);
  }
});

test('downloads request exact revalidation route and expected format; no fallback',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response('{}',{headers:{'Content-Type':'application/json'}}));
  assert.equal(await (await getHistoricalExport(identity,'json',signal)).text(),'{}');
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/evidence/multi-lab/lab-08/'+id+'/export?format=json');
  await assert.rejects(getHistoricalExport(identity,'markdown',signal),/format/);
  fetch.mock.mockImplementation(async()=>new Response('# Report',{headers:{'Content-Type':'text/markdown; charset=utf-8'}}));
  assert.equal(await (await getHistoricalExport(identity,'markdown',signal)).text(),'# Report');
});

test('legacy detail has a fixed Lab 01 route and both legacy and live evidence reject another lab', async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond({...detail.evidence,lab_id:'lab-01'}));
  assert.equal((await getRunEvidence(id,signal,true)).lab_id,'lab-01');
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/evidence/'+id+'/detail');
  await assert.rejects(getRunEvidence(id,signal,false,'lab-08'),/Invalid run evidence/);
  assert.equal(fetch.mock.calls[1].arguments[0],'/api/v1/runs/'+id+'/evidence');
  fetch.mock.mockImplementation(async()=>respond(detail.evidence));
  await assert.rejects(getRunEvidence(id,signal,true),/Invalid run evidence/);
  assert.equal((await getRunEvidence(id,signal,false,'lab-08')).lab_id,'lab-08');
});
