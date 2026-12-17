import type { SandboxObservation, SandboxScenario, VerifiedSandboxConfiguration } from '../../api';

export function matchesSandboxObservation(
  configuration: VerifiedSandboxConfiguration | null,
  observation: SandboxObservation | null,
  scenario?: SandboxScenario,
): observation is SandboxObservation {
  return !!configuration && !!observation &&
    observation.gateway_source === 'isolated_fixture' &&
    configuration.environment_id === observation.environment_id &&
    configuration.revision === observation.configuration_revision &&
    (scenario === undefined || observation.scenario === scenario) &&
    observation.opa_fault_configured === (configuration.settings.opa_dependency_fault === 'on') &&
    (observation.policy_comparison.status === 'disabled') === (configuration.settings.policy_comparison === 'off');
}

// A counterfactual is authorized only by a correlated, conclusive enforcing
// result. A partial, contradictory, failed, stale or non-delete sample cannot
// expose the projected protected operation.
export function verifiedPolicyProjection(
  configuration: VerifiedSandboxConfiguration | null,
  observation: SandboxObservation | null,
): boolean {
  return matchesSandboxObservation(configuration, observation, 'active-delete') &&
    configuration?.settings.policy_comparison === 'on' &&
    configuration.settings.opa_dependency_fault === 'off' &&
    observation.policy_comparison.status === 'simulated' &&
    observation.policy_comparison.projected_outcome === 'protected_operation_would_be_reachable' &&
    observation.outcome === 'policy_denied' && observation.assertion === 'pass' &&
    observation.expected_http_status === 403 && observation.gateway_http_status === 403 &&
    !observation.protected_operation_reached && !observation.opa_fault_reached &&
    observation.fixture_observations?.registry_responded === true &&
    observation.fixture_observations.policy_decision === 'deny';
}
