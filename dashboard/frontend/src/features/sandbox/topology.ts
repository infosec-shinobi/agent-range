import type { SandboxObservation, VerifiedSandboxConfiguration } from '../../api';
import { lab01 } from '../topology/lab01';
import type { TopologyDefinition, TopologyOverlay } from '../topology/model';

export const sandboxDiagram: TopologyDefinition = {
  ...lab01,
  id: 'lab01-sandbox',
  title: 'Sandbox topology',
  description: 'Activity inside the isolated fixture. Live service health is unknown here.',
  flows: [],
  containers: lab01.containers.map(container =>
    container.id === 'lab' ? { ...container, title: 'Lab 01 fixture boundary' } : container),
};

export function sandboxOverlay(
  configuration: VerifiedSandboxConfiguration | null,
  observation: SandboxObservation | null,
): TopologyOverlay {
  const overlay: TopologyOverlay = {
    summary: 'No experiment observation for the current configuration.',
    nodes: {},
    edges: {},
  };
  if (!configuration || !observation || configuration.environment_id !== observation.environment_id ||
      configuration.revision !== observation.configuration_revision) {
    return overlay;
  }

  const { nodes, edges } = overlay;
  const { fixture_observations: fixture, outcome } = observation;
  overlay.summary = `Observed experiment · Revision ${observation.configuration_revision} · HTTP ${observation.gateway_http_status}`;
  nodes.agent = { status: 'observed', label: 'Fixture request' };
  nodes.gateway = { status: 'observed', label: `HTTP ${observation.gateway_http_status}` };
  edges.request = 'observed';

  if (fixture?.registry_responded) {
    nodes.registry = { status: 'observed', label: 'Fixture responded' };
    edges['registry-check'] = 'observed';
    edges['registry-return'] = 'observed';
  }

  if (observation.opa_fault_reached) {
    nodes.opa = { status: 'unavailable', label: 'Injected fault reached' };
    edges.policy = 'unavailable';
  } else if (fixture?.policy_decision) {
    const denied = fixture.policy_decision === 'deny';
    nodes.opa = { status: denied ? 'denied' : 'observed', label: denied ? 'Deny decision' : 'Allow decision' };
    edges.policy = 'observed';
    if (denied) {
      edges['policy-blocked'] = 'denied';
    } else {
      edges['policy-return'] = 'observed';
    }
  }

  if (outcome === 'policy_denied' || outcome === 'authentication_rejected') {
    nodes.gateway = { status: 'denied', label: outcome === 'policy_denied' ? 'Policy denied · 403' : 'Identity rejected · 401' };
  } else if (outcome === 'decision_unavailable') {
    nodes.gateway = { status: 'unavailable', label: 'Decision unavailable · 503' };
  }

  if (observation.protected_operation_reached) {
    nodes.record = { status: 'observed', label: 'Reached' };
    edges.allow = 'observed';
  } else if (outcome !== 'unknown') {
    nodes.record = { status: 'not-reached', label: 'Not reached' };
    edges.allow = 'not-reached';
    if (observation.policy_comparison.status === 'simulated' && outcome === 'policy_denied' &&
        observation.gateway_http_status === 403 && observation.assertion === 'pass' &&
        observation.scenario === 'active-delete' && configuration.settings.policy_comparison === 'on') {
      edges.allow = 'simulated';
      overlay.summary += '. The dotted path to the record operation shows simulated reachability.';
    }
  }

  return overlay;
}
