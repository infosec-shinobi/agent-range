import type { Environment, Observation, Plan, Service } from './api';
import type { Node } from '../topology/model';

export const declaredNetworks = ['control', 'workload', 'experiment'] as const;
export type DeclaredNetwork = typeof declaredNetworks[number];
export type Network = DeclaredNetwork | 'ingress';

// Review the server's resolved plan as a graph. This is a display integrity check;
// the host remains the authority for dependency resolution and port allocation.
export function planIssues(plan: Plan): string[] {
  const issues: string[] = [];
  const ids = plan.services.map(service => service.id);
  const byId = new Map(plan.services.map(service => [service.id, service]));
  const selected = new Set(plan.requested_service_ids);
  if (!ids.length || ids.length > 32 || byId.size !== ids.length) issues.push('Invalid or duplicate services.');
  if (!selected.size || selected.size !== plan.requested_service_ids.length) issues.push('Invalid or duplicate selections.');
  for (const id of selected) {
    if (byId.get(id)?.status !== 'preview') issues.push('Selection not available: ' + id);
  }
  const active = new Set<string>(), visited = new Set<string>();
  function visit(id: string) {
    if (active.has(id)) { issues.push('Dependency cycle: ' + id); return; }
    if (visited.has(id)) return;
    const service = byId.get(id);
    if (!service) { issues.push('Missing dependency: ' + id); return; }
    active.add(id);
    service.requires.forEach(visit);
    active.delete(id);
    visited.add(id);
  }
  // Check every component, even an unexpected disconnected one.
  selected.forEach(visit);
  if (ids.some(id => !visited.has(id))) issues.push('Unexpected service outside the dependency closure.');
  ids.forEach(visit);
  const endpoints = new Set<string>(), volumes = new Set<string>();
  for (const service of plan.services) {
    if (service.status === 'pending') issues.push('Pending adapter: ' + service.id);
    if (!service.networks.length || service.networks.some(network => !declaredNetworks.some(name => name === network)) ||
        [service.networks, service.requires, service.conflicts].some(items => new Set(items).size !== items.length)) {
      issues.push('Invalid resource declarations: ' + service.id);
    }
    for (const conflict of service.conflicts) {
      if (byId.has(conflict)) issues.push('Conflicting services: ' + service.id + ' / ' + conflict);
    }
    for (const endpoint of service.endpoints) {
      if (endpoints.has(endpoint.id)) issues.push('Duplicate endpoint: ' + endpoint.id);
      endpoints.add(endpoint.id);
    }
    for (const volume of service.volumes) {
      if (volumes.has(volume)) issues.push('Duplicate volume: ' + volume);
      volumes.add(volume);
    }
  }
  const boundEndpoints = new Set<string>(), boundPorts = new Set<number>();
  for (const binding of plan.bindings) {
    const endpoint = byId.get(binding.service_id)?.endpoints.find(item => item.id === binding.endpoint_id);
    // Mirror only the currently reviewed ingress adapter in free_lab_engine.py.
    if (binding.service_id !== 'gateway' || binding.endpoint_id !== 'gateway-tool-api' ||
        endpoint?.scope !== 'loopback_optional' || binding.container_port !== 8000 ||
        endpoint.container_port !== binding.container_port || binding.protocol !== 'tcp' ||
        binding.host_address !== '127.0.0.1' || !Number.isInteger(binding.host_port) ||
        binding.host_port < 18080 || binding.host_port > 18179 ||
        boundEndpoints.has(binding.endpoint_id) || boundPorts.has(binding.host_port)) {
      issues.push('Invalid or conflicting host binding: ' + binding.endpoint_id);
    }
    boundEndpoints.add(binding.endpoint_id);
    boundPorts.add(binding.host_port);
  }
  return [...new Set(issues)];
}

export function networksFor(plan: Plan, service: Service): Network[] {
  return [...service.networks, ...(plan.bindings.some(binding => binding.service_id === service.id) ? ['ingress' as const] : [])];
}

export function sameObservation(environment: Environment, observation: Observation | null): observation is Observation {
  if (!observation) return false;
  const candidate = observation.environment;
  return candidate.id === environment.id && candidate.project === environment.project &&
    candidate.revision === environment.revision && candidate.generation === environment.generation &&
    candidate.last_verified_state === environment.last_verified_state &&
    candidate.plan.plan_digest === environment.plan.plan_digest;
}

export type PlanState = 'preview' | 'checking' | 'stale' | 'unavailable' | 'pending' | 'recovery' |
  'running' | 'stopped' | 'absent' | 'partial' | 'unknown';

export function planState(environment: Environment | undefined, observation: Observation | null,
  checking = false, failed = false): PlanState {
  if (!environment) return 'preview';
  if (checking) return 'checking';
  if (failed) return 'unavailable';
  if (!observation) return 'checking';
  if (!sameObservation(environment, observation)) return 'stale';
  if (observation.pending_operation_id) return observation.recovery_required ? 'recovery' : 'pending';
  if ((observation.observed_state === 'running' || observation.observed_state === 'stopped') && !environment.generation) {
    return 'unknown';
  }
  return observation.observed_state;
}

export const statePresentation: Record<PlanState, { title: string; description: string; tone: Node['tone']; nodeLabel: string }> = {
  preview: { title: 'Proposed plan', description: 'Not saved or deployed. Host bindings are proposed, not reserved.', tone: undefined, nodeLabel: '' },
  checking: { title: 'Checking Docker', description: 'Saved plan only until the current inspection finishes.', tone: 'muted', nodeLabel: 'unverified' },
  stale: { title: 'Inspection stale', description: 'Inspection does not match this saved environment revision and generation. Refresh the environment.', tone: 'warning', nodeLabel: 'unverified' },
  unavailable: { title: 'Inspection unavailable', description: 'The saved plan remains visible. No current Docker state was confirmed.', tone: 'muted', nodeLabel: 'unverified' },
  pending: { title: 'Operation pending', description: 'Lifecycle operation in progress. No per-service state is inferred.', tone: 'warning', nodeLabel: 'unverified' },
  recovery: { title: 'Recovery required', description: 'Review the existing lifecycle recovery instructions before taking any action.', tone: 'warning', nodeLabel: 'unverified' },
  running: { title: 'Project observed running', description: 'Last scoped inspection matched the recorded resources and running containers. Application health and access are not assessed.', tone: 'positive', nodeLabel: 'running' },
  stopped: { title: 'Project observed stopped', description: 'Last scoped inspection matched the stopped project. Saved volumes and port reservations remain.', tone: 'muted', nodeLabel: 'stopped' },
  absent: { title: 'Project observed absent', description: 'No resources were reported by the scoped inspection. The plan remains saved.', tone: 'muted', nodeLabel: 'absent' },
  partial: { title: 'Project observed partial', description: 'Resource identities or container states differ. Individual container states are not available.', tone: 'warning', nodeLabel: 'unverified' },
  unknown: { title: 'Docker state unknown', description: 'No matching inventory is available. The saved state is not proof of current deployment.', tone: 'muted', nodeLabel: 'unverified' },
};
