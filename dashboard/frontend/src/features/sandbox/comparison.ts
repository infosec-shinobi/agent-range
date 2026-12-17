import type { SandboxObservation, SandboxScenario, VerifiedSandboxConfiguration } from '../../api';
import type { Flow, Step, TopologyDefinition, TopologyOverlay } from '../topology/model';
import { matchesSandboxObservation, verifiedPolicyProjection } from './observations.ts';
import { sandboxDiagram, sandboxOverlay } from './topology.ts';

const fixtureSteps: Step[] = [
  { nodeId: 'agent', edgeIds: [], title: 'Start the synthetic request', description: 'The fixture supplies its own bearer token. No live Keycloak request is made.' },
  { nodeId: 'gateway', edgeIds: ['request'], title: 'Validate the fixture identity' },
  { nodeId: 'registry', edgeIds: ['registry-check'], title: 'Check agent lifecycle' },
  { nodeId: 'gateway', edgeIds: ['registry-return'], title: 'Receive active lifecycle state' },
  { nodeId: 'opa', edgeIds: ['policy'], title: 'Evaluate the fixture policy' },
];

export const baselineFlows: Record<SandboxScenario, Flow> = {
  'active-read': {
    id: 'baseline-read', title: 'Expected read', description: 'Normal fixture handling should allow the active-agent read. Expected HTTP 200; the synthetic record is reached.',
    steps: [...fixtureSteps,
      { nodeId: 'gateway', edgeIds: ['policy-return'], title: 'Enforce the allow decision' },
      { nodeId: 'record', edgeIds: ['allow'], title: 'Reach the synthetic record' }],
  },
  'active-delete': {
    id: 'baseline-delete', title: 'Expected delete denial', description: 'Normal fixture handling should deny deletion. Expected HTTP 403; the protected operation remains unreached.',
    steps: [...fixtureSteps, { nodeId: 'gateway', edgeIds: ['policy-blocked'], title: 'Enforce the deny decision' }],
  },
};

type ObservedPanel = { data: TopologyDefinition; overlay: TopologyOverlay };
type Comparison = {
  observation: SandboxObservation | null;
  baseline: TopologyDefinition;
  applied: ObservedPanel;
  policy: { enforcing: ObservedPanel; simulated: ObservedPanel } | null;
};

export function compareSandbox(
  configuration: VerifiedSandboxConfiguration | null,
  result: SandboxObservation | null,
  scenario: SandboxScenario,
): Comparison {
  const observation = matchesSandboxObservation(configuration, result, scenario) ? result : null;
  const scope = configuration ? configuration.environment_id + ':' + configuration.revision : 'unverified';
  const operation = observation?.operation_id ?? 'unobserved';
  const baseline = {
    ...sandboxDiagram,
    id: 'baseline:' + scenario,
    title: 'Baseline reference',
    description: 'Illustrative expected fixture behavior with both switches off. This reference is not a measured result.',
    flows: [baselineFlows[scenario]],
  };
  const applied: ObservedPanel = {
    data: {
      ...sandboxDiagram,
      id: 'applied:' + scope + ':' + scenario + ':' + operation,
      title: 'Applied configuration',
      description: 'Only checkpoints from the matching isolated experiment are observed. No live service availability is implied.',
    },
    overlay: sandboxOverlay(configuration, observation, false),
  };
  // The two policy panels come from a single verified denial, not two runs.
  // Only the counterfactual edge and nodes are marked simulated. No projected
  // HTTP status, passed assertion, identity or dependency event is invented.
  const policy = observation && verifiedPolicyProjection(configuration, observation) ? {
    enforcing: {
      data: { ...applied.data, id: 'enforcing:' + scope + ':' + operation, title: 'Enforcing result',
        description: 'Observed policy denial in the isolated fixture. The protected operation was not reached.' },
      overlay: applied.overlay,
    },
    simulated: {
      data: { ...sandboxDiagram, id: 'permissive:' + scope + ':' + operation, title: 'Permissive alternative',
        description: 'Counterfactual only. No second request, policy change, HTTP result or security assertion was executed.' },
      overlay: {
        summary: 'Simulated reachability based on the same verified denial.',
        nodes: { gateway: { status: 'simulated', label: 'Hypothetical allow' }, record: { status: 'simulated', label: 'Would be reachable' } },
        edges: { allow: 'simulated' },
      } satisfies TopologyOverlay,
    },
  } : null;
  return { observation, baseline, applied, policy };
}
