# ADR-063 — Scoped private real-model credential resolution

**Status:** Accepted (H04.4c1 local implementation). [ADR-064](ADR-064-fixed-real-model-destinations.md) implements local destination/TLS peer boundary H04.4c2. Protocol adapter H04.4d and live acceptance H04.4e remain open. No provider network, inference or paid call is enabled.

## Decision

Split H04.4c into a protected resolver (c1) and a fixed destination/TLS
boundary (c2). Continue using the protected shared authority of
[ADR-060](ADR-060-shared-real-model-authority.md),
[ADR-061](ADR-061-atomic-real-model-reservations.md) and
[ADR-062](ADR-062-conservative-real-model-reconciliation.md).
Explicitly migrate v4 -> v5 using `RealCredentialStore.upgrade()` in a
single transaction. Add a unique per-reservation claim record with
only reservation ID and state (resolved, none, unavailable); no token
or credential reference in SQLite. Preserve all approval, usage,
settlement and synthetic history. No implicit migration, reinitialization,
budget reset, or credential issuance. New synthetic consumers tolerate
v1–v5; older versions fail closed on newer schemas. Downgraded version
with claim table present, or missing/incompatible claim schema, denies.

### Protected provisioning

The host supplies an existing private credential directory separate
from the authority DB directory. Use the existing private-profile
POSIX checks: nonlinked directory ancestry, current owner, no group/
other permission, exclusive file writes, no-follow nonblocking reads,
regular single-link owner-only files, bounded byte lengths. This
backend deliberately denies on non-POSIX systems, rather than
equating Python mode bits with Windows private ACLs. An independently
reviewed Windows ACL/OS secret backend and registered-runtime secret
mount qualification remain in the backlog. Keep the protected root
away from agents, dashboard, untrusted code, and shared mounts.
The host owner and configured root are trusted; a privileged owner
can replace files or databases outside the fixture threat boundary.

Explicit `provision(intent, route_id, secret_bytes)` requires exact
active real-model approval and no scope incident. Accept only reviewed
bearer routes and HTTPS; plaintext loopback DIY with a bearer is denied
even though H03 permits literal loopback endpoints syntactically.
A bounded ASCII bearer token (1–4096 bytes, RFC 6750 b64token character
class) rejects whitespace, CRLF, non-ASCII and oversized values.
No secret CLI argument, browser upload, env fallback, ambient provider
variables, user-supplied path, or network secret lookup. The operator
must explicitly supply material from its trusted source.

The slot is a domain-separated SHA-256 of exact approval binding
(scope, generation, gateway, endpoint, model, reference, review, etc.),
route ID and opaque credential reference. Only a fixed digest basename
and suffix become a file path; a reused reference in another scope,
generation or route cannot fall back to that file. Stage bytes with
exclusive write + fsync into an unaddressable pending file, then use
a no-overwrite hard link publication and remove the pending link.
A failed or interrupted publication leaves no resolvable partial
slot; any two-link file fails closed. An interrupted pending write
may leave a private orphan, requiring trusted operator cleanup.
No overwrite or automatic secret renewal; new generation and review
require explicit provisioning. Files contain secret bytes in private
storage (not encryption at rest, vault, or an OS keychain); don't
commit, export, mount broadly or log them. Platform/file system
qualification remains separate.

### One-time resolution

`resolve(intent, reservation, raw_request, authorization=workload_bearer)`
is a trusted host-only boundary. It first checks exact validated intent,
request digest and route/output binding, then inside BEGIN IMMEDIATE
revalidates active generation/marker, possession-based workload identity,
expiry, lifecycle, independent policy, agent membership and H03 per-call
limits. Verify each private committed reservation field against the DB
row. Deny incident scopes, reconciled/uncertain reservations, prior
claims and forged/cross-agent/cross-scope records before reading material.
The authority lock serializes claim with revoke/rotation/policy/settlement.
For reviewed unauthenticated DIY, return no Authorization material
without touching credential files even on Windows. For reviewed bearer
routes, use only the exact slot, validate bytes again, and prepare a
private Authorization value. A missing, malformed, linked, overly
permissive or unsupported credential file records an unavailable claim,
not a fallback; another explicit authorized reservation is needed after
correction. A failed write/commit returns no material, no assumed refund.
Successful return occurs only after durable claim commit; concurrent
attempts and reopen cannot obtain a second claim for that reservation.
The request/token/cost debit is retained. No retries or public routes.

The private resolved bytes are not permission to transmit, nor a reusable
provider client. C2/d must independently establish and revalidate the
exact endpoint, selected IP, TLS identity and fixed request before
sending any Authorization header, and must not expose the credential
to agent code, UI, evidence, alternate routes or redirects. A previously
committed claim cannot be recalled from trusted process memory; integrate
the one-attempt boundary and actual dispatch correlation before enabling
transport. The local fixture does not claim secret zeroization or
provider authentication.

## Evidence and validation

A separate bounded `real_credential_resolution` event exposes only fixed
outcome, credential state (resolved, not_required, not_confirmed),
not_executed, not_assessed. No key, reference, route/destination, agent,
reservation ID, path, digest, or raw exception. Actual private file and
SQLite effects are independently inspected in local fixtures; evidence
does not qualify external peers or provider billing. Tests cover explicit
migration, no ambient lookup, explicit unauthenticated DIY, plaintext
bearer deny, exact scope/route/generation/agent and request binding,
expiry/policy/rotation/revocation, incident and uncertain-state denial,
one-time concurrent claims and reopen, missing/invalid credentials,
atomic publication failure, symlink/hardlink/private modes, sanitized
evidence, rollback and downgrade denial. POSIX file tests are skipped
on Windows; portable authorization/denial tests remain active.

H04.4b3 exact hosted 52214210149 passed all six required jobs including
both Windows shells. Prior intermittent Windows MCP/context/approval/
retirement fixtures remain open; no root-cause claim or waiver. macOS
advisory nonblocking until January–February 2027 review.
