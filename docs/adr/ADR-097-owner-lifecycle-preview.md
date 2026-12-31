# ADR-097 — Owner lifecycle preview is not execution permission

- Status: Implemented (H05c1a, controlled read-only review)
- Date: 2026-12-31
- Extends ADR-009, ADR-047/056, ADR-088, ADR-092–096.

## Decision

Subdivide H05c1 into a read-only owner preview followed by an explicit durable
operation record and confirmation boundary. The trusted host caller selects the
existing H04 registry, H05 canonical desired store, and independent scope.
Require a fixed action (apply, restart, rollback) and a bounded exact expected
desired revision. There are no arbitrary commands, resource selectors, provider
targets, generation IDs, real upstreams, credentials or portable plan imports.
The local nonroot POSIX ownership boundary is unchanged; no dashboard endpoint,
remote access or Windows ACL claim.

For apply and restart require the current desired synthetic opt-in, registered
provider match, protected canonical association, exact sealed generation, and
current approval including the H04 mount/owner checks. Apply is only the first
start of the existing registered generation: lease unreserved, exact namespace
empty, existing H04 preflight including foreign network-overlap denial. Both operations also deny an independently reserved
daemon slot in the same H04 registry, even with empty foreign inventory. Restart
is review of explicit recreation of the same current approved generation:
reserved lease, all fixed containers/networks present and ownership/boundaries
verified, service metadata running or stopped (unknown/intermediate denied).
Container HEALTHCHECK state is not control readiness. Restart may entail
downtime; no actual restart or rollback is provided in this increment.

Resolve desired intent in a read-only transaction before queries, then hold the
existing nonblocking registry lock and SQLite query-only transaction through
pinned daemon inventory and the subsequent desired/authority transactions.
Recheck current scope/registry DB/root provenance, exact row/provider/generation/
lease, desired root and DB identities, private store binding and revision,
then verifiably compare canonical enrollment bytes under the existing strict
profile review. Apply the original monotonic freshness ceiling at the final
review; no historical observation replay. Retain private in-process exact
registered identity, desired DB identity, canonical association, resource IDs and
captured tick for future host-side work; never emit these in the summary.
Preview is not a transferable permit or portable evidence. No persisted preview,
operation ID, write, lease, approval, budget, model invocation or Docker mutation.
The public result only says reviewable_not_authorized, fixed action and
transition, desired revision, gateway, downtime, null applied revision,
not_recorded operation, blocked execution and not_assessed qualification.
Denials expose fixed reasons only.

Disabled intent blocks launch/restart in this increment; it does not establish
absence nor revoke or remove running resources. Explicit disable/cleanup and
provider rotation need their own H05c effect-boundary review; the existing
H04 terminal stop remains available to the authorized host even if an approval
has been revoked. No automatic stop, adoption or lease clearance. Rollback is
always denied because no H05 applied history exists; do not derive a rollback
target from registered generation or desired audit alone. A future rollback
requires a freshly reviewed sealed generation, not restoration of revoked
credentials or budget/approval history.

H05c1b must introduce protected durable operation history and exact confirmation
before any effect, including explicit binding to a recomputed fresh plan and
sealed generation, one-shot operation ID and retained audit/replay denial. H05c2
must revalidate at the execution boundary and handle interrupted effects under
the shared coordinator; review cannot make independently mutated Docker state
atomic or prove safety against a malicious trusted host owner.

## Controlled acceptance

Eighteen focused cases, 71 combined regressions, actual protected local
SQLite/role fixtures and controlled Docker inventory. Both providers, closed
read-only apply and restart, no inference of applied state, offline/rollback
denial before daemon query, bad actions/revisions, unsupported platform,
reserved/unreserved mismatch, revoked and disabled intent, unsealed/missing
enrollment, alternate selection, coordinated role-key substitution, changed
intent and identical DB replacement after capture, approval revocation during
capture, busy registry, partial/unknown deployment, stale/negative/NaN elapsed,
wrong daemon, neighbor overlap, retained neighboring lease without resources and fixed CLI denial. No real Docker,
provider, paid inference, deployment effect or runtime qualification.

Separate-process CLI smoke on a fresh offline scope: apply/restart returned
selection_disabled, rollback returned rollback_history_unavailable, all with
exit status one and blocked execution; no operation file or Docker query.

H05c1b1 [ADR-098](ADR-098-protected-model-operation-journal.md) adds protected unreviewed draft/abandonment history. No preview import, confirmation or effect. H05c1b2 joins a fresh exact preview to the operation record.

H05c1b2a [ADR-099](ADR-099-exact-private-operation-review.md) adds the explicit v2 journal upgrade and exact fresh private reviewed witness. This is not confirmation or runtime authorization; H05c1b2b and H05c2 remain separate.

H05c1b2b [ADR-100](ADR-100-explicit-owner-operation-confirmation.md) adds the explicit v3 phase upgrade and fresh exact one-shot owner confirmation. Confirmed records remain non-effecting; H05c2 must revalidate independently at effect entry.
