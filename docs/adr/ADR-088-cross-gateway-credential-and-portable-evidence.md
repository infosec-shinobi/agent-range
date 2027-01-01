# ADR-088 — Cross-gateway credential boundaries and portable evidence

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-30
- Extends ADR-045, ADR-052, ADR-054, ADR-058, ADR-079 and ADR-087.

## Decision

Complete H04.5e2 with protected nonroot POSIX staging and actual loopback HTTP
trials using independently generated service keys for two distinct scopes:
LiteLLM/Bifrost, LiteLLM/LiteLLM and Bifrost/Bifrost. Parameterize existing
gateway-shaped test fixtures only; there is no production gateway change,
vendor start, upstream network access or new default.

Test one-sided foreign role-file substitution and restore, exact key-role
layout, no inherited sentinel credentials/config, and sanitized host verify
output. Confirm workload bearer cannot call a service directly; gateway and
upstream credentials (including neighbor scope credentials) cannot invoke
Range ingress, with no additional debit/dispatch. Direct foreign/wrong-role
gateway/upstream attempts reach their test endpoints, but must not perform
upstream work. With independently sampled read-only usage and peer counters,
authorized ingress increments only its own debit/dispatch. Revoke exact
configuration and verify stale workload denies, historical debit remains,
neighbor remains unaffected.

### Explicit differences and limits

- LiteLLM candidate ingress holds the native master key; Bifrost candidate
  renderer separates the inference virtual key from a generated administrator
  password, disables direct upstream keys and declares a narrow provider/model
  binding. These are configuration observations, not live vendor admin tests.
- If a trusted service credential can directly reach the matching private
  fixture service, successful inference is possible without a Range debit;
  direct upstream use also survives Range approval revocation. Native
  service revocation and real Docker/network reachability/egress remain
  separate operator acceptance gates, not equivalent to workload revocation.
- Coordinated same-format replacement of both copies of a gateway credential
  by the trusted host owner passes role consistency checks. Unlike sealed
  real-profile slots, the gateway bundle's matching copies are not an
  immutable cryptographic binding to the staged generation. The protected
  host owner remains trusted; record this capability gap, do not claim
  tamper-proof storage or Windows ACL qualification. If owner-side integrity
  is required, design a migration/rotation policy in H05 rather than
  silently treating existing staged bundles as sealed.
- The LiteLLM upstream fixture measures successful dispatches, not all
  attempts; Bifrost native admin and storage probes remain unqualified.
  No live provider/account or actual host-wide egress assertion.

## Evidence boundary

The existing comparison contract is the portable projection boundary, not
the scope-bound private operator diagnostic reports. Test exact closed
schema for every profile, even disabled and malformed observations, private
scope/generation/route/epoch identifiers and arbitrary outcome/source/data
sentinels never reflected. Exercise actual gateway successful samples,
offline runner and both controlled real TLS report paths. Capture generated
real bearer/key/review binding/slot path/scope/generation in test memory and
assert they are absent from report output, along with existing fixed prompt,
response and endpoint sentinels. No raw private report or fixture response
is portable evidence; no arbitrary report import, qualification inference,
or score. H04.5f owns coverage reconciliation and reporting.

## Validation

