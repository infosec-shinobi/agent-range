import type { ServiceObservation } from '../../api';
import type { Node, TopologyDefinition } from '../topology/model';

type Component = {
  id: string;
  title: string;
  role: string;
  profile: string;
  source: string;
  description: string;
  probe: string | null;
  nativeUi?: { label: string; href: string };
  inventory: 'service' | 'helper';
};

// Repository-owned reference catalog, not runtime discovery or a Free Lab deployment plan.
// Only reviewed, constant localhost destinations may become links.
export const components: readonly Component[] = [
  { id: 'gateway', title: 'Tool gateway', role: 'Policy enforcement', profile: 'Base', source: 'compose.yaml', description: 'Checks token identity, agent lifecycle and policy before performing the synthetic protected operation.', probe: 'http://127.0.0.1:8001/health', inventory: 'service' },
  { id: 'keycloak', title: 'Keycloak', role: 'Identity provider', profile: 'Base', source: 'compose.yaml', description: 'Issues Lab 01 credentials and publishes the signing keys used by the gateway.', probe: 'http://127.0.0.1:8081/realms/agent-lab/.well-known/openid-configuration', nativeUi: { label: 'Open Keycloak console', href: 'http://127.0.0.1:8081/admin/' }, inventory: 'service' },
  { id: 'registry', title: 'Agent registry', role: 'Lifecycle management', profile: 'Base', source: 'compose.yaml', description: 'Maintains agent registration and lifecycle state.', probe: 'http://127.0.0.1:8000/health', inventory: 'service' },
  { id: 'opa', title: 'OPA', role: 'Policy decision point', profile: 'Base', source: 'compose.yaml', description: 'Evaluates the bundled authorization policies over the internal Compose network.', probe: null, inventory: 'service' },
  { id: 'openbao', title: 'OpenBao', role: 'Credential management', profile: 'Optional secrets', source: 'compose.secrets.yaml', description: 'Development-only secrets service. The disposable Lab 03 run uses a separate dynamically assigned loopback port.', probe: 'http://127.0.0.1:8200/v1/sys/health', nativeUi: { label: 'Open OpenBao UI', href: 'http://127.0.0.1:8200/ui/' }, inventory: 'service' },
  { id: 'spire-server', title: 'SPIRE server', role: 'Workload identity authority', profile: 'Optional identity', source: 'compose.identity.yaml', description: 'Maintains the local workload identity trust domain and attests enrolled nodes.', probe: null, inventory: 'service' },
  { id: 'spire-agent', title: 'SPIRE agent', role: 'Workload attestation', profile: 'Optional identity', source: 'compose.identity.yaml', description: 'Uses bootstrap credentials to enroll with the server and exposes a local Workload API socket.', probe: null, inventory: 'service' },
  { id: 'spire-bootstrap', title: 'SPIRE bootstrap', role: 'One-shot setup', profile: 'Optional identity', source: 'compose.identity.yaml', description: 'Prepares enrollment through private volumes and the Server API socket. No network attachment; not a long-running health target.', probe: null, inventory: 'helper' },
];

const layout: Record<string, Pick<Node, 'x' | 'y' | 'width' | 'height' | 'containerId'>> = {
  gateway: { x: 40, y: 100, width: 200, height: 62, containerId: 'default' },
  keycloak: { x: 310, y: 55, width: 200, height: 62, containerId: 'default' },
  registry: { x: 310, y: 150, width: 200, height: 62, containerId: 'default' },
  opa: { x: 310, y: 245, width: 200, height: 62, containerId: 'default' },
  openbao: { x: 40, y: 245, width: 200, height: 62, containerId: 'default' },
  'spire-server': { x: 625, y: 55, width: 200, height: 62, containerId: 'identity' },
  'spire-agent': { x: 625, y: 150, width: 200, height: 62, containerId: 'identity' },
  'spire-bootstrap': { x: 625, y: 330, width: 200, height: 62, containerId: 'no-network' },
};

