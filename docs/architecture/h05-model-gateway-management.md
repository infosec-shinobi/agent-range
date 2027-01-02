# H05 — Model gateway configuration and management

H05 integrates management without inheriting runtime qualification. H02 and
H04 remain awaiting live acceptance. C07 ([ADR-009](../adr/ADR-009-safe-service-provisioning.md))
provides the owner/operation/ownership design; H02 ([ADR-008](../adr/ADR-008-service-observation-contract.md))
provides the independent observation semantics; H03/H04 own routing,
approval, credentials, budget, deployment and provider-specific enforcement.
H05 is not a new inference or Free Lab authority; I08 remains separate.

## Staged delivery

| Increment | Status | Scope and acceptance |
| --- | --- | --- |
| H05a1 | Implemented (pure contract) | [ADR-090](../adr/ADR-090-scoped-model-management-intent.md): scope-bound closed selection, explicit synthetic opt-in, revision precondition, no effects; reject foreign scopes and arbitrary fields. |
| H05a2 | Implemented (local POSIX owner store) | [ADR-091](../adr/ADR-091-protected-model-selection-store.md): protected local owner intent store; explicitly authorized scope resolution, independent revision CAS, durable audit, read-only default; corruption, collision, restart and concurrent edit tests. No H04 ledger or registry mutation. |
| H05a3 | Implemented (3/3) | Bind reviewed staged H03/H04 route configuration and precise capability eligibility to desired revision and trusted authority/root identity; separate host-only real profile review, no gateway routing of real upstreams or browser secrets. Decide explicit sealed gateway bundle migration/rotation before any automated apply. |
| H05b1 | Implemented | [ADR-095](../adr/ADR-095-independent-gateway-deployment-inventory.md): read-only exact registered generation, lease/provider/daemon and project inventory; missing, partial, stale, conflict, unregistered and unavailable states; closed output, no private identity disclosure. |
| H05b2 | Implemented | [ADR-096](../adr/ADR-096-joined-model-management-state.md): joined desired, canonical registration, approval/seal and independently observed state; private exact provenance and revision/generation drift, disabled intent vs running deployment, stale and neighbor isolation; applied history not yet recorded. |
| H05c1a | Implemented | [ADR-097](../adr/ADR-097-owner-lifecycle-preview.md): fixed owner review, revision CAS and exact private registration/selection/inventory/approval/seal recheck; first apply or same-generation restart preview only. Disabled intent and unrecorded rollback deny. No execution permit. |
| H05c1b | Implemented (2/2; subdivided below) | Protected durable operation record and explicit fresh exact confirmation, fixed action and one-shot operation identity, revision/plan/authority binding, retained audit, no effects. |
| H05c2 | Implemented (3/3; subdivided below) | Explicit host orchestration with shared coordinator, existing H04 pinned registry and lease, validated sealed staging, exact inventory and conservative interrupted-operation reconciliation. No automatic retry, lease deletion or ledger reset. |
| H05c3 | In progress (1/3; subdivided below) | Explicit nonadoptable-claim recovery, restart and rollback tests with retained authority, charges and revocation; rollback is a newly reviewed configuration/generation, never restoration of revoked state or old credentials. |
| H05d1 | Planned | Scoped local read-only dashboard view with separate desired/applied/observed/qualification labels and capability gaps; local origin checks, closed responses and no private payloads. |
| H05d2 | Planned | Typed selection/preview and explicit owner confirmation; dashboard cannot access Docker socket, native management endpoints, raw keys or agent routes; preserve C07 boundaries and existing application settings. |
| H05e1 | Planned | Integrate per-service H02 observations and H04 candidate probes, independent deployment and readiness, explicit coverage and fresh/stale/error tests across scopes. |
| H05e2 | Planned | Controlled cross-provider management/effect, interruption, concurrency, credential, retention and redaction regression acceptance; separate actual Docker/Desktop/vendor/operator checks, record gaps, no readiness or effectiveness inference. |

