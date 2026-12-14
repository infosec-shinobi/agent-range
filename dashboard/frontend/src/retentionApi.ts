import type { RunOutcome } from './api';

export type RetentionPolicy = {
  enabled: boolean;
  max_saved_runs: number | null;
  max_age_days: number | null;
  preserve_failed_runs: boolean;
  preserve_pinned_runs: boolean;
};

export type SettingsSnapshot = {
  revision: number;
  schema_version: 1;
  evidence_retention: RetentionPolicy;
};

export const reasonLabels = { over_count: 'Over run target', past_age: 'Past age limit' } as const;
export const protectionLabels = {
  pinned: 'Pinned',
  failed_or_errored: 'Failed or errored',
  latest_dashboard_run: 'Latest dashboard run',
  cleanup_unconfirmed: 'Runner cleanup unconfirmed',
  linked: 'Linked report',
} as const;

export type PlannedRun = {
  run_id: string;
  finished_at: string;
  outcome: RunOutcome;
  size_bytes: number;
  reasons: (keyof typeof reasonLabels)[];
  protections: (keyof typeof protectionLabels)[];
};

export type RetentionPreview = {
  settings_revision: number;
  automatic_active: boolean;
  blocked: boolean;
  saved_reports: number;
  saved_bytes: number;
  invalid_reports: number;
  pending_reports: number;
  pinned_run_ids: string[];
  candidates: PlannedRun[];
  protected: PlannedRun[];
  preview_token: string | null;
};

export type CleanupResult = {
  operation_id: string;
  removed_run_ids: string[];
  failed_run_ids: string[];
  audit_incomplete: boolean;
};

type PinView = { run_id: string; pinned: boolean };
type RecordValue = Record<string, unknown>;

const record = (value: unknown): value is RecordValue => typeof value === 'object' && value !== null && !Array.isArray(value);
const whole = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
const limit = (value: unknown) => value === null || (whole(value) && value > 0);
const runId = (value: unknown): value is string => typeof value === 'string' && /^[0-9a-f]{32}$/.test(value);
const runIds = (value: unknown): value is string[] => Array.isArray(value) && value.every(runId);
const token = (value: unknown): value is string => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
const bool = (value: unknown) => typeof value === 'boolean';
const isPolicy = (value: unknown): value is RetentionPolicy =>
  record(value) && bool(value.enabled) && limit(value.max_saved_runs) && limit(value.max_age_days) &&
  bool(value.preserve_failed_runs) && bool(value.preserve_pinned_runs);
const isSnapshot = (value: unknown): value is SettingsSnapshot =>
  record(value) && value.schema_version === 1 && whole(value.revision) && isPolicy(value.evidence_retention);
const isRun = (value: unknown): value is PlannedRun =>
  record(value) && runId(value.run_id) && typeof value.finished_at === 'string' &&
  Number.isFinite(Date.parse(value.finished_at)) && whole(value.size_bytes) &&
  (value.outcome === 'pass' || value.outcome === 'fail' || value.outcome === 'error') &&
  Array.isArray(value.reasons) && value.reasons.length > 0 &&
  value.reasons.every(reason => typeof reason === 'string' && Object.hasOwn(reasonLabels, reason)) &&
  Array.isArray(value.protections) && value.protections.every(protection => typeof protection === 'string' && Object.hasOwn(protectionLabels, protection));
const isPreview = (value: unknown): value is RetentionPreview =>
  record(value) && whole(value.settings_revision) && bool(value.automatic_active) && bool(value.blocked) &&
  whole(value.saved_reports) && whole(value.saved_bytes) && whole(value.invalid_reports) && whole(value.pending_reports) &&
  runIds(value.pinned_run_ids) && Array.isArray(value.candidates) && value.candidates.every(isRun) &&
  value.candidates.every(run => run.protections.length === 0) &&
  Array.isArray(value.protected) && value.protected.every(isRun) &&
  new Set([...value.candidates, ...value.protected].map(run => run.run_id)).size === value.candidates.length + value.protected.length &&
  (value.blocked ? value.preview_token === null : token(value.preview_token));