export const componentTopology: TopologyDefinition = {
  id: 'component-catalog',
  title: 'Component dependencies',
  description: 'Declared service dependencies and network boundaries for the repository Compose files when combined. Optional profiles may be absent; arrows describe dependencies, not observed traffic.',
  containers: [
    { id: 'default', x: 15, y: 15, width: 520, height: 315, title: 'Default Compose network · base / optional secrets' },
    { id: 'identity', x: 600, y: 15, width: 250, height: 225, title: 'Identity · internal network' },
    { id: 'no-network', x: 600, y: 290, width: 250, height: 125, title: 'No network · setup helper' },
  ],
  nodes: components.map(component => ({
    id: component.id, title: component.title, subtitle: component.role,
    description: component.description, ...layout[component.id],
    metadata: { Profile: component.profile, Definition: component.source },
  })),
  edges: [
    { id: 'gateway-keycloak', source: 'gateway', target: 'keycloak', type: 'dependency', points: [[240, 115], [275, 115], [275, 86], [310, 86]] },
    { id: 'gateway-registry', source: 'gateway', target: 'registry', type: 'dependency', points: [[240, 132], [285, 132], [285, 181], [310, 181]] },
    { id: 'gateway-opa', source: 'gateway', target: 'opa', type: 'dependency', points: [[240, 150], [265, 150], [265, 276], [310, 276]] },
    { id: 'agent-server', source: 'spire-agent', target: 'spire-server', type: 'dependency', points: [[725, 150], [725, 117]] },
    { id: 'agent-bootstrap', source: 'spire-agent', target: 'spire-bootstrap', type: 'dependency', points: [[825, 181], [835, 181], [835, 360], [825, 360]] },
    { id: 'bootstrap-server', source: 'spire-bootstrap', target: 'spire-server', type: 'dependency', points: [[625, 360], [575, 360], [575, 86], [625, 86]] },
  ],
  flows: [],
};

export const FRESH_MS = 30_000;
const FUTURE_TOLERANCE_MS = 5_000;
export type HealthState = 'available' | 'unavailable' | 'unknown' | 'stale' | 'not-applicable';
type Sample = { observation: ServiceObservation; ageAtReceipt: number; receivedAt: number };
export type Samples = ReadonlyMap<string, Sample>;
export type ComponentHealth = { state: HealthState; sample?: ServiceObservation; reason: string };

// Ignore unknown IDs, ambiguous duplicates, wrong probe identities and implausible timestamps.
// Capture the initial age once; an elapsed clock cannot revive an expired sample.
export function acceptSamples(rows: ServiceObservation[], wallTime: number, elapsedTime: number, previous: Samples = new Map()): Samples {
  const samples = new Map<string, Sample>();
  for (const component of components) {
    if (component.inventory !== 'service') continue;
    const matches = rows.filter(row => row.id === component.id);
    if (matches.length !== 1) continue;
    const row = matches[0];
    const age = wallTime - Date.parse(row.checked_at);
    if (row.endpoint !== component.probe || !Number.isFinite(age) || age < -FUTURE_TOLERANCE_MS ||
        (component.probe === null && row.status !== 'unknown')) continue;
    const prior = previous.get(component.id);
    if (prior && Date.parse(prior.observation.checked_at) >= Date.parse(row.checked_at)) {
      samples.set(component.id, prior);
      continue;
    }
    samples.set(component.id, { observation: row, ageAtReceipt: Math.max(0, age), receivedAt: elapsedTime });
  }
  return samples;
}

export function healthFor(component: Component, samples: Samples, elapsedTime: number): ComponentHealth {
  if (component.inventory === 'helper') return { state: 'not-applicable', reason: 'One-shot setup helper; no independent health probe.' };
  const accepted = samples.get(component.id);
  if (!accepted) return { state: 'unknown', reason: component.probe ? 'No usable host observation.' : 'Internal adapter pending (H02).' };
  const { observation, ageAtReceipt, receivedAt } = accepted;
  if (ageAtReceipt + Math.max(0, elapsedTime - receivedAt) >= FRESH_MS) {
    return { state: 'stale', sample: observation, reason: 'Previous observation expired. Refresh to check again.' };
  }
  return { state: observation.status, sample: observation, reason: observation.reason };
}

export function approvedUi(component: Component, health: ComponentHealth) {
  // Never read a navigation destination from the observation response.
  return health.state === 'available' ? components.find(item => item.id === component.id)?.nativeUi : undefined;
}

export const healthLabels: Record<HealthState, string> = {
  available: 'Available', unavailable: 'Unavailable', unknown: 'Unknown', stale: 'Stale', 'not-applicable': 'Not applicable',
};
export const healthTones: Record<HealthState, Node['tone']> = {
  available: 'positive', unavailable: 'negative', unknown: 'muted', stale: 'warning', 'not-applicable': 'muted',
};
