export type Health = {status:'ok';service:'playground-api';api_version:'v1'};
export async function getHealth(signal: AbortSignal): Promise<Health> {
  const response = await fetch('/api/v1/health', {signal, cache:'no-store'});
  if (!response.ok) throw new Error('API unavailable');
  const data: unknown = await response.json();
  if (!data || typeof data !== 'object' || !('status' in data) || data.status !== 'ok' || !('service' in data) || data.service !== 'playground-api' || !('api_version' in data) || data.api_version !== 'v1') throw new Error('Unexpected API response');
  return {status:'ok',service:'playground-api',api_version:'v1'};
}

export type Control = {id:string;name:string;objective:string;enforcement_point:string};
export type Scenario = {id:string;title:string;controls:string[];action:string;expected:{http_status:number}};
export type Lab = {id:string;title:string;description:string;schema_version:1;manual_path:string;services:string[];scenarios:Scenario[];controls:Control[]};
export type Catalog = {labs:Lab[];issues:{directory:string;reason:string}[]};
type Obj = Record<string,unknown>;
const obj=(v:unknown):v is Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(x=>typeof x==='string');
const fields=(v:Obj,keys:string[])=>keys.every(k=>typeof v[k]==='string');
const control=(v:unknown):v is Control=>obj(v)&&fields(v,['id','name','objective','enforcement_point']);
const scenario=(v:unknown):v is Scenario=>obj(v)&&fields(v,['id','title','action'])&&strings(v.controls)&&obj(v.expected)&&typeof v.expected.http_status==='number'&&Number.isInteger(v.expected.http_status)&&v.expected.http_status>=100&&v.expected.http_status<=599;
const lab=(v:unknown):v is Lab=>obj(v)&&fields(v,['id','title','description','manual_path'])&&v.schema_version===1&&strings(v.services)&&Array.isArray(v.scenarios)&&v.scenarios.every(scenario)&&Array.isArray(v.controls)&&v.controls.every(control);
export async function getLabs(signal:AbortSignal):Promise<Catalog>{
 const response=await fetch('/api/v1/labs',{signal,cache:'no-store'});
 if(!response.ok)throw new Error('Catalog unavailable');
 const v:unknown=await response.json();
 if(!obj(v)||!Array.isArray(v.labs)||!v.labs.every(lab)||!Array.isArray(v.issues)||!v.issues.every(i=>obj(i)&&fields(i,['directory','reason'])))throw new Error('Invalid catalog response');
 return {labs:v.labs,issues:v.issues};
}

export type ServiceObservation={id:string;name:string;role:string;endpoint:string|null;status:'available'|'unavailable'|'unknown';reason:string;checked_at:string;duration_ms:number|null;http_status:number|null;control_effectiveness:'not_assessed'};
const nullableInt=(v:unknown)=>v===null||(typeof v==='number'&&Number.isInteger(v)&&v>=0);
const observation=(v:unknown):v is ServiceObservation=>obj(v)&&fields(v,['id','name','role','reason','checked_at'])&&(v.endpoint===null||typeof v.endpoint==='string')&&(v.status==='available'||v.status==='unavailable'||v.status==='unknown')&&nullableInt(v.duration_ms)&&nullableInt(v.http_status)&&v.control_effectiveness==='not_assessed'&&typeof v.checked_at==='string'&&Number.isFinite(Date.parse(v.checked_at));
export async function getServices(signal:AbortSignal):Promise<ServiceObservation[]>{
 let response=await fetch('/api/v1/services',{signal,cache:'no-store'});
 // A prior request can still be finishing after React development remount.
 if(response.status===429){
  await new Promise<void>(resolve=>window.setTimeout(resolve,3200));
  signal.throwIfAborted();
  response=await fetch('/api/v1/services',{signal,cache:'no-store'});
 }
 if(!response.ok)throw new Error('Service observations unavailable');
 const v:unknown=await response.json();
 if(!obj(v)||!Array.isArray(v.services)||!v.services.every(observation))throw new Error('Invalid service response');
 return v.services;
}