H05a–e are the five parent increments; subdivisions do not modify the
formal roadmap count. Start with synthetic candidate selection only.
No model is the default. The offline reference fixture remains a separate
explicit H04.1 host test. Real paths are separately reviewed host executions,
not gateway upstream fallbacks; a future management view may describe them
but must not bypass one-shot review/admission or imply gateway compatibility.

## Authority boundaries

- Intent revision is not approval generation, deployment lease, observation
  generation, route policy or authorization. Absence of intent cannot prove
  absence of runtime. Configuration changes never erase charges or revoke
  credentials implicitly; an explicit owner operation is needed.
- The H04 registry has one durable authority binding/root per scope, exact
  provider and generation, and one live lease per daemon. A switch requires
  verified stop/cleanup and a separately staged fresh generation, not a new
  authority root or reuse of a revoked generation. Preserve existing v1/v2
  registry compatibility and uncertain leases. Never treat the H02 registry
  as the H04 deployment owner or the global retention settings as scope owner.
- ADR-088 demonstrates coordinated replacement of matching gateway key copies
  is not sealed. H05a3 must design an explicit versioned owner-side integrity
  policy (private generation-bound commitment over exact role material,
  authoritative binding, verification before apply and restart, fail closed
  on mismatch), review migration and cross-platform limits, and test copy,
  replacement and rotation with retained history. Existing bundles must not be
  silently blessed from current bytes; require explicit fresh owner staging
  and rotation for managed use. Do not expose hashes of key material or
  claim resistance to a trusted owner who can rewrite the authority itself.
  H05a implements joined seal verification; H05 automated lifecycle remains
  blocked until explicitly implemented and validated in H05c.
- Windows can exercise pure selection logic; H04 protected POSIX staging and
  Windows ACL qualification are separate. macOS advisory remains nonblocking.
- Portable evidence remains the H04.5 closed projection, not management
  state or raw inventory. None of this establishes actual readiness.

## H05a1 contract

The host resolves the expected scope before parsing bytes. The strict
version-1 edit has exactly six keys: schema_version, scope_id,
expected_revision, gateway, upstream, opt_in. Only none/null/false,
litellm/synthetic/true and bifrost/synthetic/true are valid combinations.
Scope IDs follow H03 syntax; revision is a bounded safe integer; no endpoint,
route, approval generation, credential, file, command or observation fields.
The pure default and sanitized selection summary describe desired intent only.
There is no API, persistence, authentication, CAS execution, launch or
observation in H05a1; subsequent increments must enforce them explicitly.

## H05a2 terminal owner workflow

Use a dedicated new private root outside existing H04/agent/container storage.
The scope is selected independently by the trusted local owner, not parsed
from the submitted edit. On POSIX, the owner can exercise the fixed CLI:

```bash
python -m tools.manage_model_selection --root /private/new-intent --scope lab-one init
python -m tools.manage_model_selection --root /private/new-intent --scope lab-one show
printf '%s' '{"schema_version":1,"scope_id":"lab-one","expected_revision":0,"gateway":"litellm","upstream":"synthetic","opt_in":true}' | python -m tools.manage_model_selection --root /private/new-intent --scope lab-one edit
python -m tools.manage_model_selection --root /private/new-intent --scope lab-one history
```

Replace the example root with a fresh dedicated directory under an existing
trusted parent. No service starts. Edit requires the exact current revision;
a matching no-op leaves history unchanged. Missing/corrupt state is not an
offline default. See ADR-091 for owner trust, history cap, restoration and
Windows limitations. H05a3 must independently bind the canonical owner store identity and reviewed
staged authority (scope label alone is not globally unique), and seal gateway
material before managed deployment.

### H05a3 implementation ordering (next design checkpoint)

