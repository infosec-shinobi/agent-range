# ADR-049 — Controlled synthetic workload and effect acceptance

**Status:** H04.2d2 implementation delivered; actual Docker/LiteLLM acceptance
remains pending. H04.2 implementation complete, awaiting live validation;
H04 remains Open. H04.3 Bifrost can proceed independently. No LLM is required
by default.

## Boundaries

The standalone, registered LiteLLM candidate adds one dedicated idle
`model-workload` container in the previously reserved workload slot. It has
no bind mounts, credentials, authority, Docker socket, published ports or
gateway/upstream network membership. The existing isolated networks and
non-root, read-only, capability-dropped settings remain. The operator's
registry owns it just like the other three exact service IDs; unknown peers
still fail closed. No arbitrary agent container, code, images or endpoint
arguments are accepted. Its healthcheck only confirms the non-root probe
command, not model readiness or policy enforcement.

The upstream process now writes its own deterministic backend dispatch count
and randomly generated process epoch to a private owner-only directory on
the existing tmpfs. It is not a shared ledger or a network counter/admin
endpoint. Publish an atomic snapshot after each actual dispatch before
reporting success. A publication failure invalidates the old snapshot and
returns a fixed unavailable response (or exits if invalidation fails).
The count cannot serve as authorization or replace the ingress budget.
Process/container replacement changes the epoch; comparison across epochs
is rejected. The snapshot is deliberately ephemeral, not a durable audit
log. The host's separate SQLite approval and budget authority remains
durable. No prompt, response content, credential or destination in the
counter. Do not trust against a privileged host/Docker administrator.

The trusted terminal runner `python -m tools.run_model_workload_acceptance`
uses the exact registered scope/root/daemon/generation and holds the registry
lock during the complete trial. It checks candidate image relationship,
owned container and network IDs, and positive readiness. It accepts only an
already-approved pristine dedicated synthetic generation with one configured
agent, three request budget, at least 45 aggregate byte units, per-request
input/output limits permitting 5/10 byte units and timeout at most 15s.
It never creates, approves, rotates or resets the generation. Explicit
`--consume-fixture-budget` is required; the trial intentionally exhausts
the three requests, creates a single short-lived opaque workload identity
and retires it, including on a bounded failure when authority is available.
Do not use a real/shared lab generation or reuse a partial trial.

A fixed Docker exec command addresses only the validated workload or
upstream container ID. A workload credential is delivered over stdin,
not argv, environment, logs or role mounts. Fixed ASCII prompt, route from
the approved configuration, and 10 output byte units; only the fixed
normalized response/status is returned. The upstream count is read via
exact-ID exec of the private file; no network endpoint. Docker output is
bounded and discarded on failure. The runner correlates each actual response
with independent upstream count, epoch and durable SQLite reservation
effects; no expected result is substituted for a missing observation.

## Trial sequence

1. Verify the dedicated workload cannot connect to the two fixed internal
   gateway/upstream slots while all services report ready. These are bounded
   connection observations, not proof of all egress or host isolation.
2. Unknown credential and draft identity denied with zero reservations and
   upstream effects. Activate identity without allow policy: denied.
3. Grant exact route; first synthetic response, one reservation and dispatch.
   Remove allow policy: deny with no additional effects; explicitly restore.
4. Stop only the exact owned gateway container; after observed stopped state,
   invoke and require normalized 502/504, reservation retained, zero additional
   upstream dispatches. Start the same exact container, bounded wait for
   readiness, then invoke successfully. Verify unchanged upstream epoch.
   No blind retries. Any ambiguous stop/start or subsequent failure while
   stopped leaves the existing lease and flags operator recovery.
5. Exhausted budget denies before dispatch; retire agent, then deny again.
   Exact final ledger three requests/45 reserved byte units, two independent
   upstream dispatches. The deliberate failed gateway request is charged;
   no refund, no retry/fallback. Retained authority check after exact-ID
   container cleanup/recreation reads the same three/45 and retired identity.

The output asserts only the bounded trial; `qualification` remains
`not_assessed`. Unmeasured live isolation, host route, signature, OS/app
advisories, actual provider compatibility, scoped OIDC/OPA and commercial
providers are separate criteria. Neither an in-process fake Docker result
nor the retained ledger alone establishes container execution or historical
continuity.

## Operator acceptance (not run here)

Follow ADR-048 on a disposable Linux Docker 28+ VM; fresh Cosign verification,
local base and derived image scans, reviewed provenance, isolated host and
no sensitive data. Stage the approved synthetic example with a fresh random
generation, a dedicated scope and one agent, and set max_requests to 3,
max_total_tokens at least 45 and at least the sum of per-call limits,
max_input_tokens at least 5, max_output_tokens at least 10, timeout at most
15 seconds. Register, preflight, start and wait for all four self-readiness
states. Do not attach another agent or network. Substitute actual registered
scope/generation:

```bash
python -m tools.run_model_workload_acceptance lab-one <generation> --consume-fixture-budget
python -m tools.run_model_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment stop lab-one <generation>
python -m tools.inspect_model_acceptance cleanup lab-one <generation>
python -m tools.run_model_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment start lab-one <generation>
python -m tools.inspect_model_acceptance running lab-one <generation>
python -m tools.run_model_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment stop lab-one <generation>
```

Retain only sanitized reports; compare same registered generation before/after
recreation. If the trial fails or is ambiguous, retire/revoke as appropriate,
use guarded status/stop for cleanup, inspect the retained lease and never
restore/delete approval or registry state to obtain a fresh budget. Do not
repeat the destructive trial on that generation. Actual Docker access,
vendor execution, scan, controlled network effects and host/VPN/WSL/Desktop
qualification remain in the backlog. Earlier three-role deployments must be
stopped using the matching prior checked-in revision before this updated
four-role candidate is started; no implicit resource migration.

## Tests

Controlled Docker CLI/inventory plus genuine loopback HTTP and actual
SQLite effects; separate private counter file tests. Negative cases include
changed process epoch, reachable direct slot, ambiguous outage, missing
counter publication, invalid probe input and repeated trial denial. This
does not emulate a real pinned LiteLLM translation or establish a live
Docker network boundary.
