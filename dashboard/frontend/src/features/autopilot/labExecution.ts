// Explicit pilot selection; only server-advertised entries may start.
// Native progress does not borrow Lab 01's Docker/authentication topology.
export const executionLabs = {
  'lab-01': {
    name: 'Lab 01 — Registry, identity, authorization and suspension',
    description: 'Runs five security assertions in a disposable Compose project. Stop conflicting lab services first. Do not run CLI or manual Compose concurrently.',
    confirmation: 'Start disposable Lab 01? Ensure ports 8000, 8001 and 8081 are free and no other lab is executing.',
    scenarios: ['unregistered-read', 'draft-read', 'active-read', 'active-delete', 'suspended-read'],
  },
  'lab-05': {
    name: 'Lab 05 — MCP tool inventory and authorization',
    description: 'Runs eleven scoped assertions against disposable loopback MCP fixtures. No Docker or LLM is required. The terminal guide supports guided execution; Autopilot is automatic.',
    confirmation: 'Start disposable Lab 05? Ensure no other lab or manual run is executing.',
    scenarios: ['approved-discovery', 'approved-read', 'unapproved-tool', 'unapproved-endpoint',
      'invalid-arguments', 'restricted-record', 'descriptor-drift', 'server-identity-mismatch',
      'unavailable-dependency', 'direct-endpoint-denied', 'recovery-read'],
  },
} as const;
export type ExecutionLab = keyof typeof executionLabs;

export function isExecutionLab(value: string): value is ExecutionLab {
  return Object.prototype.hasOwnProperty.call(executionLabs, value);
}
export function allowedScenario(labId: string, scenario: unknown): scenario is string {
  return isExecutionLab(labId) && typeof scenario === 'string' &&
    (executionLabs[labId].scenarios as readonly string[]).includes(scenario);
}
