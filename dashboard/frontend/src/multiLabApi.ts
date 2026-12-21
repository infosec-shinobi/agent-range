import { runEvidence, type EvidenceFormat, type RunEvidence, type RunOutcome } from './api.ts';

export const historicalLabs = ['lab-01', 'lab-05', 'lab-06', 'lab-07', 'lab-08', 'lab-09', 'lab-10'] as const;
export type HistoricalLab = typeof historicalLabs[number];
export type RunIdentity = { lab_id: HistoricalLab; run_id: string };
export type HistoryFilter = { lab_id: HistoricalLab | ''; outcome: RunOutcome | '' };
type Scope = 'legacy_http_report' | 'native_report_pair';
type Mode = 'not_recorded' | 'scripted_reviewer' | 'guided_terminal_reviewer' | 'automated' |
  'guided' | 'native' | 'native_with_collector_mirror';
export type Metadata = { validation_scope: Scope; recorded_mode: Mode; guided: boolean | null };
export type HistoricalRun = RunIdentity & Metadata & {
  finished_at: string; outcome: RunOutcome; manifest_matches: boolean;
  passed_assertions: number; total_assertions: number;
};
export type LabCounts = { lab_id: HistoricalLab; valid_reports: number; invalid_reports: number; pending_reports: number };
export type HistoryPage = { schema_version: 1; lab_ids: HistoricalLab[]; counts: LabCounts[];
  runs: HistoricalRun[]; matching_reports: number; next_cursor: string | null };
export type HistoricalDetail = Metadata & { schema_version: 1; evidence: RunEvidence };
const prefix = '/api/v1/evidence/multi-lab';
type Obj = Record<string, unknown>;
const obj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const natural = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const date = (v: unknown): v is string => typeof v === 'string' && Number.isFinite(Date.parse(v));
export const isLab = (v: unknown): v is HistoricalLab => historicalLabs.some(lab => lab === v);
export const isRunId = (v: unknown): v is string =>
  typeof v === 'string' && /^[a-f0-9]{32}$/.test(v) && v !== '0'.repeat(32);
export const runKey = (identity: RunIdentity) => identity.lab_id + '/' + identity.run_id;
const outcome = (v: unknown): v is RunOutcome => v === 'pass' || v === 'fail' || v === 'error';

export function metadata(v: Obj, lab: HistoricalLab): boolean {
  if (v.validation_scope !== (lab === 'lab-01' ? 'legacy_http_report' : 'native_report_pair')) return false;
  const mode = v.recorded_mode;
  if (lab === 'lab-01' || lab === 'lab-05') return mode === 'not_recorded' && v.guided === null;
  if (lab === 'lab-06') return (mode === 'scripted_reviewer' && v.guided === false) ||
    (mode === 'guided_terminal_reviewer' && v.guided === true);
  if (lab === 'lab-08') return (mode === 'native' || mode === 'native_with_collector_mirror') && typeof v.guided === 'boolean';
  return (mode === 'automated' && v.guided === false) || (mode === 'guided' && v.guided === true);
}
const summary = (v: unknown): v is HistoricalRun => obj(v) && isLab(v.lab_id) && isRunId(v.run_id) &&
  date(v.finished_at) && outcome(v.outcome) && typeof v.manifest_matches === 'boolean' &&
  (v.lab_id === 'lab-01' || v.manifest_matches) && natural(v.passed_assertions) &&
  natural(v.total_assertions) && v.passed_assertions <= v.total_assertions && metadata(v, v.lab_id);
const count = (v: unknown): v is LabCounts => obj(v) && isLab(v.lab_id) &&
  natural(v.valid_reports) && natural(v.invalid_reports) && natural(v.pending_reports);