- 39 focused gateway HTTP and comparison checks passed; 22 focused
  gateway credential/comparison/real acceptance checks passed.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e4dec24: 1171/1180 regressions (363 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional gateway credential executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Prior exact H04.5e1 hosted run 52760954605: all six required jobs passed,
  both Windows shells tools 359 run/71 skips and backend 732 run/116 skips,
  zero failures/errors. Context and retirement cases passed; historical
  Windows fixture investigations remain open; macOS advisory unscheduled.

H04.5e 2/2, H04.5 5/6 controlled implementation; H04.5f next.

Exact H04.5e2 hosted run 52780697079 passed all six required jobs; both Windows tools 363 run/74 skips and backend 732 run/116 skips, zero failures/errors; MCP/context/approval/retirement/containment groups each shell 75 passed/two skipped, no root-cause claim or required-gate waiver; macOS advisory unscheduled. [ADR-089](ADR-089-cross-provider-regression-report.md) delivers H04.5f.

H05a1 [ADR-090](ADR-090-scoped-model-management-intent.md) leaves this
limitation unchanged. The [H05a3 plan](../architecture/h05-model-gateway-management.md)
requires explicit integrity design, fresh sealed staging and compatibility
review before managed apply/restart; no silent sealing of legacy bundles.

H05a3a [ADR-092](ADR-092-canonical-model-authority-join.md) implements the
canonical registered authority join but explicitly retains blocked_unsealed.
A controlled test reproduces coordinated key-copy replacement passing legacy
role checks; no managed eligibility. H05a3b/c own fresh sealed staging and
managed verification before apply/restart.


H05a3b [ADR-093](ADR-093-generation-bound-gateway-bundle-seals.md) adds explicit
fresh sealed staging and standalone exact-byte verification for both candidates.
Paired key replacement is denied by the sealed check; legacy H04 consistency
remains unchanged. Managed lifecycle verification/rotation acceptance is H05a3c.


H05a3c [ADR-094](ADR-094-joined-sealed-gateway-verification.md) integrates the sealed check into the canonical current registered candidate join with strict expected revision, controlled cross-provider rotation and retained charges. Legacy unsealed observation is blocked; explicit verification denies. Managed effects and actual runtime qualification remain separate.

H05c1a [ADR-097](ADR-097-owner-lifecycle-preview.md) requires strict canonical
current approved seal and exact scoped inventory for a read-only lifecycle
preview; coordinated credential-copy substitution still denies. No runtime
network isolation, native revocation or execution permission is inferred.

H05c1b2a [ADR-099](ADR-099-exact-private-operation-review.md) adds the explicit v2 journal upgrade and exact fresh private reviewed witness. This is not confirmation or runtime authorization; H05c1b2b and H05c2 remain separate.

H05c1b2b [ADR-100](ADR-100-explicit-owner-operation-confirmation.md) adds the explicit v3 phase upgrade and fresh exact one-shot owner confirmation. Confirmed records remain non-effecting; H05c2 must revalidate independently at effect entry.

H05c2a [ADR-101](ADR-101-private-effect-entry-and-uncertain-claim.md) adds the explicit v4 phase upgrade and a private lock-held fresh witness/uncertain claim context, without effects. H05c2b1a [ADR-102](ADR-102-shared-lock-held-h04-start.md) extracts the shared lock-held H04 start with exact registry identity and lease checks; it preserves legacy profile validation and does not claim sealed integrity. H05c2b1b owns held sealed revalidation and the explicit write transition, H05c2b2 managed apply and H05c2c independent reconciliation.

H05c2b1b [ADR-103](ADR-103-held-sealed-claim-start.md) adds the held sealed claim start and explicit registry write transition without reopening the approval writer. Exact pre-effect seal checking narrows the legacy integrity gap, but native runtime and transient filesystem replacement remain unqualified. No public managed apply yet.

H05c2b2 [ADR-104](ADR-104-explicit-owner-managed-first-apply.md) exposes an explicit trusted local first apply bound to the sealed confirmed claim. Closed attempt outcomes never infer applied state, disclose raw observations, or qualify actual provider operation.

H05 follow-up: [ADR-093](ADR-093-generation-bound-gateway-bundle-seals.md) and [ADR-094](ADR-094-joined-sealed-gateway-verification.md) introduce staged generation seals; [ADR-105](ADR-105-read-only-claim-reconciliation-preview.md) requires sealed review equality for claim reconciliation but does not attest running image contents or defeat trusted host/daemon drift. Actual native/runtime acceptance remains outstanding.

[ADR-106](ADR-106-explicit-owner-adoption-history.md) adds explicit historical owner adoption after independent double matching inventory and pinned sealed staging checks. This is not proof of claim-to-lease causality, running image attestation or current control effectiveness; actual qualification remains open.
