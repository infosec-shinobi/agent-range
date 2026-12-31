# ADR-096 — Joined model management state without inferred application

- Status: Implemented (H05b2; controlled host-side read-only projection)
- Date: 2026-12-30
- Extends ADR-088, ADR-092, ADR-093, ADR-094 and ADR-095.

## Decision

Expose an explicit trusted terminal command, `python -m tools.view_model_management
--registry /private/registry --selection /private/desired --scope lab-one`.
Resolve the owner-intent store and privately sample its scope-bound revision
before independently capturing the registered deployment using ADR-095. Then
reopen the registry under its nonblocking lock and query-only transaction.
Compare the current registry root and database identity, scope, provider,
generation, lease, authority root/binding, daemon and project against the
in-process capture, including registry provenance for unregistered scopes.
Any changed or unavailable provenance masks all previously captured resource
states. Apply the original monotonic freshness ceiling after the join.
No saved or caller-provided summary can enter this path.

Inside the registry lock, read the desired store transaction and compare its
private binding and revision with the original sample. Under the registered
authority transaction, compare the exact existing ADR-092 canonical record,
then check generation role bytes against the ADR-093 seal and independently
check current approval. Neither disabled intent nor a provider mismatch prevents
checking the registered generation. Enrollment, approval, role integrity,
desired revision and inventory are distinct: missing enrollment or authority
does not suppress independently observed resources; an alternate canonical
store hides its intent details. Unknown is not evidence of absence or approval.
No new paths, arbitrary generation, Docker access or model dispatch are exposed
to the dashboard. Locks are acquired in registry/desired/authority order; the
Docker inventory queries complete before the joined transactions.

## Projection and limitations

Closed version-1 management state reports desired gateway/upstream/opt-in and
revision (canonical, local-only, conflict or unavailable), registration and
lease, canonical binding, registered approval, bundle integrity, intent relation,
revision check, observed fixed role/network inventory and provenance, and fixed
drift codes. Provider match is only a comparison of intent to the registered
provider, never convergence. An unsealed legacy bundle may have a current
approval but is not verified. Applied state is always not_recorded with a null
revision until H05c supplies durable explicit operation history. Disabled intent
does not automatically stop running resources, and no repair, apply, restart,
rollback, enrollment, approval or budget mutation occurs. H05c must revalidate
all prerequisites at the actual effect boundary; this report is not a permit.

The sample is neither atomic with external Docker mutations nor a defense
against a malicious host owner. Native health, live Docker, vendor runtime,
network isolation and control effectiveness remain separately unqualified.
Unsupported owner-storage platforms fail closed; no Windows ACL claim.

## Controlled acceptance

Fourteen new local tests cover offline/unregistered, both providers, exact
read-only state and redaction, provider mismatch, disabled/revoked/missing
authority, alternate store, coordinated credential-copy substitution, unenrolled and unsealed, revision changes, lease
and generation races, unregistered-to-registered race, neighbor registration
and stale/partial observations, and unsupported platform denial. Use actual
local owner stores and a controlled project-aware Docker fixture; no live
provider, engine, paid inference or dashboard lifecycle access.

A separate-process terminal smoke check returned revision zero/no model,
unregistered and applied not_recorded for a fresh scope; invalid scope returned
only the fixed denial and exit status one.

H05c1a adds [ADR-097](ADR-097-owner-lifecycle-preview.md), a strict fresh owner review; the H05b report remains non-authorizing and cannot be imported as a preview.
