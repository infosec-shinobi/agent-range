# ADR-095 — Independent registered gateway deployment inventory

- Status: Implemented (H05b1; controlled host-side read-only observation)
- Date: 2026-12-30
- Extends ADR-008, ADR-047/056 and ADR-094.

## Decision

Add an explicit trusted local `tools.observe_model_deployment` command and
in-process capture model. Independently resolve the expected scope and the
existing fixed per-account H04 registry (default owner home path; optional
trusted terminal path for a selected registry). Require the existing nonroot
POSIX boundary before opening it. Under its existing nonblocking lock, hold a
SQLite query-only read transaction and validate the exact scope row. Do not
create or repair state. A valid registry with no row is unregistered; missing,
malformed, busy or inaccessible registry is unavailable, not empty inventory.
Neither condition constructs the Docker adapter.

For a registered row alone, instantiate the existing pinned host Engine
adapter and verify supported Linux Engine 28+ and the registered daemon
binding. Reuse the H04 fixed project container/name filters, exact
generation/provider/lease labels, network identity and membership, role
mount/boundary checks and final daemon identity check. No arbitrary endpoint,
container, command or user-supplied generation. Only fixed info/list/inspect
queries, no compose, mutation, probe, model call or authorization change. The
capture intentionally does not check desired state, active approval, role
files or availability of the authority database; observed resources must not
be hidden when an approval is revoked, intent disabled or a host profile
disappears. Registry metadata is not current authority validation, an applied
configuration, or proof of ownership outside the selected project.

Private in-process identity retains registry root/DB device, inode and path,
exact scope, provider, generation, lease, registered root/authority binding,
daemon and project plus bounded matched container and network IDs. Private
objects have non-field repr; do not serialize/import captures and do not send
these identifiers to the browser or portable evidence. H05b2 must compare
this exact private provenance to the independently resolved canonical owner
join and never accept a prior summary as evidence. Current registered
generation is not proof that an apply completed.

## Closed projection

Use schema version 1, separate registration (registered/unregistered/
unavailable), registered gateway or null, reservation status, inventory
result (observed/not_registered/conflict/unavailable/stale), freshness,
UTC capture start, source, coverage, four fixed service roles and three fixed
network roles. Both qualification and control effectiveness are not_assessed.
Empty means the exact verified project has no matching containers/networks;
partial means some expected resources missing; complete means all fixed roles
present, not healthy or actually qualified. A reserved lease without resources
remains reserved, even if inventory is empty. An identity mismatch or known
H04 ownership/boundary conflict yields unknown for every resource rather than
a partially trusted success. Transport, unsupported engine, malformed
inventory/state and registry failures are unavailable, with no raw error
details. Container state maps to running/stopped/absent/unknown; Docker
HEALTHCHECK metadata maps independently to healthy/unhealthy/starting/unknown
(only running containers). This is not a live native health probe or proof of
control effectiveness. No host-wide orphan search or image provenance claim.

Use the H02 30-second freshness ceiling measured by in-process monotonic
elapsed time from the start of capture, including query duration. Rereads do
not refresh time; wall-clock rollback cannot extend it. Stale successful
inventory hides all resource states and coverage, preserving the original
timestamp. Metadata describes the registration at capture time, not a live
subscription; future joins must capture/revalidate current identity. No persisted
observations, replay/import mechanism or automatic polling in H05b1. H05b2
will join desired/registered/observed, H05e will integrate independently
sampled service readiness and freshness.

## Controlled acceptance

Ten new cases (nine nonroot POSIX, one unsupported-platform denial), 48
combined deployment/binding/observation regressions. Real protected registry
SQLite and controlled project-filter-aware FakeEngine for both providers;
registered unreserved empty, complete, partial, stopped, unhealthy/starting,
network-only, reserved empty, stale and slow capture, disabled/revoked/missing
authority still observed, neighbor filtering and same-project name collision,
wrong daemon/provider/generation/lease, wrong mount/network membership,
invalid state, unavailable daemon, busy/corrupt/missing/unregistered registry,
closed redaction, resource identity and no mutations. Actual native Docker
inventory, race behavior against independently changed Docker resources,
Windows ACL and live readiness/qualification remain open. No additional
Docker permission is granted to the dashboard. Managed apply remains blocked.

H05b2 now composes this boundary in [ADR-096](ADR-096-joined-model-management-state.md); the joined report is not a lifecycle permit.
