import type { RunEvidence } from '../../api';
import { lab01 } from '../topology/lab01';
import type { TopologyOverlay } from '../topology/model';
import { assertions, eventLabels, type AssertionEvent, type RunEvents } from './events';

export const serviceTopology = {
  ...lab01,
  id: 'autopilot-lab01',
  title: 'Service observations',
  description: 'Highlights show service checks recorded by Autopilot. Lines show logical connections.',
  flows: [],
};

const checkpointGroups = [
  { title: 'Validate', kinds: ['accepted', 'manifest_validated'] },
  { title: 'Provision', kinds: ['provisioning', 'services_ready'] },
  { title: 'Authenticate', kinds: ['authenticated'] },
  { title: 'Run assertions', kinds: ['assertion'] },
  { title: 'Clean up', kinds: ['cleanup_started', 'cleanup_succeeded', 'cleanup_failed'] },
  { title: 'Save evidence', kinds: ['evidence_saved'] },
] as const;

export function projectProgress(events: RunEvents, finished: boolean, evidence: RunEvidence | null) {
  const { rows, connection } = events;
  const incomplete = ['reconnecting', 'unavailable', 'invalid'].includes(connection) ||
    rows.some(row => row.kind === 'observation_gap');
  const missing = finished || connection === 'complete' || incomplete ? 'Unknown' : 'Awaiting event';
  const observed = new Map<string, AssertionEvent>();
  for (const row of rows) {
    if (row.kind === 'assertion') observed.set(row.scenario, row);
  }
  const newestFirst = [...rows].reverse();
  const checkpoints = checkpointGroups.map(({ title, kinds }) => {
    const last = newestFirst.find(row => kinds.some(kind => row.kind === kind));
    return {
      title,
      label: last?.kind === 'assertion' ? `${observed.size} of ${Object.keys(assertions).length} reported`
        : last ? eventLabels[last.kind] : missing,
      state: last?.kind === 'cleanup_failed' ? 'error' : last ? 'observed' : 'unknown',
    };
  });
  const saved = new Map(evidence?.scenarios.map(result => [result.scenario, result]));
  const results = Object.entries(assertions).map(([id, title]) => {
    const result = evidence ? saved.get(id) : observed.get(id);
    return { id, title, outcome: result?.outcome, expected: result?.expected, actual: result?.actual };
  });

  const servicesReady = rows.some(row => row.kind === 'services_ready');
  const authenticated = rows.some(row => row.kind === 'authenticated');
  const gatewayResponse = [...observed.values()].some(row => row.actual !== null);
  const overlay: TopologyOverlay = {
    summary: 'Highlights describe checks at the time of the event.',
    nodes: {
      ...(servicesReady && { registry: { status: 'observed', label: 'Health check passed' } }),
      ...(authenticated && { idp: { status: 'observed', label: 'Token acquired' } }),
      ...(gatewayResponse ? { gateway: { status: 'observed', label: 'HTTP response recorded' } }
        : servicesReady ? { gateway: { status: 'observed', label: 'Health check passed' } } : {}),
    },
    edges: {},
  };

  return { checkpoints, results, missing, overlay };
}
