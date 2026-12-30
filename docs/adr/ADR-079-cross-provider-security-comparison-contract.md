# ADR-079 — Cross-provider controlled security comparison contract

- Status: Implemented (H04.5a; comparison contract only)
- Date: 2026-12-29
- Extends [ADR-039](ADR-039-model-gateway-provider-contract.md),
  [ADR-041](ADR-041-offline-synthetic-model-provider.md),
  [ADR-049](ADR-049-synthetic-workload-acceptance.md),
  [ADR-058](ADR-058-bifrost-workload-acceptance.md) and
  [ADR-078](ADR-078-real-upstream-controlled-acceptance.md).

## Decision

Implement a small dependency-free, trusted-host-only
[comparison contract](../../tools/model_security_comparison.py). Six closed
profiles distinguish no model, in-process synthetic, LiteLLM synthetic,
Bifrost synthetic, commercial Cohere canary and general DIY vLLM. These are
existing implementation paths, not a discovery mechanism or enabled routes.
The catalog is a planning inventory, with fixed enforcement points, meter
and observation semantics, known capability gaps and explicit applicability.
Run `python -m tools.model_security_comparison` to print the versioned JSON
catalog. It does not access authority storage, network, provider or keys.

Shared assertions compare independently sampled **per-operation deltas** in
durable request debits and profile-specific effect counts, plus a normalized
decision/release outcome. Denials before admission require zero additional
debits and effects; authorized/recovered requests require one of each.
A bounded outage, wrong peer or missing joined credential withholds output
but retains the admitted request debit with zero observed application effects.
The evaluator binds the typed observation to the exact profile and case,
rejects different counter semantics, non-integer/negative/overflow values and
unknown outcomes, and never embeds unrecognized inputs or arbitrary errors.
Missing observations are unavailable, not zero. No observation means not
assessed. Nonapplicable cases (e.g. network outage in offline fixture) are
not applicable, not passes; an observation for a nonapplicable case is invalid. A controlled match describes only the narrow
assertion, not a provider security score or runtime qualification.

| Path | Independent effect source | Meter / additional observation |
| --- | --- | --- |
| Disabled | No invocation planned | None; existing offline default regression |
| Offline synthetic | Local fixture counter | Byte units, no network or authentication service |
| LiteLLM synthetic | Successful upstream dispatch counter | Byte units; all failed upstream attempts not counted |
| Bifrost synthetic | Successful upstream dispatch counter | Byte units; separate upstream HTTP attempt counter |
| Commercial Cohere | Peer application request counter | Native context/usage + integer microUSD; connection attempts separately |
| General DIY vLLM | Peer application request counter | Native context/usage, zero API fee; connection attempts separately |

Gateway counters are cumulative within an unchanged epoch and same owned
generation; subtract adjacent independent snapshots only. Real trial cases
use separate pristine, owner-reviewed generations, with no inherited debit.
The gateway recovery case uses the same generation; real recovery requires a
fresh reviewed generation and must not erase historical debit. Do not compare
fixture byte units against native token counts, or count zero successful
dispatches as proof of zero network attempts. Native capability limitations
(e.g. LiteLLM privileged service key versus Bifrost's controlled virtual-key
probes) must remain visible rather than assuming parity.

The contract does not authenticate report origin, prove scope provenance,
validate continuity, independently obtain observations or accept arbitrary
reports as proof. The trusted harness must establish matching identities,
scope/route/generation, fresh observations, valid epochs, actual effects and
authority retention before projection. Subsequent increments own explicit
cross-provider trials, broader direct-bypass/egress, concurrency, budget
amounts, settlement, authority history, sanitization and comparative reports.
No aggregate pass or qualification is exposed. Do not use this module in
the admission path, settings, evidence approval or production runtime.

## Validation and consequences

Regression cases exercise closed profile/case binding (including the same
counter shape across gateways), differing meter and attempt semantics,
missing/invalid observations, effect mismatches, redaction, no side effects
from the catalog, and actual offline synthetic SQLite/counter deltas.
Existing controlled LiteLLM and Bifrost loopback HTTP/authority trials and
commercial/general DIY TLS/ledger trials exercise the new contract using
their independently sampled counts. Bifrost and LiteLLM remain independently
tested; no claim of actual Docker or vendor behavior.

Linux x86-64 Python 3.13.5 (Node 24.24.0/npm 11.21.3), exact pinned dependencies: 1144/1153 regressions (336 tools, 732 backend, 85 frontend; nine skips, zero failures/errors). All eight non-Docker gate components passed across the initial workspace run and targeted reruns: the initial aggregate report failed only because the UV-created environment lacked pip; after installing pip, the exact dependency-consistency check passed, and the final updated tools suite passed independently. Backend, frontend build/tests and packaged ASGI smoke passed in the initial run; no single all-green final aggregate report. Existing Vite large-chunk and Starlette TestClient warnings remain. Local Python 3.14, Docker, actual provider, private-network and Windows ACL qualification unavailable; hosted baseline retained.

H04.5b is next; H04.5a does not close H04, qualify a gateway, approve
credentials or enable model use. H05 configuration and management remains
separate. The baseline still requires no LLM. See the
[validation backlog](../validation-todo.md#h03h05--i08--optional-live-model-provider-acceptance).

H04.5e2 ([ADR-088](ADR-088-cross-gateway-credential-and-portable-evidence.md))
adds explicit candidate service/admin/owner integrity gaps and controlled
portable projection regressions; private scope-bound diagnostics are not
portable reports. No actual qualification or authority semantics change.

H04.5f ([ADR-089](ADR-089-cross-provider-regression-report.md)) reconciles the
fixed named controlled regression witnesses without changing the original
case evaluator or inheriting qualification.
