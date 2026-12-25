import type {TopologyDefinition, Node} from '../topology/model';

export const serviceIds = ['gateway','keycloak','opa','openbao','registry','spire-agent','spire-server'] as const;
export type ServiceId = typeof serviceIds[number];
export const serviceNames: Record<ServiceId,string> = {
  gateway:'Tool gateway', keycloak:'Keycloak', opa:'OPA', openbao:'OpenBao',
  registry:'Agent registry', 'spire-agent':'SPIRE agent', 'spire-server':'SPIRE server',
};
export type Scope = {
  schema_version:1; scope_id:string; generation:string; profile:'opa'|'opa-spire';
  intent_source:'local_operator'; enabled:ServiceId[]; disabled:ServiceId[]; adapters:ServiceId[];
};
type State = 'available'|'unavailable'|'unknown';
type Health = {
  state:State|'stale'|'disabled'; reason:string; checked_at:string|null;
  last_known_state:State|null; method:'internal_http'|null; duration_ms:number|null; http_status:number|null;
};
type Deployment = {
  state:'running'|'stopped'|'absent'|'unknown'; observed_at:string|null;
  source:'trusted_docker_inventory'|null; freshness:'fresh'|'stale'|'unknown'; reason:string;
};
export type Observation = {
  schema_version:1; scope_id:string; generation:string; service_id:ServiceId;
  intent:'enabled'|'disabled'|'unknown'; coverage:'implemented'|'pending';
  deployment:Deployment; health:Health; control_effectiveness:'not_assessed';
};
export type Inventory = {
  schema_version:1; scope:Scope; ingestion:'accepted'|'duplicate'|'missing'|'rejected';
  observations:Observation[];
};
const obj=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const keys=(v:Record<string,unknown>, fields:string[])=>Object.keys(v).length===fields.length&&fields.every(k=>Object.hasOwn(v,k));
const oneOf=<T extends string>(v:unknown, values:readonly T[]):v is T=>typeof v==='string'&&values.includes(v as T);
const ids=(v:unknown):v is ServiceId[]=>Array.isArray(v)&&v.every(x=>oneOf(x,serviceIds))&&new Set(v).size===v.length;
const utc=(v:unknown):v is string=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$/.test(v)&&Number.isFinite(Date.parse(v));
const nullableInt=(v:unknown,min:number,max:number)=>v===null||(typeof v==='number'&&Number.isInteger(v)&&v>=min&&v<=max);
const equalIds=(a:ServiceId[],b:ServiceId[])=>a.length===b.length&&a.every(x=>b.includes(x));
const invalid=():never=>{throw new Error('Invalid scoped observation response')};
export const scopeKey=(s:Scope)=>s.scope_id+'/'+s.generation;
export function parseScope(v:unknown):Scope {
  if(!obj(v)||!keys(v,['schema_version','scope_id','generation','profile','intent_source','enabled','disabled','adapters'])
    ||v.schema_version!==1||typeof v.scope_id!=='string'||!(/^[a-z][a-z0-9_-]{0,63}$/).test(v.scope_id)||v.scope_id==='host-loopback'
    ||typeof v.generation!=='string'||!/^[a-f0-9]{32}$/.test(v.generation)
    ||!oneOf(v.profile,['opa','opa-spire'] as const)||v.intent_source!=='local_operator'
    ||!ids(v.enabled)||!ids(v.disabled)||!ids(v.adapters))return invalid();
  if(v.enabled.some(x=>(v.disabled as ServiceId[]).includes(x))||!v.adapters.every(x=>(v.enabled as ServiceId[]).includes(x))
    ||!equalIds(v.adapters,v.profile==='opa'?['opa']:['opa','spire-agent','spire-server']))return invalid();
  return v as Scope;
}
export function parseScopes(v:unknown):Scope[] {
  if(!obj(v)||!keys(v,['schema_version','scopes'])||v.schema_version!==1||!Array.isArray(v.scopes)||v.scopes.length>64)return invalid();
  const scopes=v.scopes.map(parseScope);
  if(new Set(scopes.map(s=>s.scope_id)).size!==scopes.length)return invalid();
  return scopes;
}
const healthStates=['available','unavailable','unknown'] as const;
function parseHealth(v:unknown, intent:Observation['intent'], coverage:Observation['coverage']):Health {
  if(!obj(v)||!keys(v,['state','reason','last_known_state','checked_at','method','duration_ms','http_status'])
    ||!oneOf(v.state,[...healthStates,'stale','disabled'] as const)
    ||!nullableInt(v.duration_ms,0,3000)||!nullableInt(v.http_status,100,599))return invalid();
  const pending=intent==='disabled'?'profile_disabled':coverage==='pending'?'adapter_pending':null;
  if(v.checked_at===null){
    if(v.state!==(intent==='disabled'?'disabled':'unknown')||v.reason!==(pending??'no_sample')
      ||v.last_known_state!==null||v.method!==null||v.duration_ms!==null||v.http_status!==null)return invalid();
  }else{
    if(pending!==null||!utc(v.checked_at)||v.method!=='internal_http'||v.duration_ms===null)return invalid();
    if(v.state==='stale'){
      if(v.reason!=='sample_expired'||!oneOf(v.last_known_state,healthStates))return invalid();
    }else{
      if(v.last_known_state!==null||!oneOf(v.state,healthStates))return invalid();
      if(v.state==='available'&&(v.reason!=='expected_response'||v.http_status!==200))return invalid();
      if(v.state==='unavailable'&&(!oneOf(v.reason,['timeout','connection_failed','not_ready'] as const)
        ||(v.reason==='not_ready'?(v.http_status===null||v.http_status===200):v.http_status!==null)))return invalid();
      if(v.state==='unknown'&&v.reason!=='invalid_response')return invalid();
    }
  }
  return v as Health;
}
function parseDeployment(v:unknown):Deployment {
  if(!obj(v)||!keys(v,['state','observed_at','source','freshness','reason'])
    ||!oneOf(v.state,['running','stopped','absent','unknown'] as const)||!oneOf(v.freshness,['fresh','stale','unknown'] as const))return invalid();
  if(v.freshness==='unknown'){
    if(v.state!=='unknown'||v.observed_at!==null||v.source!==null||v.reason!=='no_inventory')return invalid();
  }else{
    if(!utc(v.observed_at)||v.source!=='trusted_docker_inventory')return invalid();
    if(v.freshness==='stale'?(v.state!=='unknown'||v.reason!=='inventory_expired'):
      (!oneOf(v.reason,['observed','unbound','inspection_unavailable','identity_conflict'] as const)||(v.reason!=='observed'&&v.state!=='unknown')))return invalid();
  }
  return v as Deployment;
}
export function parseInventory(v:unknown, expected:Scope):Inventory {
  if(!obj(v)||!keys(v,['schema_version','scope','ingestion','observations'])||v.schema_version!==1
    ||!oneOf(v.ingestion,['accepted','duplicate','missing','rejected'] as const)
    ||!Array.isArray(v.observations)||v.observations.length!==serviceIds.length)return invalid();
  const scope=parseScope(v.scope);
  if(scopeKey(scope)!==scopeKey(expected)||scope.profile!==expected.profile||
    !equalIds(scope.enabled,expected.enabled)||!equalIds(scope.disabled,expected.disabled)||!equalIds(scope.adapters,expected.adapters))return invalid();
  const observations:Observation[]=v.observations.map(row=>{
    if(!obj(row)||!keys(row,['schema_version','scope_id','generation','service_id','intent','coverage','deployment','health','control_effectiveness'])
      ||row.schema_version!==1||row.scope_id!==scope.scope_id||row.generation!==scope.generation
      ||!oneOf(row.service_id,serviceIds)||row.control_effectiveness!=='not_assessed')return invalid();
    const intent=scope.enabled.includes(row.service_id)?'enabled':scope.disabled.includes(row.service_id)?'disabled':'unknown';
    const coverage=scope.adapters.includes(row.service_id)?'implemented':'pending';
    if(row.intent!==intent||row.coverage!==coverage)return invalid();
    const health=parseHealth(row.health,intent,coverage), deployment=parseDeployment(row.deployment);
    return {...row,health,deployment} as Observation;
  });
  if(new Set(observations.map(r=>r.service_id)).size!==serviceIds.length)return invalid();
  return {schema_version:1,scope,ingestion:v.ingestion,observations};
}
type Deadlines=Partial<Record<ServiceId,{health:number|null;deployment:number|null}>>;
export type Received = {inventory:Inventory; wall:number; tick:number; deadlines?:Deadlines};
const ttl=30_000;
const deadline=(value:string|null,wall:number,tick:number)=>value===null?null:
  tick+Math.max(0,ttl-Math.max(0,wall-Date.parse(value)));
