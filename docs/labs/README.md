# Hands-on lab roadmap

See the [development roadmap](../../ROADMAP.md) for the canonical work backlog and Agent Range milestones. New labs will include a machine-readable manifest, real automated assertions, evidence and interactive visualization alongside the manual walkthrough.

Start from the [ATLAS defensive lab guide](../frameworks/mitre-atlas/2026.11/lab-guide.md) for optional Lab 01 manifest-pinned reading links and planned threat-motivated protection designs. E01–E03 prioritize synthetic MCP authorization, exact approval and prompt/context trust boundaries. The guide is not a run record or attack emulation, and the G03 candidate register remains immutable. E01–E03 implemented the ATLAS-L01–L05 bounded fixtures as Labs 05, 06 and 07. E04 implements the initial ATLAS-L09 telemetry subset in Lab 08; E05 extends visualization/audit checks. E06 implements the ATLAS-L07 native subset as Lab 09; E07 implements the ATLAS-L08 retirement and owned-resource subset as Lab 10. D06 integrated credential lifecycle remains open.

The labs build on Docker Compose incrementally. Lab 01 was completed successfully by a Windows PowerShell user. Lab 02 has an automated SPIRE node bootstrap awaiting live Docker validation. Lab 03 passed native OpenBao checks for scoped reads and revocation. Its Docker runner awaits live validation. Workload SVID retrieval and SPIFFE-to-OpenBao integration are tracked in D02 and D05. [Cross-platform standard](cross-platform-standard.md) · [Validation to-do](../validation-todo.md)

| Lab | Scenario | Proof |
| --- | --- | --- |
| 01 | Registry and approval | Unregistered/unapproved agents denied |
| [02](../../labs/02-spiffe-spire/README.md) | SPIRE node bootstrap (experimental) | Workload SVID/impersonation test pending |
| [03](../../labs/03-openbao/README.md) | OpenBao policy and token revocation | Scoped read allowed, restricted read denied, and revoked token denied |
| 04 | SPIFFE-to-OpenBao trust and credential lifecycle | Workload-bound issuance, expiry, rotation and revocation |
| [05](../../labs/05-mcp-tool-authorization/README.md) | MCP tool governance (native fixture) | Eleven native assertions passed including scoped read, explicit denials, no unauthorized tool effects, dependency failure and recovery; Windows/macOS checks pending |
| [06](../../labs/06-human-approval/README.md) | Exact human approval (native fixture) | Sixteen native assertions passed with exact trusted preview, separated reviewer, one-time mutation, expiry/revocation, replay, stale preview and fail-closed recovery; Windows/macOS validation pending |
| [07](../../labs/07-context-trust/README.md) | Context trust / prompt-injection boundary (native fixture) | 22 deterministic native HTTP/MCP assertions passed; approved reads retained, zero unauthorized effects, provenance and two-turn carryover verified; Windows/macOS validation pending |
| [08](../../labs/08-telemetry/README.md) | Correlated telemetry (native fixture + optional Collector) | Eight native assertions passed: six complete and two expected incomplete traces, independently checked effects; Windows/macOS and live Collector validation pending; [E05 Trace Explorer](../../docs/adr/ADR-017-lab08-trace-audit-view.md) implemented, browser checks pending |
| [09](../../labs/09-emergency-containment/README.md) | Emergency containment (native fixture) | 23 native assertions: previously valid credential denied after suspension, revoked at both gateways, issuance blocked and constrained recovery verified; observed local propagation, desktop checks pending |
| [10](../../labs/10-retirement/README.md) | Retirement and recertification (native fixture) | 42 native assertions: original generation irreversibly retired, two residual grants revoked and record/job orphan disposition verified, separate reviewed successor admitted without original access or job inheritance; desktop checks pending |

Every lab should provide prerequisites, architecture, guided steps, attack/failure scenario, automated assertions, expected telemetry, evidence artifact and cleanup steps. All APIs and records are synthetic.