export type Run={run_id:string;lab_id:string;project:string;status:'running'|'pass'|'fail'|'error';started_at:string;finished_at:string|null;exit_code:number|null;evidence_path:string|null;reason:string;recovery_required:boolean;cancel_requested:boolean};
export type RunSnapshot={supported_labs:string[];blocked:boolean;latest:Run|null;lock_recovery_run_id:string|null};
const nullableString=(v:unknown)=>v===null||typeof v==='string';
const run=(v:unknown):v is Run=>obj(v)&&fields(v,['run_id','lab_id','project','started_at','reason'])&&(v.status==='running'||v.status==='pass'||v.status==='fail'||v.status==='error')&&nullableString(v.finished_at)&&nullableString(v.evidence_path)&&(v.exit_code===null||typeof v.exit_code==='number')&&typeof v.recovery_required==='boolean'&&typeof v.cancel_requested==='boolean';
function runSnapshot(v:unknown):RunSnapshot {
 if(!obj(v)||!strings(v.supported_labs)||typeof v.blocked!=='boolean'||!(v.latest===null||run(v.latest)))throw new Error('Invalid run status');
 const recoveryId=v.blocked&&v.latest?.recovery_required&&v.lock_recovery_run_id===v.latest.run_id?v.latest.run_id:null;
 return {supported_labs:v.supported_labs,blocked:v.blocked,latest:v.latest,lock_recovery_run_id:recoveryId};
}
export async function getRuns(signal:AbortSignal):Promise<RunSnapshot>{
 const r=await fetch('/api/v1/runs',{signal,cache:'no-store'});
 if(!r.ok)throw new Error('Run status unavailable');
 return runSnapshot(await r.json());
}
export async function clearExecutionLock(run_id:string,signal:AbortSignal):Promise<RunSnapshot>{
 const r=await fetch('/api/v1/runs/recovery',{
   method:'POST',headers:{'Content-Type':'application/json','X-EAS-Action':'clear-execution-lock'},
   body:JSON.stringify({run_id}),signal,
 });
 const body:unknown=await r.json();
 if(!r.ok)throw new Error(obj(body)&&typeof body.detail==='string'?body.detail:'Lock recovery could not be confirmed.');
 return runSnapshot(body);
}

export async function cancelRun(run_id:string,signal:AbortSignal):Promise<RunSnapshot>{
 if(!/^[a-f0-9]{32}$/.test(run_id))throw new Error('Invalid run ID');
 const r=await fetch('/api/v1/runs/cancel',{
   method:'POST',headers:{'Content-Type':'application/json','X-EAS-Action':'cancel-run'},
   body:JSON.stringify({run_id}),signal,
 });
 if(r.status!==202)throw new Error('Cancellation not confirmed. Refresh run status.');
 const value=runSnapshot(await r.json());
 if(!value.latest||value.latest.run_id!==run_id||!value.latest.cancel_requested||value.latest.status!=='running'||!value.blocked)
   throw new Error('Invalid cancellation acknowledgement');
 return value;
}

export async function startRun(lab_id:string,signal:AbortSignal):Promise<Run>{
 const r=await fetch('/api/v1/runs',{method:'POST',headers:{'Content-Type':'application/json','X-EAS-Action':'start-run'},body:JSON.stringify({lab_id}),signal});
 if(r.status===409)throw new Error('Run active or recovery required');
 if(r.status!==202)throw new Error('Start request rejected or unavailable');
 const v:unknown=await r.json();
 if(!run(v))throw new Error('Invalid start response');
 return v;
}

