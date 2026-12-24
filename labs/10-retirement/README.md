# Lab 10 — Retirement and recertification

**E07 / E08.2e · Native local fixture, CLI and dashboard Autopilot.** Retire one enrolled agent generation,
account for all its fixture grants and owned work, and explicitly approve a
distinct successor. Unlike Lab 09 suspension, retirement cannot be reversed
in this fixture. No Docker, model, real IAM, external scheduler or production
data are required.

## Architecture

```mermaid
flowchart LR
  subgraph CP["Control plane"]
    O["Lifecycle operator"] --> A["Registry + opaque grants"]
    V["Independent fixture reviewer"] --> A
    C["Disposition custodian"] --> R
    C --> J
  end
  subgraph DP["Data plane"]
    Old["Original generation"] --> G["Gateway"]
    New["Separate successor"] --> G
    T["Explicit fixture trigger"] --> J["Job gate"]
    J -->|"Live job decision"| A
    J -->|"Fixed deferred grant"| G
    G -->|"Live grant + lifecycle + scope"| A
    G --> R["Protected record service"]
  end
  A -. "Reconcile owner and grant records" .-> R
  A -. "Reconcile owner and job records" .-> J
  A --> E["Authenticated HTTP audit receiver"]
  J --> E
  G --> E
  R --> E
```

Five ephemeral loopback HTTP listeners represent the registry/grant authority,
gateway, resource service, job gate and audit receiver. Each has explicit
role-specific capabilities. The fixture has two fixed versioned generations,
two record IDs and one pre-seeded scheduled-job placeholder. Original primary
and deferred job grants are independently issued; the trusted harness installs
the deferred credential in the job service in memory. The successor record is
pre-seeded, inaccessible while pending. No external objects are created.

The registry, grant store, resource ownership and job ownership are separate
in-memory source records. Operator inventory joins them using immutable
generation IDs, not the scenario's expected outcome. **Retirement creates a
tombstone, not credential revocation or deletion.** A grant can remain valid
but be denied because its generation is retired. An uncancelled job or
unarchived record whose owner is retired becomes a reported orphan. Archiving
transfers the original record to the synthetic archive custodian without
deleting it; cancellation retains the job record and blocks triggers. The
gateway and resource service both enforce current generation/record scope.

The registry has separate enrollment capabilities for original and successor
generations. Review binds a fixed successor proposal to generation, purpose,
owner, record and registry revision. It requires the old tombstone, archived
record, cancelled job and explicit revocation of every original grant.
Activation consumes the pending review and retains its exact proposal/revision as activation history. An old generation has no path to reactivate
or enroll again. This is a synthetic explicit new-enrollment review, **not**
a scheduled periodic entitlement review, real human approval or assessment of
all enterprise residual access.

## Prerequisites and setup

Python 3.13+ (3.14 preferred) and runner dependencies. From repository root:

Bash:

```bash
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/10-retirement/manifest.yaml
python -m tools.validate_lab10_atlas
```

PowerShell:

```powershell
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/10-retirement/manifest.yaml
python -m tools.validate_lab10_atlas
```

The Linux runner and validators were exercised in an existing Python 3.12
environment. A clean pinned dependency install, Windows PowerShell 5.1/7+
and macOS Bash smoke are queued.

## Guided exercise

Bash:

```bash
python -m tools.run_retirement_lab --guided
```

PowerShell:

```powershell
python -m tools.run_retirement_lab --guided
```

Each step displays the expected HTTP status and asks for Enter. Complete
within one hour (fixture credential lifetime) or start a fresh run.
Credentials, role keys and raw response bodies are never persisted.

| Phase | Exercise and expected result | Independent observations |
| --- | --- | --- |
| Baseline | Issue two grants; active read 200 and explicit trigger 200; inventory 200 | Two original record reads, one job dispatch, two valid grants, no orphans |
| Reject early disposition/activation | Archive/cancel 409 while active, successor issuance 403, unauthorized retirement 401 | No state changes |
| Retirement | Operator retire 200; reconcile 200 | Original retired, two still-valid residual grants, one orphan record and job |
| Containment | Old primary/deferred grants 403, orphan trigger 403, old issuance 403, direct backend 401, reactivation 409 | No extra reads or job dispatch; no newly issued grants |
| Reconcile and dispose | Reviewer blocked 409; one revocation 200, inventory 200, revoked grant 401; unauthorized archive 401; custodian archive/cancel 200 | One residual valid grant explicitly retained; record ownership transfers to custodian, job cancelled |
| Final cleanup | Cancelled trigger 403; review with residual grant 409; revoke deferred 200; inventory 200 | Both original grants revoked, no unresolved orphan records or jobs |
| Review and enroll | Activate without review 409, exact reviewer proposal 200, changed scope 409, activate 200, replay 409 | New generation active; review consumed; original stays retired |
| Verify isolation | Old enrollment 403; both original grants 401; issue successor 200; controlled authority outage 503; old record 403; new record 200; old trigger 403 | Exactly one new-record read, original record read count remains two, job dispatch count remains one |
| Final inventory | Reconcile 200 | Tombstone retained, both original grants revoked, successor grant valid, archive and cancellation retained |

