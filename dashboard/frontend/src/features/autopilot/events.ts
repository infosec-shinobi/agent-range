import { useEffect, useState } from 'react';
import { allowedScenario } from './labExecution';

export const assertions = {
  'unregistered-read': 'Unregistered agent read',
  'draft-read': 'Draft agent read',
  'active-read': 'Active agent read',
  'active-delete': 'Active agent delete',
  'suspended-read': 'Suspended agent read',
} as const;

export const eventLabels = {
  accepted: 'Execution accepted',
  manifest_validated: 'Manifest validated',
  provisioning: 'Provisioning started',
  services_ready: 'Services ready',
  authenticated: 'Agent authenticated',
  assertion: 'Security assertion',
  runner_error: 'Runner reported an error',
  cleanup_started: 'Cleanup started',
  cleanup_succeeded: 'Cleanup succeeded',
  cleanup_failed: 'Cleanup failed',
  evidence_saved: 'Runner saved evidence',
  observation_gap: 'Event collection incomplete',
  completed: 'Execution completed',
} as const;

type EventKind = keyof typeof eventLabels;
type Outcome = 'pass' | 'fail' | 'error';
type Observation = { sequence: number; observed_at: string };
export type AssertionEvent = Observation & {
  kind: 'assertion'; scenario: string; outcome: Outcome; expected: number; actual: number | null;
};
export type RunEvent = AssertionEvent
  | (Observation & { kind: 'completed'; outcome: Outcome; recovery_required: boolean })
  | (Observation & { kind: Exclude<EventKind, 'assertion' | 'completed'> });
type Connection = 'connecting' | 'connected' | 'reconnecting' | 'unavailable' | 'invalid' | 'complete';
export type RunEvents = { rows: RunEvent[]; connection: Connection };

const streamLabels: Record<Connection, string> = {
  connecting: 'Connecting to execution events',
  connected: 'Receiving execution events',
  reconnecting: 'Disconnected from execution events. Reconnecting…',
  unavailable: 'Execution events unavailable. Refresh to try replay again.',
  invalid: 'Execution event stream incomplete. Refresh to replay.',
  complete: 'Execution event stream complete',
};

export function streamStatus({ rows, connection }: RunEvents) {
  if (rows.some(row => row.kind === 'observation_gap')) {
    return streamLabels[connection] + '. The runner reported missing observations.';
  }
  return streamLabels[connection];
}

const isOutcome = (value: unknown): value is Outcome => value === 'pass' || value === 'fail' || value === 'error';
const isHttp = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v) && v >= 100 && v <= 599;
const knownKey = <T extends object>(map: T, key: unknown): key is keyof T =>
  typeof key === 'string' && Object.prototype.hasOwnProperty.call(map, key);

export function parseEvent(value: unknown, runId: string, eventId: string, labId: string): RunEvent {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error('Invalid event');
  const row = value as Record<string, unknown>;
  const { sequence, observed_at, kind } = row;
  if (row.schema_version !== 1 || row.operation_id !== runId || row.mode !== 'autopilot' ||
      typeof sequence !== 'number' || !Number.isInteger(sequence) || sequence < 1 ||
      String(sequence) !== eventId || typeof observed_at !== 'string' ||
      !Number.isFinite(Date.parse(observed_at)) || !knownKey(eventLabels, kind)) {
    throw new Error('Invalid event envelope');
  }
  const observation = { sequence, observed_at };
  if (kind === 'assertion') {
    const { scenario, outcome, expected, actual } = row;
    if (!allowedScenario(labId, scenario) || !isOutcome(outcome) || !isHttp(expected) ||
        (actual !== null && !isHttp(actual))) throw new Error('Invalid assertion event');
    return { ...observation, kind, scenario, outcome, expected, actual };
  }
  if (kind === 'completed') {
    const { outcome, recovery_required } = row;
    if (!isOutcome(outcome) || typeof recovery_required !== 'boolean') throw new Error('Invalid completion event');
    return { ...observation, kind, outcome, recovery_required };
  }
  return { ...observation, kind };
}

export function useRunEvents(runId: string, attempt: number, labId = 'lab-01'): RunEvents {
  const [rows, setRows] = useState<RunEvent[]>([]);
  const [connection, setConnection] = useState<Connection>('connecting');
  useEffect(() => {
    let active = true;
    let cursor = 0;
    setRows([]);
    setConnection('connecting');
    const source = new EventSource('/api/v1/runs/' + encodeURIComponent(runId) + '/events');
    source.onopen = () => { if (active) setConnection('connected'); };
    source.onerror = () => {
      if (active) setConnection(source.readyState === EventSource.CLOSED ? 'unavailable' : 'reconnecting');
    };
    source.onmessage = event => {
      if (!active) return;
      try {
        const row = parseEvent(JSON.parse(event.data), runId, event.lastEventId, labId);
        if (row.sequence <= cursor) return;
        // The journal bounds the total to 128 runner events, accepted, a gap, and completion.
        if (row.sequence !== cursor + 1 || row.sequence > 131) throw new Error('Event sequence gap');
        cursor = row.sequence;
        setRows(previous => [...previous, row]);
        if (row.kind === 'completed') {
          active = false;
          source.close();
          setConnection('complete');
        }
      } catch {
        active = false;
        source.close();
        setConnection('invalid');
      }
    };
    return () => { active = false; source.close(); };
  }, [runId, attempt, labId]);
  return { rows, connection };
}