export type SandboxSwitch = 'on' | 'off';
export type SandboxSettings = {
  opa_dependency_fault: SandboxSwitch;
  policy_comparison: SandboxSwitch;
};
export const sandboxBaseline: SandboxSettings = { opa_dependency_fault: 'off', policy_comparison: 'off' };
type SandboxScope = 'lab-01-sandbox';
export type SandboxConfiguration = {
  environment_id: SandboxScope;
} & (
  { configuration_status: 'verified'; runtime_status: 'fixture_ready'; revision: number; settings: SandboxSettings } |
  { configuration_status: 'recovery_required'; runtime_status: 'unavailable'; revision: number | null; settings: SandboxSettings | null }
);
export type VerifiedSandboxConfiguration = Extract<SandboxConfiguration, { configuration_status: 'verified' }>;
export type SandboxScenario = 'active-read' | 'active-delete';
const sandboxOutcomes = ['allowed', 'policy_denied', 'decision_unavailable', 'authentication_rejected', 'unknown'] as const;
export type SandboxObservation = {
  environment_id: SandboxScope;
  operation_id: string;
  configuration_revision: number;
  scenario: SandboxScenario;
  gateway_source: 'isolated_fixture';
  outcome: typeof sandboxOutcomes[number];
  expected_http_status: number;
  gateway_http_status: number;
  assertion: 'pass' | 'fail';
  protected_operation_reached: boolean;
  opa_fault_configured: boolean;
  opa_fault_reached: boolean;
  opa_availability: 'unknown';
  observed_at: string;
  fixture_observations?: { registry_responded: boolean; policy_decision: 'allow' | 'deny' | null };
  policy_comparison:
    { status: 'disabled' | 'not_applicable' | 'unavailable' } |
    { status: 'simulated'; projected_outcome: 'protected_operation_would_be_reachable' };
};

const sandboxPath = '/api/v1/sandbox';
const sandboxRevision = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const sandboxSwitch = (v: unknown): v is SandboxSwitch => v === 'on' || v === 'off';
const sandboxSettings = (v: unknown): v is SandboxSettings =>
  obj(v) && sandboxSwitch(v.opa_dependency_fault) && sandboxSwitch(v.policy_comparison);
const sandboxConfiguration = (v: unknown): v is SandboxConfiguration =>
  obj(v) && v.environment_id === 'lab-01-sandbox' && (
    (v.configuration_status === 'verified' && v.runtime_status === 'fixture_ready' &&
      sandboxRevision(v.revision) && sandboxSettings(v.settings)) ||
    (v.configuration_status === 'recovery_required' && v.runtime_status === 'unavailable' &&
      ((v.revision === null && v.settings === null) || (sandboxRevision(v.revision) && sandboxSettings(v.settings))))
  );
const httpStatus = (v: unknown) => typeof v === 'number' && Number.isInteger(v) && v >= 100 && v <= 599;
const sandboxObservation = (v: unknown): v is SandboxObservation =>
  obj(v) && v.environment_id === 'lab-01-sandbox' && v.gateway_source === 'isolated_fixture' &&
  sandboxRevision(v.configuration_revision) && (v.scenario === 'active-read' || v.scenario === 'active-delete') &&
  typeof v.operation_id === 'string' && /^[a-f0-9]{32}$/.test(v.operation_id) &&
  sandboxOutcomes.some(outcome => outcome === v.outcome) &&
  httpStatus(v.expected_http_status) && httpStatus(v.gateway_http_status) &&
  (v.assertion === 'pass' || v.assertion === 'fail') &&
  typeof v.protected_operation_reached === 'boolean' &&
  typeof v.opa_fault_configured === 'boolean' && typeof v.opa_fault_reached === 'boolean' &&
  v.opa_availability === 'unknown' && typeof v.observed_at === 'string' && Number.isFinite(Date.parse(v.observed_at)) &&
  (v.fixture_observations === undefined || (obj(v.fixture_observations) &&
    typeof v.fixture_observations.registry_responded === 'boolean' &&
    (v.fixture_observations.policy_decision === null || v.fixture_observations.policy_decision === 'allow' ||
      v.fixture_observations.policy_decision === 'deny'))) &&
  obj(v.policy_comparison) && (
    v.policy_comparison.status === 'disabled' || v.policy_comparison.status === 'not_applicable' ||
    v.policy_comparison.status === 'unavailable' || (v.policy_comparison.status === 'simulated' &&
      v.policy_comparison.projected_outcome === 'protected_operation_would_be_reachable')
  );

export class SandboxRequestError extends Error {
  readonly configuration?: SandboxConfiguration;
  readonly busy: boolean;
  constructor(message: string, configuration?: SandboxConfiguration, busy = false) {
    super(message);
    this.configuration = configuration;
    this.busy = busy;
  }
}