Review exact H04 root binding, current approval generation and registered
deployment identity before selecting any enforcement change. Start with a
read-only private join of independently resolved desired scope/store identity
and revision to the trusted H04 authority and staged synthetic provider;
an unresolved or mismatched join must not become an eligible plan. Next
review versioned private role-byte commitments, authority-side generation
binding, fresh exclusive staging and verification before managed use.
Finally prove legacy unsealed, restored/foreign/mixed role material and
revoked or stale generation denial, preserving existing ledgers and leases.
Do not introduce real upstream routing, auto-migrate existing key copies,
or substitute desired revision for approval generation. Subdivide H05a3
further if necessary after inspecting those enforcement boundaries.

| H05a3 subdivision | Status | Boundary |
| --- | --- | --- |
| H05a3a | Implemented | [ADR-092](../adr/ADR-092-canonical-model-authority-join.md): explicit canonical enrollment in protected registry directory and read-only registered candidate join; always blocked for managed apply. |
| H05a3b | Implemented | [ADR-093](../adr/ADR-093-generation-bound-gateway-bundle-seals.md): explicit private authority-side versioned commitment, reserved fresh generation, exact role-byte verification; no legacy adoption. |
| H05a3c | Implemented | [ADR-094](../adr/ADR-094-joined-sealed-gateway-verification.md): canonical joined seal/current approval and desired revision check, cross-provider retained-history rotation, no lifecycle authorization. |

### H05a3a terminal workflow

Only after trusted H04 registration, current synthetic approval and matching
H05 desired selection (no reserved lease for enrollment):

```bash
python -m tools.manage_model_binding --registry /private/registry --selection /private/intent --scope lab-one enroll
python -m tools.manage_model_binding --registry /private/registry --selection /private/intent --scope lab-one inspect
```

Use actual dedicated owner-selected roots already initialized by existing
H04/H05 tools. Enroll is exclusive, inspect is read-only; do not delete or
recreate a binding as recovery. The join is observation of local registered
metadata and staged approval, never a deployment permit. No raw binding
material is exposed; managed apply remains blocked until H05c.


### H05a3b terminal workflow

Explicitly choose a fresh, owner-reviewed synthetic configuration with a newly
generated generation ID. Use the existing dedicated private H04 profile root:

```bash
python -m tools.manage_model_profile --root /private/profile --provider litellm stage-sealed /private/fresh-config.json
python -m tools.manage_model_profile --root /private/profile --provider litellm verify-sealed lab-one YOUR_NEW_GENERATION
```

Select `bifrost` explicitly for its own reviewed synthetic configuration.
Sealed staging never approves or starts anything; verification checks private
role bytes only. Existing legacy stage/verify is not sealed. Failed or partial
reserved generation cannot be reused even if its files are removed; choose a
fresh generation and preserve the authority. H05a3c joins and revalidates sealed/current/registered state; H05c must
repeat these checks under appropriate locks before any effect.
See ADR-093 for the optional table, crash boundaries and limitations.


### H05a3c terminal workflow

After explicit enrollment, inspect the canonical current candidate. The version-2
summary distinguishes verified/unsealed bundle integrity and blocked_lifecycle/
blocked_unsealed managed apply. To require a seal and a specific current desired
revision (example revision 1):

```bash
python -m tools.manage_model_binding --registry /private/registry --selection /private/intent --scope lab-one verify --expected-revision 1
```

This reads exact registered/provider/current approved material, desired revision,
canonical owner identity and seal under existing locks. An absent seal is only
an unsealed observation and strict verification denies; an invalid present seal
denies even inspection. No operation authorization, launch, observed runtime or
qualification. A prior success is not a reusable apply/restart/rollback permit.
For rotation use a fresh reviewed sealed generation and existing explicit H04
owner workflow without replacing the authority or resetting any ledger. H05b
adds independent desired/registered/observed deployment state.


### H05b1 terminal workflow

Read the independently selected registered deployment without reading desired
state or the approval/role database:

```bash
python -m tools.observe_model_deployment --registry /private/registry --scope lab-one
```

