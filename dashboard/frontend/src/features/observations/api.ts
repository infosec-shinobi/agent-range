import {parseScopes,parseInventory,parseScope,type Scope,type Inventory} from './model.ts';
const route='/api/v1/service-observations';
export async function getObservationScopes(signal:AbortSignal):Promise<Scope[]> {
  const r=await fetch(route,{signal,cache:'no-store'});
  if(!r.ok)throw new Error('Registered scopes unavailable');
  return parseScopes(await r.json());
}
export async function getScopedInventory(scope:Scope, signal:AbortSignal):Promise<Inventory> {
  const expected=parseScope(scope);
  const r=await fetch(route+'/'+encodeURIComponent(expected.scope_id),{signal,cache:'no-store'});
  if(r.status===404||r.status===409)throw new Error('Scope changed. Refresh registered scopes and select its current generation.');
  if(!r.ok)throw new Error('Scoped observations unavailable');
  return parseInventory(await r.json(),expected);
}
