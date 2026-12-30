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
| H05a2 | Next | Protected local owner intent store; explicitly authorized scope resolution, independent revision CAS, durable audit, read-only default; corruption, collision, restart and concurrent edit tests. No H04 ledger or registry mutation. |
| H05a3 | Planned | Bind reviewed staged H03/H04 route configuration and precise capability eligibility to desired revision and trusted authority/root identity; separate host-only real profile review, no gateway routing of real upstreams or browser secrets. Decide explicit sealed gateway bundle migration/rotation before any automated apply. |
| H05b1 | Planned | Read-only projection of exact registered deployment generation, lease, provider and independent inventory; no path/daemon/credential disclosure; missing, stale, conflicting, unregistered and unavailable states. |
| H05b2 | Planned | Compose desired, applied and observed state without conflation; revision/generation drift, disabled intent vs running deployment, stale health and neighbor isolation tests. |
| H05c1 | Planned | Fixed, reviewable, owner-authorized plan and CAS-bound apply/restart/rollback preview; no arbitrary commands, hosts or resources; record phase and operation identifier before effects. |
| H05c2 | Planned | Explicit host orchestration with shared coordinator, existing H04 pinned registry and lease, validated sealed staging, exact inventory and conservative interrupted-operation reconciliation. No automatic retry, lease deletion or ledger reset. |
| H05c3 | Planned | Explicit restart and rollback tests with retained authority, charges and revocation; rollback is a newly reviewed configuration/generation, never restoration of revoked state or old credentials. |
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
  Until implemented and reviewed, H05 automated lifecycle remains blocked.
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