The default registry is the existing H04 owner-home registry if omitted.
An unregistered scope does not instantiate Docker. Registered scopes query the
exact daemon/project and fixed ownership/boundary checks only. The closed
version-1 result reports registry metadata, reservation (not applied or running),
fixed service deployment states, Docker HEALTHCHECK metadata and fixed network
presence. Unknown, partial, empty, conflict, unavailable and stale stay
distinct. Capture is in-process only, with a 30-second monotonic freshness
ceiling from query start; raw identities remain private. H05b2 separately
resolves the desired/canonical join and compares current private provenance;
H05e supplies independently sampled native readiness. A successful inventory
is not management permission or runtime qualification.

### H05b2 terminal workflow

```bash
python -m tools.view_model_management --registry /private/registry --selection /private/desired --scope lab-one
```

The closed report rechecks exact registration provenance after independent
capture, then resolves canonical intent, approval and bundle integrity under
existing lock order. A changed generation, lease or registry identity masks
old observations; a changed desired revision is explicit. Missing approval,
disabled intent, alternate selection and stale or unavailable inventory cannot
be conflated with convergence. Provider match does not establish an applied
configuration; applied revision remains null/not_recorded until H05c. No lifecycle
effects, persisted observations, dashboard privileges, native readiness or
actual runtime qualification are implied. See ADR-096.

### H05c1a terminal workflow

Review the fixed current registered generation, without applying it:

```bash
python -m tools.plan_model_lifecycle --registry /private/registry --selection /private/desired --scope lab-one --expected-revision 1 apply
python -m tools.plan_model_lifecycle --registry /private/registry --selection /private/desired --scope lab-one --expected-revision 1 restart
```

Choose the actual current intended revision, not a prior report. Apply requires
an unreserved registered generation and verified empty namespace including H04
network preflight and an available daemon slot. Restart requires reserved complete exact owned resources and
running/stopped metadata; may recreate resources with downtime. Both require
canonical opt-in and current approved seal. Disabled intent does not grant stop
permission; existing explicit H04 cleanup remains separate. Rollback is denied
until applied history exists. The output is reviewable_not_authorized only;
no operation ID, applied revision, transferable token, actual effect or runtime
qualification. H05c1b introduces durable explicit confirmation; H05c2 must
revalidate before any effect, not trust a preview.

#### H05c1b implementation ordering

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c1b1 | Implemented | [ADR-098](../adr/ADR-098-protected-model-operation-journal.md): fixed registry-bound private companion journal, explicit initialization, draft_not_reviewed/abandoned, host-generated operation ID, bounded retained history and scoped CAS. No applied claim or launch permit; no automatic migration/repair or pruning. |
| H05c1b2a | Implemented | [ADR-099](../adr/ADR-099-exact-private-operation-review.md): explicit v1-to-v2 migration, fresh exact private preview witness, reviewed_not_confirmed event under existing locks and scoped CAS; no effect, no confirmation. |
| H05c1b2b | Implemented | [ADR-100](../adr/ADR-100-explicit-owner-operation-confirmation.md): explicit v2-to-v3 phase upgrade, one-shot separate owner confirmation by opaque operation ID and desired/scoped CAS, fresh exact private witness equality; confirmed_not_executed and retained abandonment. No effects. |

Use one registry/operation lock ordering and an independently protected
companion ledger outside H04 mounted authority/role directories. Preserve
existing v1/v2 H04 registry and H05 desired schema. Review exact seal binding
and resource provenance, storage identity, concurrent confirmation and
crash boundaries before allowing execution. Expose only allowlisted operation
state and opaque operation ID, never raw private witnesses or credential
commitments. H05c2 supplies effect-boundary revalidation and applied history.

### H05c1b1 journal workflow

```bash
python -m tools.model_operation_journal --registry /private/registry init
python -m tools.model_operation_journal --registry /private/registry history lab-one
```