async function sandboxRequest(path: string, init: RequestInit): Promise<unknown> {
  const response = await fetch(sandboxPath + path, { ...init, cache: 'no-store' });
  const payload: unknown = await response.json().catch(() => null);
  if (response.ok) return payload;
  const detail = obj(payload) ? payload.detail : undefined;
  if (obj(detail) && sandboxConfiguration(detail.configuration)) {
    if (response.status === 503 && detail.configuration.configuration_status === 'recovery_required') {
      throw new SandboxRequestError('Sandbox configuration needs recovery.', detail.configuration);
    }
    if (response.status === 409 && detail.configuration.configuration_status === 'verified') {
      throw new SandboxRequestError('The Sandbox revision changed. Review the latest settings and try again.', detail.configuration);
    }
  }
  if (response.status === 409 && detail === 'Sandbox configuration busy') {
    throw new SandboxRequestError('Sandbox is busy. Try again shortly.', undefined, true);
  }
  throw new SandboxRequestError(`Sandbox request failed (HTTP ${response.status}).`);
}

function sandboxAction(method: 'PUT' | 'POST', action: string, body: object, signal: AbortSignal): RequestInit {
  return {
    method, signal,
    headers: { 'Content-Type': 'application/json', 'X-EAS-Action': action },
    body: JSON.stringify(body),
  };
}

async function readSandboxConfiguration(path: string, init: RequestInit) {
  const result = await sandboxRequest(path, init);
  if (!sandboxConfiguration(result) || result.configuration_status !== 'verified') {
    throw new SandboxRequestError('The Sandbox configuration response could not be verified.');
  }
  return result;
}

export function getSandboxConfiguration(signal: AbortSignal) {
  return readSandboxConfiguration('/config', { signal });
}

export function sameSandboxSettings(a: SandboxSettings, b: SandboxSettings): boolean {
  return a.opa_dependency_fault === b.opa_dependency_fault && a.policy_comparison === b.policy_comparison;
}

export async function changeSandboxConfiguration(
  current: VerifiedSandboxConfiguration,
  settings: SandboxSettings | null,
  signal: AbortSignal,
) {
  const revision = { expected_revision: current.revision };
  const result = settings
    ? await readSandboxConfiguration('/config', sandboxAction('PUT', 'configure-sandbox', { ...revision, settings }, signal))
    : await readSandboxConfiguration('/config/reset', sandboxAction('POST', 'reset-sandbox', revision, signal));
  const desired = settings ?? sandboxBaseline;
  const expectedRevision = current.revision + (sameSandboxSettings(current.settings, desired) ? 0 : 1);
  if (result.revision !== expectedRevision || !sameSandboxSettings(result.settings, desired)) {
    throw new SandboxRequestError('The response did not acknowledge the requested settings.');
  }
  return result;
}

export async function runSandboxExperiment(
  current: VerifiedSandboxConfiguration,
  scenario: SandboxScenario,
  signal: AbortSignal,
): Promise<SandboxObservation> {
  const result = await sandboxRequest('/experiments', sandboxAction('POST', 'run-sandbox', {
    expected_revision: current.revision, scenario,
  }, signal));
  if (!sandboxObservation(result) || result.configuration_revision !== current.revision || result.scenario !== scenario ||
    result.opa_fault_configured !== (current.settings.opa_dependency_fault === 'on') ||
    (result.policy_comparison.status === 'disabled') !== (current.settings.policy_comparison === 'off')) {
    throw new SandboxRequestError('The observation could not be matched to the requested experiment.');
  }
  return result;
}

export const assertionOutcomes = ['pass', 'fail', 'error', 'not_run'] as const;
export type AssertionOutcome = typeof assertionOutcomes[number];
export type RunOutcome = Exclude<AssertionOutcome, 'not_run'>;

type EvidenceAssertion = {
  scenario: string;
  controls: string[];
  outcome: AssertionOutcome;
  expected: number;
  actual: number | null;
  reason: string;
  finished_at?: string | null;
};

export type RunEvidence = {
  run_id: string;
  lab_id?: string;
  outcome: RunOutcome;
  exit_code: number;
  cleanup: 'success' | 'error' | 'not_required';
  reason: string;
  duration_ms: number;
  finished_at: string;
  manifest_matches: boolean;
  manifest_sha256?: string | null;
  scenarios: EvidenceAssertion[];
  controls: Control[];
  control_effectiveness: 'not_assessed';
};

