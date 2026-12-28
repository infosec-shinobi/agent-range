# ADR-043 — Scoped workload admission and approval authority

**Status** · H04.2b1 implemented; local trusted-host workload identity and
admission fixture, no exposed runtime ingress or actual LiteLLM dispatch.
Extends [ADR-039](ADR-039-model-gateway-provider-contract.md),
[ADR-041](ADR-041-offline-synthetic-model-provider.md), and
[ADR-042](ADR-042-litellm-release-and-synthetic-upstream.md).

## Decision

Keep the agent-facing admission boundary independent of the gateway and
upstream. H04.2b1 delivers an actual local possession-based workload
credential, fresh lifecycle and independently administered route policy,
with an atomic approval-generation/budget authority. It is not an OIDC
token, Keycloak enrollment, SPIFFE identity, externally deployed OPA
policy, or proof of production identity assurance. The Lab 01 tool
gateway and its Keycloak/registry/OPA policy remain unchanged: its
tool-specific audience and policy must not grant model access.

[Approval authority and fixture ingress](../../dashboard/backend/model_approval.py)
are trusted host-only components. The app receives a parsed, operator-owned
H03 config with one synthetic LiteLLM route and a nonexample generation.
No endpoint, real upstream, upstream key, cost, or real-call consent.
The operator must allocate a fresh generation independently of agent input.

- An explicit initialization creates one SQLite database in an existing
  private host-owned directory, exclusively, never on invocation. On POSIX
  require owner-only directory/file permissions and current effective
  user ownership (database and sidecars); reject linked/non-regular files
  and linked directory paths. Windows reparse checks apply, while actual
  private directory ACL qualification is pending. No automatic creation
  or repair on missing, corrupt, or busy state. The host directory and
  the authority process are trusted; malicious host-owner deletion,
  rollback, file substitution, or reinitialization are outside this fixture
  boundary. Do not mount this authority into untrusted agent code.
- Approval registration requires an exact previous active generation for
  rotation. A unique current approval per scope binds the entire trusted
  config fingerprint. Historical generation rows are retained, never
  reused even after revocation. A new generation explicitly opens a new
  approval window; old process/config/credentials fail the current
  generation check. No automatic renewal or fallback.
- Operator issues one independent, random 256-bit opaque bearer credential
  per allowed agent and generation, returned once. Store only SHA-256 digest,
  expiry (maximum 3600 seconds), scope/generation and agent ID. Initial
  lifecycle is draft, explicit transition to active is necessary; suspension
  can be reversed, retirement terminal. State transitions compare expected
  prior state. No credential reissue/refresh in this increment; expired
  credentials deny rather than silently refresh or reset budgets. A future
  credential rotation mechanism must preserve budget ownership. Never use
  the private gateway or upstream service key as agent identity.
- A separate explicit policy record grants or denies a named route for
  the authenticated identity, bound to scope/generation/agent/route. No
  grant is inferred from configuration allowlist or active status. A
  missing/false policy denies. The H03 allowlist remains an additional
  necessary gate. This is actual local policy state, not a claim about OPA.
- Raw request shape is H04.1 strict bounded bytes; the only caller identity
  material is the workload bearer value. Verify digest, expiry, current
  generation/fingerprint, lifecycle, exact policy and per-call limits.
  Construct H03 trusted types internally; never accept them from JSON.
- Reserve one request and input plus maximum output synthetic byte units
  before dispatch. Authorization, lifecycle, approval binding, policy and
  budget operate in **one** SQLite BEGIN IMMEDIATE transaction, committed
  before any dispatch, rather than separate stores with a read/reserve
  race. Competing revoke/rotate/policy/identity updates serialize with
  admission. Already committed in-flight calls are not recalled. No
  refund on ambiguous error, retry, replenishment or real pricing claim.
  This is the authoritative H04.2b1 ledger; the earlier H04.1 standalone
  fixture remains separate, not an alternate budget for an active approval.
  Do not run both for the same approved generation or migrate without an
  explicit trusted lifecycle migration. Future deployed ingress must use
  this authority once, not reserve again at the upstream.
- The local ingress dispatches only the fixed in-process synthetic backend
  after successful reservation. No network, external credentials, agent
  HTTP registration, dashboard settings, or Free Lab exposure. Independent
  backend counts and actual SQLite rows are used to corroborate effects.
  No raw token, prompt, output text, destination or provider exception is
  persisted. Prepared dispatch and response are internal, suppress content
  in representations, and are not evidence/export objects.

## Acceptance and next increment

From repository root with pinned host dependencies, Python 3.13 minimum
(3.14 preferred):

```bash
python -m unittest dashboard.backend.test_model_gateway_contract dashboard.backend.test_model_provider dashboard.backend.test_synthetic_model_upstream dashboard.backend.test_model_approval -v
```

Actual local tests exercise generated credentials, default deny, draft,
independent policy denial/grant/revocation, inactive/expired/wrong identity,
foreign scope/generation, strict payload/per-call denial, rotation/revocation,
no reapproval or automatic reset, concurrent and durable budget effects,
storage contention/loss/corruption, POSIX permission denial, no raw secrets
or prompts at rest, independent dispatch counts and no network activity.
Expiry is tested with a controlled clock. Windows ACL acceptance remains
separate from POSIX mode checks.

H04.2b2 connects a fixed gateway transport and bounded actual ingress to this
authority, with no agent-supplied provider, URL, model, key, or transport
options, and no retries or fallback. A scoped OIDC/OPA extension must
validate trusted issuer/audience and generation binding and exact model
route policy separately from the tool gateway; do not imply this fixture
has done so. H04.2c deploys only the approved scoped profile with protected
credential provisioning, isolated networks, and readiness observations.
H04.2d qualifies the actual signed image, independent negative/effect
checks, expiry/revocation, restart, failure/recovery and cleanup.
No live vendor or Docker claim here. [ADR-060](ADR-060-shared-real-model-authority.md) adds an explicitly upgraded schema v2 with shared real-route approval; existing synthetic authority and retained usage remain intact.