The fixed private companion ledger is bound to the registry identities,
with independently scoped history and exact expected journal revision. Only
the internal unreviewed draft and explicit abandonment phase exist; the
trusted terminal can inspect or abandon a draft but cannot create a reviewed
plan or confirm it in this increment. No applied state, execution authority,
Docker, approval or budget mutation; a pending draft is not a runtime lease.
H05c1b2 owns exact current preview binding and separate confirmation.

H05c1b2 must explicitly version any journal schema/phase extension and
preserve existing event IDs and history during an owner-approved upgrade.
An existing unreviewed draft cannot be silently treated as reviewed or
confirmed: require a fresh exact review (or explicit abandonment). Bind the
private sealed authority and resource identity to the reviewed operation, then
re-resolve and compare it at separate confirmation; public summaries and
operation IDs alone are insufficient. Do not expose private commitments.


### H05c1b2a exact operation review

The terminal uses the explicit `upgrade` then `review` workflow in
[ADR-099](../adr/ADR-099-exact-private-operation-review.md). Initialization
still creates v1; upgrade atomically extends the validated journal to v2.
Historical unreviewed drafts must be abandoned before a separate fresh
review can be recorded. Exact role seal, registration, desired selection
and resource witness stay private; the v2 reviewed_not_confirmed event
and witness are atomic, retained after abandonment and non-authorizing.
No operation ID or public summary can grant a launch permit. Confirmation
is a separate H05c1b2b command; effect-boundary revalidation remains H05c2.


### H05c1b2b separate confirmation

Use the explicit `upgrade-confirmation` then `confirm` terminal workflow in
[ADR-100](../adr/ADR-100-explicit-owner-operation-confirmation.md). V3 preserves
all v2 review events and witnesses; confirmation requires the current desired
and journal revisions and opaque ID, freshly re-resolves the exact plan,
then joins the original private witness and current scoped CAS under the
existing owner locks. The confirmed_not_executed event remains non-effecting
and can be abandoned before effects. A confirmation never proves readiness,
applied state or provider qualification.

### H05c2 effect-boundary implementation ordering

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c2a | Implemented | [ADR-101](../adr/ADR-101-private-effect-entry-and-uncertain-claim.md): explicit v4 phase upgrade, private lock-held fresh witness/claim context, exact engine/registry connection, retained effect_claimed_uncertain with registry-wide managed effect exclusion, no standalone claim or mutation. |
| H05c2b | Implemented (2/2; controlled terminal workflow) | Join the first apply path to the existing H04 pinned registry and lease coordinator; explicit execution only, conservative interrupted-state capture, no inferred applied state from invocation alone. Controlled failure injection and evidence. |
| H05c2c | Implemented (2/2) | Reconcile interrupted effects and independently verify exact observed results, retained applied history, no automatic retry/lease cleanup/authority or budget resets. Preserve isolation; H05c3 separately owns restart and rollback orchestration/acceptance. |

The explicit trusted owner first-apply command now joins the coordinator, exact entry revalidation and
interruption semantics. Controlled execution is not actual runtime qualification or applied state.


### H05c2a private claim and H05c2b ordering

The private coordinator in [ADR-101](../adr/ADR-101-private-effect-entry-and-uncertain-claim.md)
commits a one-shot uncertain claim before internal handoff, retaining the
actual read-only registry connection, engine and desired/approval contexts.
No standalone claim command; the private one-shot start joins those held
contexts via ADR-103, and ADR-104 adds explicit owner first apply only. No automatic retry, abandonment or cleanup
of claimed operations. Registry-wide managed effect exclusion holds
until reconciliation. Direct H04 operator commands remain separate.

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c2b1 | Implemented (2/2) | Shared lock-held H04 first-apply path and sealed approval handling. |
| H05c2b1a | Implemented | [ADR-102](../adr/ADR-102-shared-lock-held-h04-start.md): shared private H04 start, active registry connection and lock/DB identity, exact preflight row and lease CAS, retained manifest and inventory checks, legacy CLI compatibility; no H05 claim consumption. |
| H05c2b1b | Implemented | [ADR-103](../adr/ADR-103-held-sealed-claim-start.md): one-shot private claim start, exact held seal/approval/desired/claim revalidation, same registry connection authorized write transition, durable lease before Compose, retained uncertainty. Controlled internal join only. |
| H05c2b2 | Implemented | [ADR-104](../adr/ADR-104-explicit-owner-managed-first-apply.md): explicit journal apply command with exact confirmed operation and both CAS revisions; one-shot held claim start, closed sanitized attempt result, conservative commit uncertainty/interruptions, no automatic replay or inferred applied state. |