const outcomeOf = (value: unknown): value is AssertionOutcome => assertionOutcomes.some(outcome => outcome === value);
const runOutcome = (value: unknown): value is RunOutcome => value === 'pass' || value === 'fail' || value === 'error';
const runId = (value: unknown): value is string => typeof value === 'string' && /^[a-f0-9]{32}$/.test(value);
const timestamp = (value: unknown): value is string => typeof value === 'string' && Number.isFinite(Date.parse(value));
const natural = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;

const evidenceAssertion = (value: unknown): value is EvidenceAssertion =>
  obj(value) && fields(value, ['scenario', 'reason']) && strings(value.controls) &&
  outcomeOf(value.outcome) && httpStatus(value.expected) && (value.actual === null || httpStatus(value.actual)) &&
  (value.finished_at == null || timestamp(value.finished_at));

export const runEvidence = (value: unknown): value is RunEvidence =>
  obj(value) && value.schema_version === 1 && runId(value.run_id) && runOutcome(value.outcome) &&
  (value.exit_code === 0 || value.exit_code === 1 || value.exit_code === 2) &&
  (value.cleanup === 'success' || value.cleanup === 'error' || value.cleanup === 'not_required') &&
  typeof value.reason === 'string' && natural(value.duration_ms) && timestamp(value.finished_at) &&
  (value.lab_id === undefined || typeof value.lab_id === 'string') &&
  typeof value.manifest_matches === 'boolean' &&
  (value.manifest_sha256 == null || (typeof value.manifest_sha256 === 'string' && /^[0-9a-f]{64}$/.test(value.manifest_sha256))) &&
  value.control_effectiveness === 'not_assessed' &&
  Array.isArray(value.scenarios) && value.scenarios.every(evidenceAssertion) &&
  Array.isArray(value.controls) && value.controls.every(control);

export async function getRunEvidence(id: string, signal: AbortSignal, archiveOnly = false, expectedLab?: string): Promise<RunEvidence> {
  if (!runId(id)) throw new Error('Invalid run ID');
  const path = archiveOnly ? `/api/v1/evidence/${id}/detail` : `/api/v1/runs/${id}/evidence`;
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Run evidence unavailable');
  const value: unknown = await response.json();
  if (!runEvidence(value) || value.run_id !== id ||
      (archiveOnly && value.lab_id !== 'lab-01') || (expectedLab !== undefined && value.lab_id !== expectedLab)) {
    throw new Error('Invalid run evidence');
  }
  return value;
}

export const coverageStates = ['assertions_passed', 'assertion_failed', 'incomplete', 'untested'] as const;
export type CoverageState = typeof coverageStates[number];

export type AssertionReference = {
  run_id: string;
  outcome: AssertionOutcome;
  expected: number;
  actual: number | null;
  finished_at: string | null;
  recorded_at: string;
};

export type ScenarioCoverage = {
  lab_id: string;
  scenario_id: string;
  title: string;
  expected_http_status: number;
  latest_attempt: AssertionReference | null;
  latest_result: AssertionReference | null;
};

export type ControlCoverage = Control & { coverage: CoverageState; scenarios: ScenarioCoverage[] };
export type CoverageView = {
  catalog_schema_version: string;
  catalog_sha256: string;
  matching_reports: number;
  manifest_mismatch_reports: number;
  invalid_reports: number;
  pending_reports: number;
  controls: ControlCoverage[];
};

export const assertionReference = (value: unknown): value is AssertionReference =>
  obj(value) && runId(value.run_id) && outcomeOf(value.outcome) && httpStatus(value.expected) &&
  (value.actual === null || httpStatus(value.actual)) && (value.finished_at === null || timestamp(value.finished_at)) &&
  timestamp(value.recorded_at);

const scenarioCoverage = (value: unknown): value is ScenarioCoverage =>
  obj(value) && fields(value, ['lab_id', 'scenario_id', 'title']) && httpStatus(value.expected_http_status) &&
  (value.latest_attempt === null || assertionReference(value.latest_attempt)) &&
  (value.latest_result === null || (assertionReference(value.latest_result) &&
    (value.latest_result.outcome === 'pass' || value.latest_result.outcome === 'fail')));

export const controlCoverage = (value: unknown): value is ControlCoverage =>
  obj(value) && coverageStates.some(state => state === value.coverage) &&
  Array.isArray(value.scenarios) && value.scenarios.every(scenarioCoverage) && control(value);