const isResult = (value: unknown): value is CleanupResult =>
  record(value) && runId(value.operation_id) && runIds(value.removed_run_ids) &&
  runIds(value.failed_run_ids) && bool(value.audit_incomplete);
const isPin = (value: unknown): value is PinView => record(value) && runId(value.run_id) && bool(value.pinned);

export class RetentionRequestError extends Error {
  constructor(readonly kind: 'conflict' | 'limit' | 'unavailable') {
    super(kind);
  }
}

async function request<T>(path: string, valid: (value: unknown) => value is T, signal: AbortSignal,
                          mutation?: { method: 'PUT' | 'POST'; action: string; body: object }): Promise<T> {
  const response = await fetch(path, {
    signal,
    cache: 'no-store',
    ...(mutation && {
      method: mutation.method,
      headers: { 'Content-Type': 'application/json', 'X-EAS-Action': mutation.action },
      body: JSON.stringify(mutation.body),
    }),
  });
  if (response.status === 409) throw new RetentionRequestError('conflict');
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 503 && record(body) && body.detail === 'Evidence retention scan exceeds the archive limits') {
    throw new RetentionRequestError('limit');
  }
  if (!response.ok || !valid(body)) throw new RetentionRequestError('unavailable');
  return body;
}

const settings = '/api/v1/settings';
const retention = '/api/v1/retention';

export function samePolicy(a: RetentionPolicy, b: RetentionPolicy) {
  return a.enabled === b.enabled && a.max_saved_runs === b.max_saved_runs && a.max_age_days === b.max_age_days &&
    a.preserve_failed_runs === b.preserve_failed_runs && a.preserve_pinned_runs === b.preserve_pinned_runs;
}

export const getSettings = (signal: AbortSignal) => request(settings, isSnapshot, signal);
export const getRetentionPreview = (signal: AbortSignal) => request(retention + '/preview', isPreview, signal);

export async function saveRetentionPolicy(snapshot: SettingsSnapshot, policy: RetentionPolicy, signal: AbortSignal) {
  const updated = await request(settings, isSnapshot, signal, {
    method: 'PUT', action: 'configure-settings',
    body: { expected_revision: snapshot.revision, evidence_retention: policy },
  });
  const revision = snapshot.revision + (samePolicy(snapshot.evidence_retention, policy) ? 0 : 1);
  if (updated.revision !== revision || !samePolicy(updated.evidence_retention, policy)) {
    throw new RetentionRequestError('unavailable');
  }
  return updated;
}

export async function activateRetention(reviewed: RetentionPreview, signal: AbortSignal) {
  const result = await request(retention + '/activate', isPreview, signal, {
    method: 'POST', action: 'activate-retention', body: { preview_token: reviewed.preview_token },
  });
  if (!result.automatic_active || result.settings_revision !== reviewed.settings_revision ||
      result.preview_token !== reviewed.preview_token) throw new RetentionRequestError('unavailable');
  return result;
}

export async function cleanUpEvidence(reviewed: RetentionPreview, signal: AbortSignal) {
  const result = await request(retention + '/cleanup', isResult, signal, {
    method: 'POST', action: 'cleanup-evidence', body: { preview_token: reviewed.preview_token },
  });
  const expected = new Set(reviewed.candidates.map(run => run.run_id));
  const actual = [...result.removed_run_ids, ...result.failed_run_ids];
  if (actual.some(id => !expected.has(id)) || new Set(actual).size !== actual.length ||
      (!result.audit_incomplete && actual.length !== expected.size)) throw new RetentionRequestError('unavailable');
  return result;
}

export async function pinEvidence(id: string, pinned: boolean, signal: AbortSignal) {
  if (!runId(id)) throw new RetentionRequestError('unavailable');
  const result = await request(`${retention}/pins/${id}`, isPin, signal, {
    method: 'PUT', action: 'pin-evidence', body: { pinned },
  });
  if (result.run_id !== id || result.pinned !== pinned) throw new RetentionRequestError('unavailable');
}