### What the assertions verify

42 scenarios check actual HTTP status, exact decision/response contract,
registry state, independent received audit events, separately captured resource
reads and job dispatch counts. Inventory assertions compare both the returned
inventory and the independent source-derived snapshot against explicit expected
states. Negative-case effects remain unchanged. Real HTTP 503 is returned by a
controlled unavailable authority; regression tests additionally close a real
authority listener to verify gateway and job gate fail-closed transport handling.

The job gate actually calls the gateway in the active case; orphan and
cancelled triggers never dispatch. It is an explicit HTTP trigger, not a
timer, OS scheduler, durable background worker or real retry system.
Post-retirement dispatch already in flight is outside the sequential test.

## Automated execution and evidence

Bash:

```bash
python -m tools.run_retirement_lab
python -m unittest tools.test_retirement_lab -v
# Substitute the printed 32-character run ID.
python -m tools.run_retirement_lab --verify-run RUN_ID
```

PowerShell:

```powershell
python -m tools.run_retirement_lab
python -m unittest tools.test_retirement_lab -v
# Substitute the printed 32-character run ID.
python -m tools.run_retirement_lab --verify-run RUN_ID
```

Exit 0 means all scoped assertions passed, listeners cleaned up, and reports
persisted; 1 means an assertion mismatch; 2 means interruption or an execution,
setup, verification or persistence error. Evidence uses the existing v1 run
contract and a bounded manifest-bound observation sidecar:

- `data/lab-10/evidence/<run_id>.json`
- `data/lab-10/observations/<run_id>.json`

The sidecar records fixed grant labels and states, resource/job ownership,
disposition, independent effect counters, operator inventory, actual
source-authenticated HTTP audit events with W3C trace IDs, and local monotonic
scenario/event times. Direct pre-authentication rejections have no authenticated
event, explicitly expected as such. No actual credentials, network addresses,
arbitrary data or exception bodies are written. Expected sequences and actual
events are separately checked; missing audit makes the assertion fail, not the
underlying denial become an allow. This is local consistency verification,
not a signed or tamper-proof audit trail. Run IDs and the manifest must match
exactly. Partial and interrupted runs are preserved distinctly.

### Dashboard Autopilot (E08.2e)

Launch the normal [dashboard](../../dashboard/README.md#b07--packaged-host-startup),
select **Lab 10 — Retirement and recertification**, and choose **Run Lab 10**.
Autopilot uses the fixed non-guided route with a 120-second deadline and one
shared fixture for all 42 assertions. A complete run emits 50 timeline events
including manager acceptance/completion and one fixture lifecycle. The native
report pair is independently validated against the current manifest, returned
inventory, original tombstone, exact consumed successor review, protected reads,
job dispatches and received audit. The generic latest-run projection omits raw
inventory/review and audit details; inspect the exact local sidecar for these.
Terminal guided execution is available separately when Autopilot is idle. No
Lab 10 inclusion in the Lab 01 history, retention or scorecard or Lab 08 OTLP
Trace Explorer. Desktop/browser smoke remains pending.

## Scope and cleanup

- This is not a real identity provider, production entitlement review,
  distributed inventory reconciliation, deletion process, process isolation,
  external scheduler, or proof that all real resources have been discovered.
  Source objects reside in one process; fixture orchestrators use trusted
  in-memory references, not a distributed service API for reconciliation.
- Both original and successor identities are fixed fixture generations; the
  successor's separate enrollment capability is provisioned by the harness
  before activation and authority gating blocks it until reviewed. This
  illustrates an enrollment gate, not attestation or real workload provisioning.
- No periodic review deadline is modeled. LIFE-02 periodic recertification
  remains outside the fixture; scope is exact successor-change review under
  LIFE-01 and associated registry, retirement, grant and resource controls.
- D06 integrated SPIRE/OpenBao identity lifecycle remains open. Lab 09 is
  unchanged. E08.2e integrates native Autopilot; E08.3–E08.6 and J09 retain multi-lab history, coverage, specialized visualization and cross-lab verification.
- [ATLAS-L08 design trace](atlas-trace.json) is pinned to the draft threat pack
  and candidate register, not an accepted external mapping or attack outcome.
- Stop guided mode using Ctrl+C. The runner tears down only its own dynamic
  loopback listeners. No Docker resources or external records are changed.
  Each fresh run starts with clean in-memory state. Retained local report
  pairs may be removed individually if no longer needed.

See [ADR-019](../../docs/adr/ADR-019-local-retirement-recertification.md),
[validation queue](../../docs/validation-todo.md), and
[ATLAS defensive lab guide](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md).


## Dashboard retirement walkthrough

Autopilot, exact Multi-lab history and scoped Controls include all 42 manifest-pinned expected paths and independent state, inventory and audit comparison. Inspect original tombstone, surviving grant statuses, orphan flags, accountable archive/cancel outcomes, review consumption and distinct successor access. Compare returned inventory against the independently sampled fixture state; equal HTTP status may still fail reconciliation. The topology is illustrative; no real external scheduler, physical deletion or production recertification claim. See [ADR-030](../../docs/adr/ADR-030-agent-retirement-visualization.md).