### H05c2c independent reconciliation ordering

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c2c1 | Implemented | [ADR-105](../adr/ADR-105-read-only-claim-reconciliation-preview.md): exact uncertain claim, original review witness, independently inspected lease/manifest/inventory and sealed authority, fixed read-only result; no applied revision or attribution. |
| H05c2c2 | Implemented | [ADR-106](../adr/ADR-106-explicit-owner-adoption-history.md): explicit v5 upgrade, atomic terminal owner adoption with exact double independent matching inventory, historical applied baseline and retained witness; no claim attribution, live-current inference, automatic cleanup or retry. |

H05c3 owns explicit recovery of nonadoptable uncertainty and same-generation restart and rollback orchestration. The v4 claim
does not bind the generated lease; even a matching healthy observation can
follow an out-of-band H04 start. No preview grants permission or releases the claim. Only explicit adoption of a verified matching ready observation records a historical baseline and closes that claim. Exact unreserved empty claims can instead be closed by the explicit ADR-107/108 recovery decisions; all other ambiguous cases remain unresolved. No restore or retry from history alone.

### Explicit first apply operator workflow

See [ADR-104](../adr/ADR-104-explicit-owner-managed-first-apply.md) for the
command and exit contract. A normal return is start_returned with
reconciliation_required, not an applied revision. A known or possible
claim must be independently reconciled; no retry or cleanup is automatic.
The default offline path and dashboard remain unchanged.

For a matching ready observation, use the separate explicit owner adoption
workflow in [ADR-106](../adr/ADR-106-explicit-owner-adoption-history.md).
Its v5 storage and historical applied baseline remain supported on v6/v7.
After adoption_commit_unknown or interruption (exit 130), reopen scoped
history before deciding what happened:

```sh
python -m tools.model_operation_journal --registry /private/registry history lab-one
```

An owner_adopted_observation terminal event and matching applied_history
entry record adoption; effect_claimed_uncertain retains the unresolved claim.
Neither outcome authorizes replay or proves current deployment, causality or
runtime qualification. Controlled interruption checks exercise both outcomes,
including a separate process reading retained history after schema upgrades.


### H05c3 recovery and lifecycle ordering

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3a | Implemented (2/2) | Explicit recovery of nonadoptable uncertainty, including exact no-current-deployment evidence; never assert no prior effect from absence, auto-clean, retry or reset authority/usage. |
| H05c3b | Implemented (2/2) | Same-generation restart with exact historical baseline and fresh independent registration/lease/seal/inventory; eligibility, explicit review/confirmation, held effect, read-only reconciliation and durable retained-lease adoption implemented; actual runtime qualification remains pending. |
| H05c3c | In progress | Explicit rollback as a newly approved, reviewed configuration transition; do not resurrect revoked authorities, credentials, budgets or stale history. Controlled isolation and interrupted-effect acceptance. |


| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3a1 | Implemented | [ADR-107](../adr/ADR-107-explicit-empty-state-claim-recovery.md): v6 exact owner closure of unreserved/empty state through double preflight, original reviewed desired/approved seal and retained terminal commitment; no historical effect assertion or applied baseline; new review required. |
| H05c3a2 | Implemented | [ADR-108](../adr/ADR-108-changed-context-empty-claim-recovery.md): explicit v7 changed-context empty recovery with historical desired/review/seal/approval equality and current CAS, double preflight, no reauthorization or cleanup. |

