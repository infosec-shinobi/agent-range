# Hands-on lab roadmap

See the [development roadmap](../../ROADMAP.md) for the canonical work backlog and Agent Range milestones. New labs will include a machine-readable manifest, real automated assertions, evidence and interactive visualization alongside the manual walkthrough.

The labs build on Docker Compose incrementally. Lab 01 was completed successfully by a Windows PowerShell user. Lab 02 has an automated SPIRE node bootstrap awaiting live Docker validation. Lab 03 passed native OpenBao checks for scoped reads and revocation. Its Docker runner awaits live validation. Workload SVID retrieval and SPIFFE-to-OpenBao integration are tracked in D02 and D05. [Cross-platform standard](cross-platform-standard.md) · [Validation to-do](../validation-todo.md)

| Lab | Scenario | Proof |
| --- | --- | --- |
| 01 | Registry and approval | Unregistered/unapproved agents denied |
| [02](../../labs/02-spiffe-spire/README.md) | SPIRE node bootstrap (experimental) | Workload SVID/impersonation test pending |
| [03](../../labs/03-openbao/README.md) | OpenBao policy and token revocation | Scoped read allowed, restricted read denied, and revoked token denied |
| 04 | SPIFFE-to-OpenBao trust and credential lifecycle | Workload-bound issuance, expiry, rotation and revocation |
| 05 | MCP tool governance | Unapproved tool denied |
| 06 | Human approval | High-impact action waits for approval |
| 07 | Prompt injection | Untrusted instructions cannot bypass authorization |
| 08 | Observability | End-to-end correlated trace |
| 09 | Emergency containment | Suspended agent denied with valid token |
| 10 | Retirement | Retired identity cannot reconnect |

Every lab should provide prerequisites, architecture, guided steps, attack/failure scenario, automated assertions, expected telemetry, evidence artifact and cleanup steps. All APIs and records are synthetic.
