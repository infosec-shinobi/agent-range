import { test } from 'node:test';
import assert from 'node:assert/strict';
import { getScopedCoverage, getScopedAssertionEvidence } from '../src/multiLabCoverageApi.ts';

const id='a'.repeat(32), at='2026-12-20T13:00:00Z', hash='b'.repeat(64);
const signal=new AbortController().signal;
const ref={lab_id:'lab-08',run_id:id,manifest_sha256:hash,run_outcome:'fail',validation_scope:'native_report_pair',
  recorded_mode:'native',guided:false,outcome:'fail',expected:403,actual:403,finished_at:at,recorded_at:at};
const scenario={lab_id:'lab-08',scenario_id:'audit-loss',title:'Audit loss',expected_http_status:403,source_unresolved:false,
  latest_attempt:ref,latest_result:ref};
const control={id:'OBS-01',name:'Audit',objective:'Audit record',enforcement_point:'Gateway',coverage:'assertion_failed',scenarios:[scenario]};
const source={lab_id:'lab-08',manifest_sha256:hash,scenario_count:1,matching_reports:1,manifest_mismatch_reports:0,invalid_reports:0,pending_reports:0};
const view={schema_version:1,catalog_schema_version:'0.2',catalog_sha256:'c'.repeat(64),
  control_effectiveness:'not_assessed',sources:[source],controls:[control,{...control,id:'OBS-02'}]};
const detail={schema_version:1,validation_scope:'native_report_pair',recorded_mode:'native',guided:false,evidence:{
  schema_version:1,run_id:id,lab_id:'lab-08',outcome:'fail',exit_code:1,cleanup:'success',reason:'Security assertion mismatch',
  duration_ms:100,finished_at:at,manifest_matches:true,manifest_sha256:hash,
  scenarios:[{scenario:'audit-loss',controls:['OBS-01','OBS-02'],outcome:'fail',expected:403,actual:403,reason:'Audit loss',finished_at:at}],
  controls:[],control_effectiveness:'not_assessed'}};
const respond=v=>new Response(JSON.stringify(v));
test('scoped coverage accepts equal HTTP failure and one scenario mapped to multiple controls',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(view));
  const data=await getScopedCoverage('lab-08',signal);
  assert.equal(data.controls[0].scenarios[0].latest_result.outcome,'fail');
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/controls/multi-lab?lab_id=lab-08');
  assert.equal(fetch.mock.calls[0].arguments[1].cache,'no-store');
  await assert.rejects(getScopedCoverage('',signal));
  const before=fetch.mock.callCount();
  await assert.rejects(getScopedCoverage('../lab-08',signal));
  assert.equal(fetch.mock.callCount(),before);
});
test('rejects mis-scoped/duplicate references, forged complete pass, bad counts and inconsistent mappings',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(view));
  function altered(s){return {...view,controls:view.controls.map(c=>({...c,scenarios:[s]}))}}
  for(const bad of [
    altered({...scenario,latest_attempt:{...ref,lab_id:'lab-07'}}),
    altered({...scenario,latest_result:null}),
    altered({...scenario,latest_attempt:{...ref,manifest_sha256:'d'.repeat(64)}}),
    {...view,controls:[{...control,coverage:'assertions_passed'}]},
    {...view,controls:[{...control,scenarios:[scenario,scenario]}]},
    {...view,sources:[{...source,scenario_count:2}]},
    {...view,sources:[{...source,invalid_reports:1}]},
    {...view,controls:[control,{...control,id:'OBS-02',scenarios:[{...scenario,title:'Other title'}]}]},
  ]){
    fetch.mock.mockImplementation(async()=>respond(bad));
    await assert.rejects(getScopedCoverage('lab-08',signal),/verified/);
  }
});
test('bounds and unavailable are not rendered as zero coverage',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>new Response(JSON.stringify({detail:'Multi-lab evidence exceeds the coverage scan limits'}),{status:503}));
  await assert.rejects(getScopedCoverage('',signal),/Select one lab/);
  fetch.mock.mockImplementation(async()=>new Response('{}',{status:503}));
  await assert.rejects(getScopedCoverage('',signal),/unavailable/);
});
test('drilldown revalidates exact composite run and assertion rather than latest or substituted evidence',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>respond(detail));
  assert.deepEqual(await getScopedAssertionEvidence(ref,'audit-loss',signal),detail);
  assert.equal(fetch.mock.calls[0].arguments[0],'/api/v1/evidence/multi-lab/lab-08/'+id);
  for(const bad of [
    {...detail,evidence:{...detail.evidence,lab_id:'lab-07'}},
    {...detail,evidence:{...detail.evidence,manifest_sha256:'d'.repeat(64)}},
    {...detail,guided:true},
    {...detail,evidence:{...detail.evidence,scenarios:[{...detail.evidence.scenarios[0],outcome:'pass'}]}},
    {...detail,evidence:{...detail.evidence,finished_at:'2026-12-21T00:00:00Z'}},
  ]){
    fetch.mock.mockImplementation(async()=>respond(bad));
    await assert.rejects(getScopedAssertionEvidence(ref,'audit-loss',signal));
  }
});
