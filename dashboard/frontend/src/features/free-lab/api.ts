import { declaredNetworks, planIssues, type DeclaredNetwork } from './planModel';

type Endpoint = {
  id: string;
  container_port: number;
  scope: 'internal' | 'loopback_optional';
};

export type Service = {
  id: string;
  name: string;
  status: 'preview' | 'dependency' | 'pending';
  reason: string;
  requires: string[];
  conflicts: string[];
  networks: DeclaredNetwork[];
  volumes: string[];
  endpoints: Endpoint[];
};
export type Catalog = { schema_version: 1; catalog_version: string; services: Service[] };
export type Selection = { catalog_version: string; service_ids: string[]; publish_endpoint_ids: string[] };
export type Binding = {
  endpoint_id: string;
  service_id: string;
  host_address: '127.0.0.1';
  host_port: number;
  container_port: number;
  protocol: 'tcp';
};
export type Plan = Catalog & { requested_service_ids: string[]; bindings: Binding[]; plan_digest: string };
export type Environment = {
  id: string;
  project: string;
  revision: number;
  last_verified_state: 'unapplied' | 'running' | 'stopped';
  generation: string | null;
  plan: Plan;
};
const observedStates = ['unknown', 'absent', 'partial', 'running', 'stopped'] as const;
export type Observation = {
  environment: Environment;
  observed_state: typeof observedStates[number];
  pending_operation_id: string | null;
  recovery_required: boolean;
  can_reconcile: boolean;
};
export type Operation = 'apply' | 'stop' | 'resume' | 'reconcile';

const base = '/api/v1/free-lab';
const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === 'object' && !Array.isArray(value);
const text = (value: unknown): value is string => typeof value === 'string';
const identifier = (value: unknown): value is string => text(value) && value.length <= 64 && /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(value);
const strings = (value: unknown): value is string[] => Array.isArray(value) && value.length <= 64 && value.every(identifier);
const id = (value: unknown): value is string => text(value) && /^[a-f0-9]{32}$/.test(value);
const digest = (value: unknown): value is string => text(value) && /^[a-f0-9]{64}$/.test(value);
const port = (value: unknown): value is number =>
  typeof value === 'number' && Number.isInteger(value) && value >= 1 && value <= 65535;
const endpoint = (value: unknown): value is Endpoint =>
  object(value) && identifier(value.id) && port(value.container_port) &&
  (value.scope === 'internal' || value.scope === 'loopback_optional');
const service = (value: unknown): value is Service =>
  object(value) && identifier(value.id) && text(value.name) && value.name.length <= 80 && text(value.reason) && value.reason.length <= 200 &&
  (value.status === 'preview' || value.status === 'dependency' || value.status === 'pending') && strings(value.requires) && strings(value.conflicts) &&
  strings(value.networks) && value.networks.every(network => declaredNetworks.some(name => name === network)) && strings(value.volumes) && Array.isArray(value.endpoints) && value.endpoints.length <= 16 && value.endpoints.every(endpoint);
const catalog = (value: unknown): value is Catalog =>
  object(value) && value.schema_version === 1 && text(value.catalog_version) &&
  Array.isArray(value.services) && value.services.length > 0 && value.services.length <= 32 && value.services.every(service);
const binding = (value: unknown): value is Binding =>
  object(value) && identifier(value.endpoint_id) && identifier(value.service_id) && value.host_address === '127.0.0.1' &&
  value.protocol === 'tcp' && port(value.host_port) && port(value.container_port);
const plan = (value: unknown): value is Plan =>
  object(value) && digest(value.plan_digest) && strings(value.requested_service_ids) &&
  Array.isArray(value.bindings) && value.bindings.length <= 64 && value.bindings.every(binding) && catalog(value) &&
  planIssues(value as Plan).length === 0;
const environment = (value: unknown): value is Environment =>
  object(value) && id(value.id) && value.project === `eas-free-${value.id}` &&
  typeof value.revision === 'number' && Number.isSafeInteger(value.revision) && value.revision >= 1 &&
  (value.generation === null ? value.last_verified_state === 'unapplied' :
    id(value.generation) && (value.last_verified_state === 'running' || value.last_verified_state === 'stopped')) &&
  plan(value.plan);
const observation = (value: unknown): value is Observation =>
  object(value) && environment(value.environment) && observedStates.some(state => state === value.observed_state) &&
  (value.pending_operation_id === null || id(value.pending_operation_id)) &&
  typeof value.recovery_required === 'boolean' && typeof value.can_reconcile === 'boolean' &&
  (!value.recovery_required || id(value.pending_operation_id)) && (!value.can_reconcile || value.recovery_required);

export class FreeLabError extends Error {
  constructor(message: string, readonly code?: string) {
    super(message);
  }
}