Reserved claims still require separate exact native owner cleanup before any
empty recovery; changed context is not treated as absence. No retry occurs
implicitly, and no claim release follows from preview alone.

| Restart subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3b1 | Implemented | [ADR-109](../adr/ADR-109-exact-read-only-restart-eligibility.md): latest exact historical adoption, current canonical desired/approved seal/lease, pinned manifest, original review equality and double independent exact-resource inventory. Read-only, no effect or permission. |
| H05c3b2 | Implemented (3/3) | Baseline-bound review/confirmation, held effect, independent preview and explicit durable adoption implemented; actual qualification remains pending. |

Use `python -m tools.preview_model_restart --registry /private/registry --selection /private/desired --scope lab-one --desired-revision 1 --expected-revision 4`
with the actual current scoped revisions. Latest adoption must match current
desired revision, generation and lease. Known stopped/unhealthy resources can
be assessed with readiness separate; resource ID replacement, partial/foreign
inventory, changed authority or unresolved claims deny. No migration, operation
record or lifecycle effect occurs. The generic ADR-097 preview and prior journal
review are not restart permits; H05c3b2 must freshly join stronger eligibility
checks at its effect boundary.

| H05c3b2 subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3b2a | Implemented | [ADR-110](../adr/ADR-110-baseline-bound-restart-review-confirmation.md): separate explicit exact review and confirmation, domain-separated adopted-baseline/current-plan witness, held precommit revalidation and atomic journal record; no effect or schema migration. |
| H05c3b2b | Implemented (2/2) | Private v8 restart claim and explicit held same-generation effect, retaining owned lease, authorization and budgets; no automatic retry. |
| H05c3b2c | Implemented (2/2) | Independent read-only preview and explicit durable retained-lease historical adoption implemented. No applied-state or causal inference from command return, no automatic cleanup. |

`python -m tools.manage_model_restart` provides fixed local `review` and
`confirm` commands. Each performs fresh ADR-109 checks; imported previews and
generic legacy reviews cannot satisfy the stronger witness. The separate
`python -m tools.restart_model_gateway` command consumes the exact confirmed
operation through a committed claim. Every possible claim requires independent
reconciliation; native qualification remains separate.

| H05c3b2b subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3b2b1 | Implemented | [ADR-111](../adr/ADR-111-private-durable-restart-claim.md): explicit v8 metadata upgrade, strong confirmed-target revalidation, atomic restart_claimed_uncertain event/private binding, retained lease and query-only held handoff; no effect or public claim command. |
| H05c3b2b2 | Implemented | [ADR-112](../adr/ADR-112-held-owner-restart-effect.md): one-shot held explicit owner recreation of only fixed services, no build/pull, retained lease/networks/manifest, fresh post-effect identity/authority/inventory checks; closed uncertain result, independent b2c reconciliation required. |


### H05c3b2c independent restart reconciliation

| H05c3b2c subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3b2c1 | Implemented | [ADR-113](../adr/ADR-113-independent-restart-reconciliation-preview.md): exact v8 claim/strong review/original adoption/current authority join, double read-only inventory, freshness and storage revalidation, closed current readiness and aggregate comparison; no writes or release. |
| H05c3b2c2 | Implemented | [ADR-114](../adr/ADR-114-durable-owner-restart-observation.md): explicit v9 upgrade and atomic owner adoption of fresh ready observation with retained-lease lineage, ordered historical projection and latest-baseline eligibility. Original review, charges and revocation retained; no causal inference or retry. |

```sh
python -m tools.preview_restart_reconciliation --registry /private/registry \
  --selection /private/desired --scope lab-one \
  --desired-revision 1 --expected-revision 7 OPERATION_ID
```

