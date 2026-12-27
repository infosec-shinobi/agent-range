# ADR-058 — Independent Bifrost controlled workload and effects trial

**Status:** Accepted (H04.3d2 implementation; live qualification pending).
H04.3 implementation complete (9/9 milestones). H04 remains Open; real
gateways and providers remain explicit opt-ins and offline/no model remains
the default.

## Decision and scope

Reuse ADR-049's trusted registry lock, exact-ID workload, fixed synthetic
request, independently observed effects, explicit three-request budget trial,
identity lifecycle, conservative reservation and guarded outage procedure.
Do not reuse LiteLLM's provider result. The host-only
`python -m tools.run_bifrost_workload_acceptance` accepts only a Bifrost
registration, loads the Bifrost staged configuration and approval store,
and independently verifies both pinned bases and derived role inventory
(ADR-057). The separate LiteLLM command continues to reject Bifrost.
No arbitrary destination, model selector, Docker command or provider choice
is exposed. No real model, key, external network or paid inference.

Bifrost upstream publishes a private atomic snapshot of its own process
epoch, successful dispatches **and all non-readiness HTTP attempts**,
including rejected credentials, malformed routes and failed translations.
An attempt is published before processing, and a dispatch before success.
Publication failure invalidates the snapshot; missing/malformed output or
changed epoch fails the trial. The Bifrost shape is explicitly different from
LiteLLM's existing snapshot. No network counter route, durable model ledger
in the vendor, raw request or response, destination or key in evidence.
Startup non-inference discovery is not classified as an inference dispatch;
the trial compares exact attempt deltas from an initial zero-dispatch
snapshot. Unexpected attempts during the trial (including after restart)
fail closed.

### Native vendor checks

The gateway launcher exposes a fixed, trusted exact-ID exec
`acceptance-denials` operation. It validates the existing private role
files and reads both service credentials only within their original
gateway role. No admin credential is read or exported, and no service key
is placed in argv, stdin, evidence or the workload. At the fixed Bifrost
listener, make the same bounded synthetic chat request without any
credential and with the actual staged upstream key as Bearer; both must
return 401 or 403. Separately the virtual key must receive 401 or 403 from
the read-only `GET /api/governance/virtual-keys` management endpoint
(source-reviewed at
[the pinned governance handler](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/bifrost-http/handlers/governance.go)
and
[auth middleware](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/bifrost-http/handlers/middlewares.go)).
No GET of raw management output is returned, no writes, redirects,
proxies, retries, raw error or response logging. Missing endpoint, timeout,
unexpected response or HTTP 5xx is not a denial pass.

Within the same role, check the actual bounded private tmpfs, exact
rendered config and local synthetic catalog files, and private regular
SQLite config DB header. These are storage observations, not inspection
of migrated schema, actual catalog consumption, or proof of no sensitive
persistence. Return only fixed normalized outcomes. Recheck the upstream
attempts and dispatches and durable budget before continuing. Repeat
these observations after the exact gateway container is restarted,
before recovery inference; no unexpected upstream effect is allowed.

### Controlled trial

1. Require registered currently approved pristine dedicated generation,
   one configured agent, three requests, at least 45 aggregate byte units,
   fixed five input/ten output units, timeout at most 15 seconds. Confirm
   current images, network/container IDs, running health and no direct
   workload reachability to the gateway and upstream.
2. Confirm native vendor denials and local storage without issuing a
   workload credential or changing the authority. Confirm no extra attempts,
   dispatches or budget reservations.
3. Issue one bounded opaque workload credential via the shared authority.
   Unknown/draft identity and active identity without policy deny before
   dispatch; grant exact route and verify the normalized synthetic response
   (including exact model translation and expected fixture content/usage),
   one durable 15-unit reservation and one attempt/dispatch. Remove policy
   and deny; restore explicitly.
4. Stop only the exact registered gateway ID. Require observed stopped state,
   normalized 502/504, retained second reservation and no further upstream
   attempt/dispatch. Start the same ID, await all self-readiness, recheck
   native vendor denials and local storage and independent counter, then
   require one successful recovery with no extra attempt or dispatch.
5. Require budget exhaustion and retired credential denial with no added
   effects. Final exact ledger 3 requests / 45 reserved byte units, two
   additional upstream attempts and two dispatches. Never refund the
   failed inference or reset the generation. A failed trial may consume
   budget and retain the lease; retire if authority permits and explicitly
   flag ambiguous gateway restart. Never repeat this destructive trial
   on the same generation. Read-only retained check is provider-bound and
   compares budget and retired identity across cleanup and recreation.
   It requires the same current approval, not revoked/rotated history.

The report is scoped and sanitized, `qualification=not_assessed`. A local
stand-in, even with real HTTP and SQLite, is not evidence of vendor execution,
actual Docker networking, direct-key handling, or retries at the real gateway.

## Operator live acceptance (not executed)

Follow ADR-056 and ADR-057 on an isolated disposable Docker Engine 28+ Linux
VM (then Desktop where applicable); inspect actual base and derived image
IDs/provenance, verify advisory dispositions and review isolated host routes.
Use a new approved Bifrost generation satisfying the trial profile above,
never a real/shared generation; explicitly confirm fixture budget consumption.

```bash
python -m tools.inspect_bifrost_acceptance preflight lab-one <generation>
python -m tools.manage_model_deployment start lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance running lab-one <generation>
python -m tools.run_bifrost_workload_acceptance lab-one <generation> --consume-fixture-budget
python -m tools.run_bifrost_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment stop lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance cleanup lab-one <generation>
python -m tools.run_bifrost_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment start lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance running lab-one <generation>
python -m tools.run_bifrost_workload_acceptance lab-one <generation> --verify-retained
python -m tools.manage_model_deployment stop lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance cleanup lab-one <generation>
```

Investigate any unexpected status, vendor response shape, startup attempt,
SQLite permission or catalog mutation without weakening the assertions.
Review actual SQLite migration, absence of sensitive persistence, admin
positive authentication/alternate direct-key surfaces, failed-upstream
retry behavior, host/DNS/egress traffic and rotation/concurrency separately;
this bounded trial measures gateway outage and observed upstream HTTP
attempts, not all network attempts or all vendor paths. No qualification
or provider support without independent evidence. Do not prune globally,
delete the ledger or reuse a partial trial. If upgrading an existing
candidate, stop using its matching revision before rebuilding; never reuse
an earlier image lacking the new native probe or attempt snapshot.

## Regression boundary

Local controlled Bifrost HTTP stand-in, SQLite authority and exact inventory
fixtures, actual private effect file, and native HTTP probe tests exercise
scope/provider denial, policy/identity, budget, outage/recovery, exact
normalized effects, extra attempts, wrong/missing images, direct reachability,
failure cleanup and retained authority. No real vendor image execution.
