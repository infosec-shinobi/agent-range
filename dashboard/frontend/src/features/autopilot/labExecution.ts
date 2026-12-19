// Explicit runner selection; only server-advertised entries may start.
// Native progress does not borrow Lab 01's Docker/authentication topology.
export const executionLabs = {
  'lab-01': {
    runLabel: 'Run Lab 01',
    name: 'Lab 01 — Registry, identity, authorization and suspension',
    description: 'Runs five security assertions in a disposable Compose project. Stop conflicting lab services first. Do not run CLI or manual Compose concurrently.',
    confirmation: 'Start disposable Lab 01? Ensure ports 8000, 8001 and 8081 are free and no other lab is executing.',
    scenarios: ['unregistered-read', 'draft-read', 'active-read', 'active-delete', 'suspended-read'],
  },
  'lab-05': {
    runLabel: 'Run Lab 05',
    name: 'Lab 05 — MCP tool inventory and authorization',
    description: 'Runs eleven scoped assertions against disposable loopback MCP fixtures. No Docker or LLM is required. The terminal guide supports guided execution; Autopilot is automatic.',
    confirmation: 'Start disposable Lab 05? Ensure no other lab or manual run is executing.',
    scenarios: ['approved-discovery', 'approved-read', 'unapproved-tool', 'unapproved-endpoint',
      'invalid-arguments', 'restricted-record', 'descriptor-drift', 'server-identity-mismatch',
      'unavailable-dependency', 'direct-endpoint-denied', 'recovery-read'],
  },
  'lab-06': {
    runLabel: 'Run Lab 06',
    name: 'Lab 06 — Exact human approval and transaction authorization',
    description: 'Runs 16 scoped assertions using an automated scripted reviewer and fresh disposable local HTTP fixtures. No human approval is collected by Autopilot. Use the guided terminal mode to participate in review.',
    confirmation: 'Start disposable Lab 06 with a scripted reviewer? Ensure no other lab or manual run is executing.',
    scenarios: ['trusted-preview', 'untrusted-summary', 'missing-approval', 'self-approval',
      'preview-digest-mismatch', 'changed-action', 'wrong-agent', 'reviewer-execution',
      'expired-approval', 'revoked-approval', 'direct-backend', 'approved-execution',
      'replayed-approval', 'stale-preview', 'dependency-unavailable', 'fresh-approval-recovery'],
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


export function isNativeExecutionLab(value: string): value is Exclude<ExecutionLab, 'lab-01'> {
  return isExecutionLab(value) && value !== 'lab-01';
}