const coverageView = (value: unknown): value is CoverageView =>
  obj(value) && value.schema_version === 1 && value.control_effectiveness === 'not_assessed' &&
  typeof value.catalog_schema_version === 'string' && /^\d+\.\d+$/.test(value.catalog_schema_version) &&
  typeof value.catalog_sha256 === 'string' && /^[a-f0-9]{64}$/.test(value.catalog_sha256) &&
  natural(value.matching_reports) && natural(value.manifest_mismatch_reports) &&
  natural(value.invalid_reports) && natural(value.pending_reports) &&
  Array.isArray(value.controls) && value.controls.every(controlCoverage) &&
  new Set(value.controls.map(item => item.id)).size === value.controls.length;

export class CoverageError extends Error {}

export async function getControlCoverage(signal: AbortSignal): Promise<CoverageView> {
  const response = await fetch('/api/v1/controls', { signal, cache: 'no-store' });
  const value: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 503 && obj(value) && value.detail === 'Evidence archive exceeds the coverage scan limits') {
      throw new CoverageError('The local archive exceeds the coverage scan limits.');
    }
    throw new CoverageError('Control coverage is unavailable.');
  }
  if (!coverageView(value)) throw new CoverageError('The control coverage response could not be verified.');
  return value;
}

export type HistoryFilters = {
  lab_id: string;
  outcome: RunOutcome | '';
  from_date: string;
  to_date: string;
};

export type SavedRun = {
  run_id: string;
  lab_id: string;
  outcome: RunOutcome;
  finished_at: string;
  manifest_matches: boolean;
  passed_assertions: number;
  total_assertions: number;
  pinned?: boolean | null;
};

export type EvidencePage = {
  runs: SavedRun[];
  lab_ids: string[];
  matching_reports: number;
  invalid_reports: number;
  pending_reports: number;
  next_cursor: string | null;
};

const savedRun = (value: unknown): value is SavedRun =>
  obj(value) && runId(value.run_id) && typeof value.lab_id === 'string' && runOutcome(value.outcome) &&
  timestamp(value.finished_at) && typeof value.manifest_matches === 'boolean' &&
  natural(value.passed_assertions) && natural(value.total_assertions) && value.passed_assertions <= value.total_assertions &&
  (value.pinned == null || typeof value.pinned === 'boolean');

const evidencePage = (value: unknown): value is EvidencePage =>
  obj(value) && value.schema_version === 1 && strings(value.lab_ids) &&
  Array.isArray(value.runs) && value.runs.every(savedRun) &&
  new Set(value.runs.map(run => run.run_id)).size === value.runs.length &&
  natural(value.matching_reports) && natural(value.invalid_reports) && natural(value.pending_reports) &&
  (value.next_cursor === null || (typeof value.next_cursor === 'string' && value.next_cursor.length <= 96));

export class EvidenceHistoryError extends Error {}

export async function getEvidencePage(filters: HistoryFilters, cursor: string | null, signal: AbortSignal): Promise<EvidencePage> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  if (cursor) params.set('cursor', cursor);
  const response = await fetch(`/api/v1/evidence?${params}`, { signal, cache: 'no-store' });
  const value: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 503 && obj(value) && value.detail === 'Evidence archive exceeds the scan limits') {
      throw new EvidenceHistoryError('The local archive exceeds the evidence scan limits.');
    }
    throw new EvidenceHistoryError('Saved run evidence is unavailable.');
  }
  if (!evidencePage(value)) throw new EvidenceHistoryError('The evidence list could not be verified.');
  return value;
}

export type EvidenceFormat = 'json' | 'markdown';

export async function getEvidenceExport(id: string, format: EvidenceFormat, signal: AbortSignal): Promise<Blob> {
  if (!runId(id)) throw new Error('Invalid run ID');
  const response = await fetch(`/api/v1/evidence/${id}/export?format=${format}`, { signal, cache: 'no-store' });
  const type = format === 'json' ? 'application/json' : 'text/markdown';
  if (!response.ok || response.headers.get('content-type')?.split(';')[0] !== type) {
    throw new Error('Evidence export unavailable');
  }
  return response.blob();
}