async function request(path: string, init: RequestInit = {}): Promise<unknown> {
  const response = await fetch(base + path, { ...init, cache: 'no-store' });
  const value: unknown = await response.json().catch(() => null);
  if (response.ok) return value;
  const detail = object(value) ? value.detail : undefined;
  if (object(detail) && text(detail.message)) {
    throw new FreeLabError(detail.message, text(detail.code) ? detail.code : undefined);
  }
  throw new FreeLabError(text(detail) ? detail : `Free Lab request failed (HTTP ${response.status}).`);
}

function post(action: 'preview-free-lab' | 'manage-free-lab', body: object): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-EAS-Action': action },
    body: JSON.stringify(body),
  };
}

export const operationId = () => crypto.randomUUID().replaceAll('-', '');

export async function getCatalog(signal: AbortSignal): Promise<Catalog> {
  const result = await request('/catalog', { signal });
  if (!catalog(result)) throw new FreeLabError('The Free Lab catalog could not be read.');
  return result;
}

export async function listEnvironments(signal: AbortSignal): Promise<Environment[]> {
  const result = await request('/environments', { signal });
  if (!Array.isArray(result) || !result.every(environment)) {
    throw new FreeLabError('The saved environments could not be read.');
  }
  return result;
}

export async function inspectEnvironment(environmentId: string, signal: AbortSignal): Promise<Observation> {
  const result = await request(`/environments/${encodeURIComponent(environmentId)}`, { signal });
  if (!observation(result) || result.environment.id !== environmentId) {
    throw new FreeLabError('The response could not be matched to the selected environment.');
  }
  return result;
}

function sameIds(actual: string[], expected: string[]) {
  const sorted = [...expected].sort();
  return actual.length === sorted.length && [...actual].sort().every((value, index) => value === sorted[index]);
}

export async function previewSelection(selection: Selection): Promise<Plan> {
  const result = await request('/preview', post('preview-free-lab', selection));
  if (!plan(result) || result.catalog_version !== selection.catalog_version ||
    !sameIds(result.requested_service_ids, selection.service_ids) ||
    !sameIds(result.bindings.map(row => row.endpoint_id), selection.publish_endpoint_ids)) {
    throw new FreeLabError('The preview could not be matched to the selected services and endpoints.');
  }
  return result;
}

export function selectionFromPlan(plan: Plan): Selection {
  return {
    catalog_version: plan.catalog_version,
    service_ids: plan.requested_service_ids,
    publish_endpoint_ids: plan.bindings.map(binding => binding.endpoint_id),
  };
}

export function portableConfiguration(plan: Plan): Blob {
  const { service_ids, publish_endpoint_ids } = selectionFromPlan(plan);
  return new Blob([
    JSON.stringify({ schema_version: 1, service_ids, publish_endpoint_ids }, null, 2) + '\n',
  ], { type: 'application/json' });
}

export async function previewConfiguration(file: File, currentCatalog: Catalog): Promise<Plan> {
  if (file.size > 8192) throw new FreeLabError('Select a Free Lab configuration of 8 KiB or smaller.');
  const result = await request('/configurations/preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-EAS-Action': 'preview-free-lab' },
    body: file,
  });
  if (!plan(result)) throw new FreeLabError('The imported configuration could not be previewed.');
  if (result.catalog_version !== currentCatalog.catalog_version) {
    throw new FreeLabError('The Free Lab catalog changed. Reload the catalog and import the file again.');
  }
  return result;
}

export async function saveEnvironment(selection: Selection, preview: Plan, requestId: string): Promise<Environment> {
  const result = await request('/environments', post('manage-free-lab', {
    ...selection, plan_digest: preview.plan_digest, request_id: requestId,
  }));
  if (!environment(result) || result.plan.plan_digest !== preview.plan_digest || result.revision !== 1 ||
    result.generation !== null) {
    throw new FreeLabError('The response did not confirm the saved plan.');
  }
  return result;
}

export async function changeEnvironment(current: Environment, operation: Operation, requestId: string) {
  const result = await request(`/environments/${encodeURIComponent(current.id)}/${operation}`, post('manage-free-lab', {
    expected_revision: current.revision, request_id: requestId,
  }));
  const expectedState = operation === 'stop' ? 'stopped' : 'running';
  if (!environment(result) || result.id !== current.id || result.plan.plan_digest !== current.plan.plan_digest ||
    result.revision !== current.revision + 1 || result.generation === null ||
    (current.generation !== null && result.generation !== current.generation) ||
    (operation !== 'reconcile' && result.last_verified_state !== expectedState)) {
    throw new FreeLabError('The response did not confirm the requested lifecycle change.');
  }
  return result;
}
