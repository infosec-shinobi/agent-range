import {
  assertionReference, controlCoverage, CoverageError,
  type AssertionReference, type ControlCoverage, type ScenarioCoverage, type RunOutcome,
} from './api.ts';
import { historicalLabs, isLab, isRunId, metadata, getHistoricalDetail,
  type HistoricalLab, type Metadata, type HistoricalDetail } from './multiLabApi.ts';

export type ScopedReference = AssertionReference & Metadata & {
  lab_id: HistoricalLab; manifest_sha256: string; run_outcome: RunOutcome;
};
export type ScopedScenario = Omit<ScenarioCoverage, 'lab_id' | 'latest_attempt' | 'latest_result'> & {
  lab_id: HistoricalLab; source_unresolved: boolean;
  latest_attempt: ScopedReference | null; latest_result: ScopedReference | null;
};
export type ScopedControl = Omit<ControlCoverage, 'scenarios'> & { scenarios: ScopedScenario[] };
export type CoverageSource = {
  lab_id: HistoricalLab; manifest_sha256: string; scenario_count: number;
  matching_reports: number; manifest_mismatch_reports: number; invalid_reports: number; pending_reports: number;
};
export type ScopedCoverage = {
  catalog_schema_version: string; catalog_sha256: string; sources: CoverageSource[]; controls: ScopedControl[];
};
type Obj = Record<string, unknown>;
const obj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const count = (v: unknown) => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const digest = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
function source(v: unknown): v is CoverageSource {
  return obj(v) && isLab(v.lab_id) && digest(v.manifest_sha256) && count(v.scenario_count) &&
    ['matching_reports','manifest_mismatch_reports','invalid_reports','pending_reports'].every(k => count(v[k])) &&
    (v.lab_id === 'lab-01' || v.manifest_mismatch_reports === 0);
}
function scopedRef(v: unknown, src: CoverageSource, expected: number): v is ScopedReference {
  if (!obj(v)) return false;
  const raw: Obj = v;
  return assertionReference(v) && isRunId(v.run_id) &&
    raw.lab_id === src.lab_id && raw.manifest_sha256 === src.manifest_sha256 && v.expected === expected &&
    (raw.run_outcome === 'pass' || raw.run_outcome === 'fail' || raw.run_outcome === 'error') && metadata(raw, src.lab_id) &&
    (v.outcome !== 'pass' || v.actual === v.expected) &&
    (!['pass','fail'].includes(v.outcome) || (v.finished_at !== null && v.actual !== null));
}
function scopedRow(v: unknown, sources: Map<HistoricalLab, CoverageSource>): v is ScopedControl {
  if (!obj(v) || !controlCoverage(v)) return false;
  const keys = new Set<string>();
  for (const s of v.scenarios) {
    if (!isLab(s.lab_id)) return false;
    const src = sources.get(s.lab_id);
    if (!src || !obj(s)) return false;
    const key = s.lab_id + '/' + s.scenario_id;
    if (keys.has(key)) return false;
    keys.add(key);
    if (!('source_unresolved' in s) || s.source_unresolved !== Boolean(src.invalid_reports || src.pending_reports) ||
        (s.latest_attempt !== null && !scopedRef(s.latest_attempt, src, s.expected_http_status)) ||
        (s.latest_result !== null && !scopedRef(s.latest_result, src, s.expected_http_status)) ||
        (s.latest_result !== null && s.latest_attempt === null)) return false;
    if (s.latest_attempt && ['pass', 'fail'].includes(s.latest_attempt.outcome) &&
        JSON.stringify(s.latest_attempt) !== JSON.stringify(s.latest_result)) return false;
  }
  const tests = v.scenarios as ScopedScenario[];
  const outcomes = tests.map(s => s.latest_attempt?.outcome);
  const uncertain = tests.some(s => s.source_unresolved);
  const state = outcomes.includes('fail') ? 'assertion_failed' :
    tests.length && !uncertain && outcomes.every(o => o === 'pass') ? 'assertions_passed' :
    uncertain || outcomes.some(o => o !== undefined) ? 'incomplete' : 'untested';
  return v.coverage === state;
}
function valid(v: unknown, selected: HistoricalLab | ''): v is ScopedCoverage {
  if (!obj(v) || v.schema_version !== 1 || v.control_effectiveness !== 'not_assessed' ||
      typeof v.catalog_schema_version !== 'string' || !/^\d+\.\d+$/.test(v.catalog_schema_version) ||
      !digest(v.catalog_sha256) || !Array.isArray(v.sources) || !v.sources.every(source) ||
      !Array.isArray(v.controls)) return false;
  const labs = selected ? [selected] : historicalLabs;
  const sources = new Map(v.sources.map(s => [s.lab_id, s]));
  if (v.sources.length !== labs.length || !labs.every(lab => sources.has(lab))) return false;
  if (!v.controls.every(c => scopedRow(c, sources)) ||
      new Set(v.controls.map(c => c.id)).size !== v.controls.length) return false;
  // Count unique composite scenarios, not every control mapping.
  const scenarios = new Map<string, string>();
  for (const c of v.controls) for (const s of c.scenarios) {
    const key = s.lab_id + '/' + s.scenario_id;
    const state = JSON.stringify(s);
    if (scenarios.has(key) && scenarios.get(key) !== state) return false;
    scenarios.set(key, state);
  }
  return labs.every(lab => [...scenarios.keys()].filter(k => k.startsWith(lab + '/')).length === sources.get(lab)?.scenario_count);
}

export async function getScopedCoverage(lab: HistoricalLab | '', signal: AbortSignal): Promise<ScopedCoverage> {
  if (lab && !isLab(lab)) throw new CoverageError('Invalid lab scope.');
  const response = await fetch('/api/v1/controls/multi-lab' + (lab ? '?lab_id=' + lab : ''), { signal, cache: 'no-store' });
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 503 && obj(data) && data.detail === 'Multi-lab evidence exceeds the coverage scan limits') {
      throw new CoverageError('Coverage scan exceeds its bounds. Select one lab, or use the separate legacy scorecard.');
    }
    throw new CoverageError('Multi-lab control coverage is unavailable.');
  }
  if (!valid(data, lab)) throw new CoverageError('The coverage response could not be verified.');
  return data;
}

export async function getScopedAssertionEvidence(ref: ScopedReference, scenarioId: string, signal: AbortSignal): Promise<HistoricalDetail> {
  const result = await getHistoricalDetail({ lab_id: ref.lab_id, run_id: ref.run_id }, signal);
  const view = result.evidence;
  const assertion = view.scenarios.find(s => s.scenario === scenarioId);
  if (!view.manifest_matches || view.manifest_sha256 !== ref.manifest_sha256 ||
      view.outcome !== ref.run_outcome || view.finished_at !== ref.recorded_at ||
      result.validation_scope !== ref.validation_scope || result.recorded_mode !== ref.recorded_mode ||
      result.guided !== ref.guided || !assertion || assertion.outcome !== ref.outcome ||
      assertion.expected !== ref.expected || assertion.actual !== ref.actual ||
      (assertion.finished_at ?? null) !== ref.finished_at) {
    throw new CoverageError('The saved assertion no longer matches the coverage reference. Refresh coverage.');
  }
  return result;
}