function pageValid(v: unknown, filter: HistoryFilter): v is HistoryPage {
  if (!obj(v) || v.schema_version !== 1 || !Array.isArray(v.lab_ids) ||
      v.lab_ids.length !== historicalLabs.length || !historicalLabs.every(lab => v.lab_ids instanceof Array && v.lab_ids.includes(lab)) ||
      !Array.isArray(v.counts) || !v.counts.every(count) || !Array.isArray(v.runs) ||
      v.runs.length > 20 || !v.runs.every(summary) || !natural(v.matching_reports) ||
      !(v.next_cursor === null || (typeof v.next_cursor === 'string' && v.next_cursor.length > 0 && v.next_cursor.length <= 112))) return false;
  const selected = filter.lab_id ? [filter.lab_id] : historicalLabs;
  const counts = v.counts, rows = v.runs;
  return counts.length === selected.length && selected.every(lab => counts.some(c => c.lab_id === lab)) &&
    rows.every(r => selected.includes(r.lab_id) && (!filter.outcome || r.outcome === filter.outcome)) &&
    new Set(rows.map(runKey)).size === rows.length && v.matching_reports >= rows.length &&
    v.matching_reports <= counts.reduce((total, c) => total + c.valid_reports, 0);
}

function pathFor(identity: RunIdentity): string {
  if (!isLab(identity.lab_id) || !isRunId(identity.run_id)) throw new Error('Enter a supported lab and a valid run ID.');
  return prefix + '/' + runKey(identity);
}

async function read(path: string, signal: AbortSignal): Promise<Response> {
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (response.ok) return response;
  const error: unknown = await response.json().catch(() => null);
  if (response.status === 503 && obj(error) && error.detail === 'Multi-lab evidence exceeds the scan limits') {
    throw new Error('History exceeds the scan limits. Select one lab or look up an exact run.');
  }
  if (response.status === 404) throw new Error('Saved run not found.');
  if (response.status === 409) throw new Error('Run completion is not confirmed. Try again after execution or recovery.');
  if (response.status === 422) throw new Error('Saved evidence is invalid, incomplete, or no longer matches the native manifest.');
  throw new Error('Multi-lab evidence is unavailable. Try again.');
}

export async function getMultiLabPage(filter: HistoryFilter, cursor: string | null, signal: AbortSignal): Promise<HistoryPage> {
  if ((filter.lab_id && !isLab(filter.lab_id)) || (filter.outcome && !outcome(filter.outcome))) {
    throw new Error('Invalid history filter.');
  }
  const params = new URLSearchParams({ limit: '20' });
  if (filter.lab_id) params.set('lab_id', filter.lab_id);
  if (filter.outcome) params.set('outcome', filter.outcome);
  if (cursor) params.set('cursor', cursor);
  const value: unknown = await (await read(prefix + '?' + params, signal)).json();
  if (!pageValid(value, filter)) throw new Error('The history response could not be verified.');
  return value;
}

export async function getHistoricalDetail(identity: RunIdentity, signal: AbortSignal): Promise<HistoricalDetail> {
  const value: unknown = await (await read(pathFor(identity), signal)).json();
  if (!obj(value) || value.schema_version !== 1 || !metadata(value, identity.lab_id) ||
      !runEvidence(value.evidence) || value.evidence.lab_id !== identity.lab_id ||
      value.evidence.run_id !== identity.run_id ||
      (identity.lab_id !== 'lab-01' && !value.evidence.manifest_matches)) {
    throw new Error('The evidence identity or validation scope could not be verified.');
  }
  return value as HistoricalDetail;
}

export function historicalTraceId(identity: RunIdentity, detail: HistoricalDetail): string | null {
  return identity.lab_id === 'lab-08' && isRunId(identity.run_id) && detail.validation_scope === 'native_report_pair' &&
    detail.evidence.lab_id === identity.lab_id && detail.evidence.run_id === identity.run_id &&
    detail.evidence.manifest_matches ? identity.run_id : null;
}

export async function getHistoricalExport(identity: RunIdentity, format: EvidenceFormat, signal: AbortSignal): Promise<Blob> {
  if (format !== 'json' && format !== 'markdown') throw new Error('Unsupported export format.');
  const response = await read(pathFor(identity) + '/export?format=' + format, signal);
  const type = format === 'json' ? 'application/json' : 'text/markdown';
  if (response.headers.get('content-type')?.split(';')[0] !== type) throw new Error('Unexpected export format.');
  return response.blob();
}
