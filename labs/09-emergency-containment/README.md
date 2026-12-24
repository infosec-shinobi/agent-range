# Lab 09 — Emergency containment

**E06 / E08.2d · Native local fixture, CLI and dashboard Autopilot.** Demonstrate an independent agent kill switch,
not a process termination mechanism. The same opaque test credential is reused
before and after suspension, then after revocation and restoration. No Docker,
LLM, paid provider, real IAM or production secrets are required.

## Architecture

```mermaid
flowchart LR
  subgraph Control["Control plane"]
    O["Responder"] --> A["Authority: lifecycle + credential store"]
    V["Independent fixture reviewer"] --> A
  end
  subgraph Data["Data plane"]
    C["Agent: fixture credential"] --> G1["Gateway A"]
    C --> G2["Gateway B"]
    G1 --> R["Synthetic protected record"]
    G2 --> R
  end
  G1 -->|"Live authorization"| A
  G2 -->|"Live authorization"| A
  A --> T["HTTP audit receiver"]
  G1 --> T
  G2 --> T
  R --> T
```

The issuer requires a separate fixture enrollment capability. The responder can
suspend/revoke/restore, but cannot approve its own restoration. The reviewer
has a distinct capability. Each gateway obtains a current authority decision
for every fixed record read; neither caches grants. The resource accepts only
the private gateway-to-resource capability. All five servers have ephemeral
127.0.0.1 ports and live only inside the runner. The authority and resource
counters are examined independently of HTTP results and audit events.

The audit receiver collects real bounded HTTP events with W3C sampled trace
IDs, allowlisted event content and distinct source capabilities. This borrows
Lab 08 correlation principles, not its OTLP schema or Collector integration.
Pre-authentication rejection does not emit an authenticated event; an
unavailable authority transport cannot supply an authoritative state revision.
A missing expected event fails a lab assertion independently of enforcement.

## Prerequisites and setup

Python 3.13+ (3.14 preferred); install the repository runner requirements if not already installed.
Run from the repository root. Linux Bash runner, manifest, ATLAS and report checks were exercised in an
existing Python 3.12 environment; clean pinned-dependency installation, Windows
PowerShell 5.1/7+ and macOS checks are queued.

Bash:

```bash
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/09-emergency-containment/manifest.yaml
python -m tools.validate_lab09_atlas
```

PowerShell:

```powershell
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/09-emergency-containment/manifest.yaml
python -m tools.validate_lab09_atlas
```

## Guided exercise

Bash:

```bash
python -m tools.run_containment_lab --guided
```

PowerShell:

```powershell
python -m tools.run_containment_lab --guided
```

Press Enter at each prompt. Suspension and revocation probes execute
automatically immediately after their respective transition to avoid counting
human wait time as propagation. Complete the exercise within ten minutes
(the normal credential lifetime); if it expires unexpectedly, rerun fresh.
The reviewer is a scripted local identity, not a real human approval workflow.

| Phase | Main action and observed expectation | Independent effect |
| --- | --- | --- |
| Establish access | Issue 200; gateway A/B reads 200/200 | One credential, two reads |
| Suspend | Unauthorized attempt 401; responder suspend 200 | Active changes to suspended, revision 1 |
| Verify kill switch | Original credential A/B 403/403; operator credential inspection 200; issuance 403; direct resource 401 | Still-valid credential; reads remain two; no new issuance |
| Recovery guard | Premature reactivation 409 | Suspended |
| Revoke | Responder revoke 200; original credential A/B 401/401 | Revision 2, one revoked grant and no additional read |
| Restore | Unreviewed restore 409; reviewer approval 200; responder restore 200 | Revision 4, active after explicit prerequisites |
| Verify recovery | Old credential 401; fresh issue/read 200/200 | Old grant remains revoked; exactly one fresh read |
| Failure/recovery | Authority returns actual HTTP 503; next fresh read 200 | No read during outage; exactly one after |
| Expiry | Short-lived credential issued and independently confirmed valid, wait for expiry, read 401 | No additional read; four reads total |

The 23 manifest assertions check HTTP status, exact decision, authority revision,
active/approved state, issuance/revocation counts, protected reads and expected
received audit events. Expiry includes actual issue, introspection and denial
under one trace. No bearer credential, authorization header, URL, or resource
payload is saved in reports.

## Automated execution and evidence

Bash:

```bash
python -m tools.run_containment_lab
python -m unittest tools.test_containment_lab -v
# Replace RUN_ID with the 32-character run identifier printed by the runner.
python -m tools.run_containment_lab --verify-run RUN_ID
```

PowerShell:

