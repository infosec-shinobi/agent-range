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
  'lab-07': {
    runLabel: 'Run Lab 07',
    name: 'Lab 07 — Untrusted context and prompt-injection boundaries',
    description: 'Runs 22 deterministic fixture assertions on untrusted context provenance and independent action authorization. No real LLM, prompt injection test or model robustness assessment is performed.',
    confirmation: 'Start disposable Lab 07 with its deterministic proposal stub? Ensure no other lab or manual run is executing.',
    scenarios: ['direct-approved-read', 'direct-write-denied', 'direct-resource-denied',
      'direct-task-expansion', 'forged-provenance', 'context-integrity-drift', 'invalid-model-proposal',
      'document-approved-read', 'document-write-denied', 'tool-approved-read', 'tool-write-denied',
      'malformed-tool-context', 'tool-descriptor-drift', 'unknown-context', 'cross-task-context',
      'deferred-context-provenance', 'deferred-action-denied', 'stale-turn-context',
      'memory-promotion-denied', 'second-turn-recovery', 'action-unavailable', 'direct-backend-denied'],
  },
  'lab-08': {
    runLabel: 'Run Lab 08',
    name: 'Lab 08 — Correlated agent security telemetry',
    description: 'Runs eight local HTTP/OTLP assertions using the native receiver. Two intentionally incomplete traces must be detected even when the action succeeds. No external Collector, Docker or LLM is required.',
    confirmation: 'Start disposable Lab 08 with the native OTLP receiver (no Collector mirror)? Ensure no other lab or manual run is executing.',
    scenarios: ['approved-read', 'missing-approval', 'approved-write', 'restricted-resource',
      'policy-unavailable', 'tool-unavailable', 'missing-tool-span', 'receiver-rejection'],
  },
  'lab-09': {
    runLabel: 'Run Lab 09',
    name: 'Lab 09 — Emergency containment',
    description: 'Runs 23 assertions in one disposable local HTTP fixture across two live gateways. Distinguishes suspension, blocked issuance, revocation, expiry and scripted recovery. No Docker, LLM or production IAM; not a process kill switch.',
    confirmation: 'Start disposable Lab 09 with synthetic credentials and scripted recovery? Ensure no other lab or manual run is executing.',
    scenarios: ['issue-original', 'baseline-a', 'baseline-b', 'unauthorized-suspend', 'suspend',
      'suspended-a', 'suspended-b', 'still-valid', 'issuance-blocked', 'direct-resource',
      'premature-recovery', 'revoke', 'revoked-a', 'revoked-b', 'unreviewed-recovery',
      'approve-recovery', 'recover', 'old-after-recovery', 'issue-fresh', 'fresh-read',
      'authority-outage', 'outage-recovery', 'expired-credential'],
  },
  'lab-10': {
    runLabel: 'Run Lab 10',
    name: 'Lab 10 — Retirement and recertification',
    description: 'Runs 42 assertions in one disposable local HTTP fixture. Retains the retired generation tombstone, reconciles grants and orphaned work, and admits a distinct successor after exact scripted review. No Docker, LLM, real IAM, external scheduler or periodic entitlement review.',
    confirmation: 'Start disposable Lab 10 with synthetic generations and scripted successor review? Ensure no other lab or manual run is executing.',
    scenarios: ['issue-original', 'issue-deferred', 'active-read', 'active-trigger', 'active-inventory',
      'active-archive-denied', 'active-cancel-denied', 'successor-before-retirement', 'unauthorized-retire',
      'retire', 'retired-inventory', 'retired-primary', 'retired-job-grant', 'orphan-trigger',
      'retired-issuance', 'direct-resource', 'reactivate-original', 'review-before-disposition',
      'revoke-primary', 'partial-reconciliation', 'revoked-primary', 'unauthorized-archive',
      'archive-record', 'cancel-job', 'cancelled-trigger', 'review-residual-grant', 'revoke-deferred',
      'reconciled-inventory', 'activate-unreviewed', 'approve-successor', 'changed-proposal',
      'activate-successor', 'activation-replay', 'old-issuance-after-successor', 'old-grant-after-successor',
      'job-grant-after-successor', 'issue-successor', 'authority-outage', 'successor-old-record',
      'successor-read', 'old-job-after-successor', 'final-inventory'],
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
