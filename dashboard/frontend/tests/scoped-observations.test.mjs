import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parseScope,parseScopes,parseInventory,serviceIds,scopeKey,agedInventory,receiveInventory,nodeStatus,scopedTopology} from '../src/features/observations/model.ts';
import {getObservationScopes,getScopedInventory} from '../src/features/observations/api.ts';
import {validate} from '../src/features/topology/model.ts';

const scope={schema_version:1,scope_id:'lab-alpha',generation:'a'.repeat(32),profile:'opa',
  intent_source:'local_operator',enabled:['opa'],disabled:['openbao'],adapters:['opa']};
const captured='2026-12-24T20:00:00Z';
const time=Date.parse(captured);
function inventory(){
  return {schema_version:1,scope:structuredClone(scope),ingestion:'accepted',
    observations:serviceIds.map(service_id=>{
      const intent=service_id==='opa'?'enabled':service_id==='openbao'?'disabled':'unknown';
      const coverage=service_id==='opa'?'implemented':'pending';
      const health=service_id==='opa'?{state:'available',reason:'expected_response',checked_at:captured,
        last_known_state:null,method:'internal_http',duration_ms:12,http_status:200}:
        {state:intent==='disabled'?'disabled':'unknown',reason:intent==='disabled'?'profile_disabled':'adapter_pending',
          checked_at:null,last_known_state:null,method:null,duration_ms:null,http_status:null};
      const deployment={state:service_id==='opa'?'stopped':service_id==='openbao'?'running':'absent',
        freshness:'fresh',observed_at:captured,source:'trusted_docker_inventory',reason:'observed'};
      return {schema_version:1,scope_id:scope.scope_id,generation:scope.generation,service_id,intent,coverage,
        health,deployment,control_effectiveness:'not_assessed'};
    })};
}
const find=(v,id='opa')=>v.observations.find(r=>r.service_id===id);
test('strict registered scope list including empty offline defaults',()=>{
  assert.deepEqual(parseScopes({schema_version:1,scopes:[]}),[]);
  assert.equal(scopeKey(parseScope(scope)),scope.scope_id+'/'+scope.generation);
  for(const bad of [{...scope,scope_id:'../escape'},{...scope,scope_id:'host-loopback'},
    {...scope,generation:'wrong'},{...scope,profile:'opa-spire'},{...scope,disabled:['opa']},
    {...scope,enabled:['opa','opa']},{...scope,intent_source:'collector'},{...scope,path:'/secret'}]){
    assert.throws(()=>parseScope(bad));
  }
  assert.throws(()=>parseScopes({schema_version:1,scopes:[scope,{...scope,generation:'b'.repeat(32)}]}));
});
test('health, deployment and intent remain independently contradictory',()=>{
  const v=parseInventory(inventory(),scope);
  assert.equal(find(v).health.state,'available');
  assert.equal(find(v).deployment.state,'stopped');
  assert.equal(find(v,'openbao').intent,'disabled');
  assert.equal(find(v,'openbao').deployment.state,'running');
  assert.equal(find(v,'openbao').health.state,'disabled');
  assert.equal(find(v).control_effectiveness,'not_assessed');
});
test('scope, generation and intent must match selection exactly',()=>{
  for(const mutate of [v=>v.scope.scope_id='lab-beta',v=>v.scope.generation='b'.repeat(32),
    v=>v.scope.enabled.push('gateway'),v=>find(v).generation='b'.repeat(32),
    v=>find(v).scope_id='lab-beta',v=>find(v).coverage='pending',v=>find(v).intent='unknown']){
    const v=inventory();mutate(v);assert.throws(()=>parseInventory(v,scope));
  }
});
test('duplicate, incomplete, unknown or extra service rows and raw fields rejected',()=>{
  for(const mutate of [v=>v.observations.pop(),v=>v.observations[0]=v.observations[1],
    v=>v.observations[0].service_id='mystery',v=>find(v).container_id='secret',
    v=>find(v).deployment.raw='secret',v=>find(v).control_effectiveness='effective']){
    const v=inventory();mutate(v);assert.throws(()=>parseInventory(v,scope));
  }
});
test('reject inconsistent health samples and deployment states',()=>{
  for(const mutate of [v=>find(v).health.http_status=403,v=>find(v).health.reason='surprise',
    v=>find(v).health.checked_at='now',v=>find(v).health.duration_ms=3001,
    v=>find(v).health.last_known_state='available',v=>find(v,'openbao').health.state='available',
    v=>find(v).deployment.freshness='stale',v=>find(v).deployment.reason='identity_conflict',
    v=>find(v).deployment.source='collector',v=>find(v).deployment.observed_at=null]){
    const v=inventory();mutate(v);assert.throws(()=>parseInventory(v,scope));
  }
});
test('accept API unknown and stale normalized shapes',()=>{
  const v=inventory();
  find(v).health={...find(v).health,state:'stale',last_known_state:'available',reason:'sample_expired'};
  find(v).deployment={state:'unknown',freshness:'stale',observed_at:captured,source:'trusted_docker_inventory',reason:'inventory_expired'};
  find(v,'gateway').deployment={state:'unknown',freshness:'unknown',observed_at:null,source:null,reason:'no_inventory'};
  assert.equal(find(parseInventory(v,scope)).health.state,'stale');
});
test('client expiry independent per dimension and monotonic elapsed time',()=>{
  const v=inventory();find(v).deployment.observed_at='2026-12-24T20:00:20Z';
  const rec={inventory:v,wall:time+20_000,tick:100};
  const aged=agedInventory(rec,time-5000,10100);
  assert.equal(find(aged).health.state,'stale');
  assert.equal(find(aged).health.last_known_state,'available');
  assert.equal(find(aged).deployment.state,'stopped');
  const later=agedInventory(rec,time+50_000,30000);
  assert.equal(find(later).deployment.state,'unknown');
  assert.equal(find(later).deployment.freshness,'stale');
  assert.equal(find(later,'openbao').health.state,'disabled');
});
test('clock jumps and reread cannot renew same expired record',()=>{
  let rec=receiveInventory(null,inventory(),time+1000,0);
  rec={...rec,inventory:agedInventory(rec,time+40_000,1000)};
  const reread=receiveInventory(rec,inventory(),time+2000,2000);
  assert.equal(find(reread.inventory).health.state,'stale');
  assert.equal(find(reread.inventory).deployment.freshness,'stale');
  const newer=inventory();find(newer).health.checked_at='2026-12-24T20:00:02Z';
  assert.equal(find(receiveInventory(reread,newer,time+2000,2200).inventory).health.state,'available');
});
test('clock rollback before expiry plus repeated poll retains original deadline',()=>{
  const first=receiveInventory(null,inventory(),time+20000,100);
  const second=receiveInventory(first,inventory(),time+1000,5100);
  assert.equal(find(second.inventory).health.state,'available');
  const aged=agedInventory(second,time+2000,10100);
  assert.equal(find(aged).health.state,'stale');
  assert.equal(find(aged).deployment.freshness,'stale');
});
test('future capture beyond clock tolerance is conservatively expired',()=>{
  const v=inventory();const rec=receiveInventory(null,v,time-6000,0);
  assert.equal(find(rec.inventory).health.state,'stale');
  assert.equal(find(rec.inventory).deployment.state,'unknown');
});
test('topology exact service nodes and health-only visual annotation',()=>{
  assert.deepEqual(validate(scopedTopology),[]);
  assert.deepEqual(scopedTopology.nodes.map(n=>n.id).sort(),[...serviceIds].sort());
  assert.equal(scopedTopology.flows.length,0);
  const v=inventory();assert.deepEqual(nodeStatus(find(v)),{label:'Health: available',tone:'positive'});
  assert.deepEqual(nodeStatus(find(v,'openbao')),{label:'Health: disabled',tone:'muted'});
  find(v).health.state='stale';assert.equal(nodeStatus(find(v)).tone,'warning');
});
test('GET requests fixed paths no-store, exact selected generation, AbortSignal',async(t)=>{
  const controller=new AbortController();const calls=[];
  t.mock.method(globalThis,'fetch',async(url,params)=>{
    calls.push([url,params]);return {ok:true,status:200,json:async()=>url.endsWith('lab-alpha')?inventory():{schema_version:1,scopes:[scope]}};
  });
  assert.deepEqual(await getObservationScopes(controller.signal),[scope]);
  assert.equal((await getScopedInventory(scope,controller.signal)).scope.generation,scope.generation);
  assert.deepEqual(calls.map(c=>c[0]),['/api/v1/service-observations','/api/v1/service-observations/lab-alpha']);
  for(const [,params] of calls){assert.equal(params.cache,'no-store');assert.equal(params.signal,controller.signal);assert.equal(params.method,undefined)}
  await assert.rejects(getScopedInventory({...scope,scope_id:'../bad'},controller.signal));
  assert.equal(calls.length,2);
});
test('revoked/rotated/API unavailable never returns a fallback host or prior view',async(t)=>{
  const controller=new AbortController();let status=404;
  t.mock.method(globalThis,'fetch',async()=>({ok:status===200,status,json:async()=>({...inventory(),scope:{...scope,generation:'b'.repeat(32)}})}));
  for(status of [404,409,503,200])await assert.rejects(getScopedInventory(scope,controller.signal));
});