Use the actual scoped claim and revisions. This separate local owner preview
accepts no imported observation and requires no effect return. It verifies
exact claim generation/lease and persisted strong review, reconstructs the
original first-apply witness and joins current canonical desired, approved
seal and pinned manifest under held read transactions. Inspect owned daemon
resources twice, revalidating private storage, authority, inventory and freshness.
Missing manifest, empty/partial and unhealthy observations never release a claim;
corrupt, foreign, changed or revoked state denies. No Docker mutation/config,
provider/model request, journal write, schema upgrade, repair or cleanup occurs.

V8 retains aggregate plan/adoption commitments, not separate old container and
network IDs. The preview cannot prove resource/network continuity or restart
attribution. An optional aggregate comparison uses current IDs with the
mandatory historical healthy service shape; current health remains separate.
A changed digest does not identify what changed. Even a no-effect claim can
match the original snapshot. Every result keeps continuity `not_recorded`,
attribution `not_established`, applied revision null and execution blocked.
`matching_ready_observation` describes current owned/approved ready resources,
never confirmed recreation or an execution permit. ADR-114 handles these evidence limits through explicit observational adoption,
using a separate retained-lease table; first-apply adoption still forbids
duplicate leases and retains its original IDs.


The owner explicitly upgrades v8 history before adoption:

```sh
python -m tools.reconcile_model_restart --registry /private/registry upgrade lab-one
python -m tools.reconcile_model_restart --registry /private/registry adopt-observed \
  lab-one OPERATION_ID --selection /private/desired \
  --desired-revision 1 --expected-revision 7
```

Use actual current scoped values. Upgrade alone neither queries Docker nor
releases uncertainty; preview remains read-only on v8/v9. Adoption independently
joins the claim, original review and current canonical approved seal/manifest;
only complete, running, Docker-healthy owned resources qualify. Empty, partial,
unhealthy, missing-manifest, changed-desired and revoked observations remain
claimed; no restart empty/changed-context recovery is added by this increment.

Append one `owner_adopted_restart_observation` plus a private current inventory
commitment tied to the exact claim/retained lease. Validate the full history and
recapture inventory after the append and before commit under the held registry,
journal writer, desired and approval contexts. Metadata commits atomically;
no Docker mutation, cleanup, credential/authorization change or usage reset.
This policy explicitly adopts the current ready deployment even for a no-effect
or differing aggregate snapshot, retaining unknown continuity and attribution.
It does not certify that restart fulfilled its intent. Applied history records
the new historical source; current applied revision and qualification remain
unestablished. A commit error or interruption requires reopening history.

Future restart eligibility joins the latest initial/restart-adopted snapshot,
follows its ordered predecessors back to the original first-apply witness and
requires a new strong review/confirmation/claim/effect. No replay or fallback
to stale resources. H05c3b implementation is complete; native acceptance stays
open. H05c3c rollback follows as a fresh approved configuration transition,
never resurrection of revoked authority, old credentials or spent budgets.


### H05c3c rollback ordering

| Subdivision | Status | Boundary |
| --- | --- | --- |
| H05c3c1a | Implemented | [ADR-115](../adr/ADR-115-read-only-rollback-source-assessment.md): latest adopted source, current desired/approved seal/lease/manifest and independent inventory; read-only, no target or permit. |
| H05c3c1b | Next | Protected fresh target provenance, new approval and desired revision bound to source; define authority/enrollment/lease ordering. |
| H05c3c2 | Planned | Separate strong review/confirmation and explicit uncertain effect entry; no automatic rollback or cleanup. |
| H05c3c3 | Planned | Independent terminal disposition and controlled interrupted-transition acceptance; actual qualification separate. |

`python -m tools.preview_model_rollback` accepts registry, canonical desired store,
scope and current desired/journal revisions. Source reviewability requires a target;
it never establishes full rollback eligibility. Current health remains separate.
Unresolved claims and changed/missing source identity deny. No metadata, deployment,
authority or usage changes. The generic rollback path remains blocked.
