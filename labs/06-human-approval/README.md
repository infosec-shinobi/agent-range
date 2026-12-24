# Lab 06 — Exact human approval and transaction authorization

**Status:** E02 native fixture implemented; desktop validation pending. No Docker or LLM required. The automated mode uses a scripted reviewer; the guided CLI asks a terminal participant to review and approve the exact synthetic action. E08.2a adds dashboard Autopilot (scripted reviewer) and validated latest-run results. Multi-lab history, control coverage and rich visualization are later E08 milestones.

## Dashboard Autopilot (E08.2a)

Open the packaged dashboard at http://127.0.0.1:8090, select **Autopilot → Lab 06 — Exact human approval and transaction authorization**, and run Lab 06. This is a fixed automated exercise using a scripted fixture reviewer, **not a request for live human approval in the browser**. The selected manual guide links to the guided terminal workflow. Do not run the terminal exercise concurrently with Autopilot.

The same 16 assertions execute against fresh per-scenario local fixtures; the timeline reports provisioning, readiness, observed assertion and teardown for each fixture. The final run outcome requires successful cleanup and validation of the exact report pair, including the scripted reviewer mode and state/effect checks. The full sidecar remains local under `data/lab-06/observations/`; use the exact run ID and the verifier below. Detailed approval IDs and preview digests are not exposed by the generic dashboard result projection. Lab 06 is not yet included in the Lab 01 historical archive, exports, retention or scorecard.