const minDeadline=(fresh:number|null,old:number|null|undefined)=>fresh===null||old==null?fresh:Math.min(fresh,old);
export function agedInventory(received:Received, wall:number, tick:number):Inventory {
  // Check both wall clock and elapsed time; never extend a capture because the browser clock rolls back.
  const now=Math.max(wall,received.wall+Math.max(0,tick-received.tick));
  const expired=(value:string|null,limit:number|null|undefined)=>value!==null&&
    (now-Date.parse(value)>=ttl||Date.parse(value)-received.wall>5000||(limit!=null&&tick>=limit));
  return {...received.inventory, observations:received.inventory.observations.map(row=>{
    let {health,deployment}=row;
    if(health.checked_at!==null&&health.state!=='stale'&&health.state!=='disabled'&&expired(health.checked_at,received.deadlines?.[row.service_id]?.health)){
      health={...health,state:'stale',last_known_state:health.state,reason:'sample_expired'};
    }
    if(deployment.freshness==='fresh'&&expired(deployment.observed_at,received.deadlines?.[row.service_id]?.deployment)){
      deployment={...deployment,state:'unknown',freshness:'stale',reason:'inventory_expired'};
    }
    return {...row,health,deployment};
  })};
}
export function receiveInventory(previous:Received|null, inventory:Inventory, wall:number,tick:number):Received {
  const deadlines:Deadlines={};
  for(const row of inventory.observations){
    const old=previous&&scopeKey(previous.inventory.scope)===scopeKey(inventory.scope)
      ?previous.inventory.observations.find(r=>r.service_id===row.service_id):undefined;
    const oldLimits=previous?.deadlines?.[row.service_id];
    deadlines[row.service_id]={
      health:minDeadline(deadline(row.health.checked_at,wall,tick),
        old&&previous&&old.health.checked_at===row.health.checked_at
          ?oldLimits?.health??deadline(old.health.checked_at,previous.wall,previous.tick):null),
      deployment:minDeadline(deadline(row.deployment.observed_at,wall,tick),
        old&&previous&&old.deployment.observed_at===row.deployment.observed_at
          ?oldLimits?.deployment??deadline(old.deployment.observed_at,previous.wall,previous.tick):null),
    };
  }
  let next:Received={inventory,wall,tick,deadlines};
  if(previous&&scopeKey(previous.inventory.scope)===scopeKey(inventory.scope)){
    const prior=agedInventory(previous,wall,tick);
    // A reread cannot renew a locally expired capture; earlier captures are also stale.
    next={...next,inventory:{...inventory,observations:inventory.observations.map(row=>{
      const old=prior.observations.find(r=>r.service_id===row.service_id)!;
      let {health,deployment}=row;
      const time=Date.parse(health.checked_at??''),oldTime=Date.parse(old.health.checked_at??'');
      if(health.checked_at&&health.state!=='stale'&&health.state!=='disabled'&&
        (time<oldTime||(time===oldTime&&old.health.state==='stale'))){
        health={...health,state:'stale',last_known_state:health.state,reason:'sample_expired'};
      }
      const observed=Date.parse(deployment.observed_at??''),oldObserved=Date.parse(old.deployment.observed_at??'');
      if(deployment.freshness==='fresh'&&(observed<oldObserved||
        (observed===oldObserved&&old.deployment.freshness==='stale'))){
        deployment={...deployment,state:'unknown',freshness:'stale',reason:'inventory_expired'};
      }
      return {...row,health,deployment};
    })}};
  }
  return {...next,inventory:agedInventory(next,wall,tick)};
}
export function nodeStatus(row:Observation):{label:string;tone:Node['tone']} {
  // Color is exclusively the observed health dimension, never control effectiveness or deployment.
  const tone=row.health.state==='available'?'positive':row.health.state==='unavailable'?'negative':
    row.health.state==='stale'?'warning':'muted';
  return {label:'Health: '+row.health.state,tone};
}
export const scopedTopology:TopologyDefinition={
  id:'scoped-services',title:'Scoped service topology',
  description:'Logical service dependencies from the Lab 01 design, not measured traffic or discovered Docker network membership. Optional services are shown separately.',
  containers:[
    {id:'core',x:10,y:10,width:640,height:270,title:'Core lab services'},
    {id:'optional',x:675,y:10,width:260,height:270,title:'Optional identity and secrets'},
  ],
  nodes:[
    {id:'gateway',title:serviceNames.gateway,x:40,y:117,width:245,height:62,containerId:'core',subtitle:'Policy enforcement'},
    {id:'keycloak',title:serviceNames.keycloak,x:390,y:46,width:225,height:62,containerId:'core',subtitle:'Identity provider'},
    {id:'registry',title:serviceNames.registry,x:390,y:117,width:225,height:62,containerId:'core',subtitle:'Lifecycle state'},
    {id:'opa',title:serviceNames.opa,x:390,y:188,width:225,height:62,containerId:'core',subtitle:'Policy decisions'},
    {id:'spire-server',title:serviceNames['spire-server'],x:695,y:46,width:220,height:62,containerId:'optional',subtitle:'Workload identity'},
    {id:'spire-agent',title:serviceNames['spire-agent'],x:695,y:117,width:220,height:62,containerId:'optional',subtitle:'Workload identity'},
    {id:'openbao',title:serviceNames.openbao,x:695,y:188,width:220,height:62,containerId:'optional',subtitle:'Secrets'},
  ],
  edges:[
    {id:'identity',source:'gateway',target:'keycloak',type:'dependency',points:[[285,130],[335,130],[335,77],[390,77]]},
    {id:'lifecycle',source:'gateway',target:'registry',type:'dependency',points:[[285,148],[390,148]]},
    {id:'policy',source:'gateway',target:'opa',type:'dependency',points:[[285,166],[335,166],[335,219],[390,219]]},
  ],flows:[],
};