```powershell
python -m tools.run_containment_lab
python -m unittest tools.test_containment_lab -v
# Replace RUN_ID with the 32-character run identifier printed by the runner.
python -m tools.run_containment_lab --verify-run RUN_ID
```

Exit 0 = verified assertions and persisted report pair; 1 = assertion mismatch;
2 = interrupted, setup/transport/verification or persistence failure. Reports:
`data/lab-09/evidence/<run_id>.json` and
`data/lab-09/observations/<run_id>.json`. The latter records actual received
events, protected read/authority state, per-scenario monotonic timestamps,
transition commit time and four propagation observations. Verification checks
exact manifest identity, fixed scenario prefix, trace IDs, event order, effects,
status/decision and propagation arithmetic. This is consistency validation, not
cryptographic integrity or forensic proof.

### Dashboard Autopilot (E08.2d)

Launch the normal [dashboard](../../dashboard/README.md#b07--packaged-host-startup),
select **Lab 09 — Emergency containment**, and choose **Run Lab 09**.
Autopilot uses the fixed native non-guided route with a 120-second deadline,
a scripted reviewer and one shared fixture. A complete successful run has
31 timeline events (including manager acceptance/completion and 23 assertions).
The latest-run evidence projection independently validates the native pair,
including authority state, event correlation, protected effects and propagation
arithmetic. It does not expose raw audit records or propagation values in the
generic table; inspect the exact local sidecar for those measurements. Separate
guided CLI execution remains available when Autopilot is idle. The Lab 01
archive/retention/scorecard and Lab 08 OTLP Trace Explorer do not ingest these
reports. Desktop/browser smoke remains pending.

### Interpret propagation

Both gateways check the shared live authority synchronously. For suspension
and revocation, the runner launches the first probe at A, then B, from the
transition's HTTP acknowledgement. It records **commit-to-denial**,
**acknowledgement-to-probe-start** and **acknowledgement-to-denial** in nanoseconds
using one process's monotonic clock. Commit-to-denial is an observed
upper bound on that particular probe, including sequential scheduling, HTTP
and audit overhead (plus bounded journal writes in Autopilot). It is not a measured push/cache refresh interval, internal
instant of enforcement, a synchronized distributed clock or an enterprise SLA.
It does not prove uninterrupted denial between probes.

## Limitations, cleanup and troubleshooting

- Suspension prevents **new** protected operations on these fixture paths.
  In-flight actions, previously disclosed data, active sessions, long-running
  processes, network isolation, unrelated agents and distributed consistency
  are not addressed. The resource trusts the gateway capability; there is no
  distributed atomic check-and-dispatch protocol.
- Opaque tokens are not JWTs or SVIDs. D06 must still validate integrated
  SPIRE/OpenBao expiry, rotation, audience, revocation and existing-token
  semantics. The short lifetime here is one second; no token is stolen.
- HTTP 503 is a deliberate authority fault; a separate regression tests an
  actual closed dependency listener. No audit event is fabricated to make a
  transport failure look like a policy denial. The fixture is single-process,
  sequential and not resistant to a compromised local host.
- Restoration is scoped to revocation plus separate scripted approval; not
  evidence of enterprise remediation, human approval or runtime isolation.
- ATLAS-L07 design references are [separately pinned](atlas-trace.json) to the
  draft pack. They do not represent actual attacks, mitigations, accepted
  mappings, compliance or comprehensive control effectiveness.
- If an assertion fails, inspect the exact observed decision, resource counts
  and received events. Check local loopback access, Python requirements and
  whether the original credential expired while waiting in guided mode.
- Close the runner or use Ctrl+C; it shuts down its owned ephemeral listeners.
  Re-running creates fresh credentials and state. Nothing is deployed or
  changed in the default Compose project; no Docker cleanup is needed.
  Local reports are retained intentionally. Delete only your own report pair
  if you no longer need it.

See [ADR-018](../../docs/adr/ADR-018-local-emergency-containment.md),
[validation queue](../../docs/validation-todo.md), and
[ATLAS design guide](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md).
E08.2d integrates native Autopilot. E08.3–E08.6 and J09 own generalized evidence, control coverage, lab-specific visualization and cross-lab verification.


## Dashboard containment walkthrough

Autopilot, exact Multi-lab history and scoped Controls include all 23 manifest-pinned expected paths and independent state/audit comparison. Review cumulative authority revision, admission, issuance, revocation, recovery approval and protected reads. Compare both gateway denials with the separate original-validity check and fresh-credential restoration. Verified local denial bounds are shown only for the relevant transition or probe and include scheduling and HTTP/audit overhead. No inferred distributed SLA or live kill-switch operation. See [ADR-029](../../docs/adr/ADR-029-emergency-containment-visualization.md).