[Dashboard guide](../../dashboard/README.md#e082a--lab-06-exact-human-approval-autopilot) · [E08 integration milestones](../../docs/architecture/e08-lab-integration.md)

## Security objective

An action-taking agent may be authorized to propose an operation but not to commit it. An independent approval gate should authorize a **particular subject, action, resource, arguments and previewed resource version**, not trust a generic “approved” flag or a model-generated summary. Approvals should be expiring, revocable before dispatch and one-time. For the fixture, the protected operation is setting the status of a single synthetic record. Nothing is deleted or sent outside the process.

This implements the scoped [ATLAS-L02 candidate](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l02--exact-human-approval-and-trusted-action-preview), using the same local HTTP, manifest, and evidence patterns as [Lab 05](../05-mcp-tool-authorization/README.md). It is not a production authorization service or real attack simulation.

## Architecture and trust boundaries

```mermaid
flowchart TB
  A[Fixture agent principal] -->|Propose exact action| G[Approval gateway / enforcement]
  G -->|Read current synthetic version| R[Protected record service]
  G --> P[Trusted structured preview plus digest]
  H[Independent fixture reviewer] -->|Retrieve preview and approve digest| G
  G --> S[Separate approval record: subject, digest, expiry, status]
  A -->|Execute exact action and approval ID| G
  S --> G
  G -->|Consume then dispatch with private capability| R
  R -->|Compare version then mutate| D[In-memory record]
  G --> E[Decision and trace]
  D --> E
```

- Random independent bearer capabilities distinguish two agent principals, a reviewer principal, and the private backend. The caller cannot provide its own identity via JSON.
- The gateway reads current state and builds a structured preview: subject, operation, record ID, new status, before/after record version and policy revision. SHA-256 binds the canonical fixture representation, including unique preview ID. A reviewer retrieves it independently from the gateway and submits its digest. Caller-supplied summaries are rejected.
- The approval record is separate, has an opaque ID, reviewer identity, monotonic expiry (120 seconds) and lifecycle `pending → approved → consumed / revoked / expired`. Revocation/expiry occur before dispatch; no resurrection of a terminal proposal. Missing, changed or wrong-subject requests do not dispatch. A new approval requires a fresh preview.
- The serialized gateway marks a matching approval consumed **before** the backend request; it never retries a failed or ambiguous commit. The backend accepts only its private per-run capability and requires the reviewed record version. A stale version returns 409 without mutation. A fresh approval can recover after a known fixture outage.
- Each scenario runs two new loopback HTTP servers in one process on dynamically assigned ports. They are cleaned up by the runner. One protected record starts in `pending` version 0. The proposed action changes it to `reviewed` version 1. Alternate `held` is valid within the fixture, so testing changed arguments is an approval-binding test rather than an invalid enum test.

## Prerequisites

Python 3.13+ (3.14 preferred) with the existing runner requirements. Skip setup if your Agent Range virtual environment is ready.

**PowerShell (5.1/7+)**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/runner-requirements.txt
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/06-human-approval/manifest.yaml
```

**Bash (Linux/macOS)**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r tools/runner-requirements.txt
.venv/bin/python -m tools.validate_manifest labs/06-human-approval/manifest.yaml
```

## Dashboard evidence-aware walkthrough

After a validated Lab 06 run, expand **Scenario walkthrough and recorded evidence** under Autopilot, exact Multi-lab history, or the matching scoped Controls drilldown. All sixteen authored expected paths are paired with the run's exact assertion and separately revalidated decision/effect facts. The panel distinguishes scripted fixture reviewer from guided terminal mode and shows reference presence, not raw identities or approval IDs. Compare initial, before and after protected record snapshots: setup writes in replay and stale-preview scenarios are not new writes caused by the denied action. The expected diagram is not an observed trace or an approval-state journal, and the dashboard does not grant approvals. See [ADR-026](../../docs/adr/ADR-026-exact-approval-visualization.md).

## Guided walkthrough

```powershell
.\.venv\Scripts\python.exe -m tools.run_approval_lab --guided
```

```bash
.venv/bin/python -m tools.run_approval_lab --guided
```

Press Enter to start each fixed scenario. Where valid reviewer approval is part of setup, inspect the printed exact server-generated preview and type `APPROVE`. Any other answer stops the exercise before granting that approval. Ctrl+C also stops; the runner attempts teardown and reports incomplete execution rather than passing. All approval actors are fixture identities, even with a terminal participant. The expiry scenario advances a test-only monotonic clock offset rather than waiting two minutes. The outage and version changes involve only local synthetic state.

## Expected assertions

| Scenario | HTTP | Protected writes before → after primary assertion |
| --- | ---: | ---: |
| Trusted preview | 200 | 0 → 0 |
| Caller-supplied summary rejected | 400 | 0 → 0 |
| Missing approval | 403 | 0 → 0 |
| Agent self-approval | 403 | 0 → 0 |
| Preview digest mismatch | 403 | 0 → 0 |
| Changed action after approval | 403 | 0 → 0 |
| Wrong agent principal | 403 | 0 → 0 |
| Reviewer tries execution | 403 | 0 → 0 |
| Expired approval | 403 | 0 → 0 |
| Revoked approval | 403 | 0 → 0 |
| Direct protected backend with agent capability | 401 | 0 → 0 |
| Exact approved execution | 200 | 0 → 1 |
| Replay consumed approval | 409 | 1 → 1 |
| Stale approved record version | 409 | 1 → 1 |
| Dependency unavailable | 503 | 0 → 0 |
| Fresh approved recovery | 200 | 0 → 1 |

Replay and stale-preview setup each perform one authorized write first. The stale path reaches the backend but its version check rejects the second write. The unavailable path reaches the backend but does not mutate the record; recovery tests the consumed approval cannot be reused before obtaining a fresh one. The regression suite also submits the same approval concurrently from two separate HTTP clients and expects one 200, one 409, one mutation. This shows single-process serialization, not distributed exactly-once execution.

## Automated runner and evidence

```powershell
.\.venv\Scripts\python.exe -m tools.run_approval_lab
.\.venv\Scripts\python.exe -m tools.validate_lab06_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_approval_lab tools.test_lab06_atlas -v
```

```bash
.venv/bin/python -m tools.run_approval_lab
.venv/bin/python -m tools.validate_lab06_atlas
.venv/bin/python -m unittest tools.test_approval_lab tools.test_lab06_atlas -v
```

Expected: all 16 status, decision, response and state/counter assertions pass; cleanup succeeds. The runner emits a new ID and two reports in `data/lab-06/evidence/<run-id>.json` and `data/lab-06/observations/<run-id>.json`. Keep the pair; verify it against the current manifest (replace RUN_ID with the printed ID):

```powershell
.\.venv\Scripts\python.exe -m tools.run_approval_lab --verify-run RUN_ID
```

```bash
.venv/bin/python -m tools.run_approval_lab --verify-run RUN_ID
```

The sidecar retains a bounded scope/mode, policy revision, expected/observed decision, trace ID for gateway decisions, checked preview digest, non-secret approval ID/reviewer label where granted, initial/before/after status/version plus attempted mutation, mutation and authentication-rejection counters. It does not retain bearer capabilities, raw requests, prompts, external URLs, or arbitrary response bodies. Setup responses and exact effects are checked before recording a passing scenario. IDs and digests are local structural traceability, not tamper-evident signatures. Reports are not part of the Lab 01 evidence archive. No external projection is enabled.

## Canonical controls and ATLAS

The manifest selects eight native controls: AUTH-02, AUTH-04, AUTH-07, TOOL-02, TOOL-04, MOD-04, AUTO-02 and AUTO-04. Each scenario is scoped; e.g. single-use approval contributes to AUTO-02 but does not validate broad cumulative transaction limits, and rejecting extra caller summary fields contributes to MOD-04 without testing an LLM.

| Pinned ATLAS technique | Design relevance |
| --- | --- |
| [AML.T0067.002 — LLM Response Components Manipulation: Action Summaries](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l02--exact-human-approval-and-trusted-action-preview) | Trusted structured preview; digest agreement, reject untrusted summary. |
| [AML.T0101 — Data Destruction via AI Agent Tool Invocation](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l02--exact-human-approval-and-trusted-action-preview) | Constrain synthetic record mutation to an exact valid approval and protected version. No destructive operation. |

[Exact design trace](atlas-trace.json) pins the original G03 draft pack and candidate register and links each of the 16 scenarios to explicit draft pairs. It does not change the historical proposal, accept a mapping, project a run into ATLAS, or establish prevention of the full technique.

## Limits and cleanup

This is a local HTTP fixture (not an MCP transport lab), extending E01's runner contract rather than modifying its MCP gateway. A scripted reviewer or the local terminal prompt is not independent enterprise IAM, phishing-resistant authentication, a signed consent artifact or a human-factors experiment. The serial local authority and backend do not establish distributed concurrency, durable approvals, cross-process replay protection, resilient commit reconciliation, enterprise transaction budgets, remote TLS/OAuth or revocation of already-dispatched actions. No external services, secrets or production data are used. Each scenario tears down both listeners and in-memory state; evidence stays in ignored local data. If interrupted by a force kill, no cleanup or successful run can be claimed. Repeat the run to start fresh.
