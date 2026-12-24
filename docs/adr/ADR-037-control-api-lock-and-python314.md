# ADR-037 — Isolated control API dependency and Python 3.14 verification

**Status:** Accepted implementation (F05.2c); interpreter policy superseded by [ADR-040](ADR-040-python313-floor-python314-preferred.md), separate lock/audit policy retained. Actual Docker acceptance pending.

## Context

The host lock excludes Lab 01's separately installed control API. The
prospective prior service resolution reported 24 distinct advisory pairs
in PyJWT and Starlette. The host minimum is Python 3.12; its old PyYAML and
rpds-py pins lacked Linux CPython 3.14 wheels.

## Decision

- Lock all 21 service dependencies independently for Linux CPython 3.12.
  Keep direct requirements constrained and install the complete inventory
  with the crypto extra; Docker runs pip check. No host/service lock
  conflation. Use FastAPI/Starlette versions aligned to the host and PyJWT
  2.15.1 to remediate the previously observed findings.
- Service authentication retains RS256 and signature/issuer/audience
  verification; require expiry, issuer, audience and a nonblank string
  authorized-party identity. Bound the JWKS request timeout to three
  seconds. This is not a total request deadline, asynchronous identity
  architecture or production JWT policy.
- Expand the independent advisory report to schema version 2 and three
  exact scans. A missing, incomplete, nonzero or vulnerable service scan
  blocks release independently of the host and npm outcomes.
- Isolate service runtime tests in their own Python 3.12 Linux CI job.
  Real generated RSA keys and loopback JWKS, SQLite registry and ASGI
  routes are exercised; registry/OPA HTTP dependency responses are
  synthetic in the gateway contract test. Verify installed inventory
  equals the lock. No real Keycloak, OPA or Docker claim.
- Upgrade the host PyYAML and rpds-py pins for 3.14 wheel availability and
  add one non-waived Linux Python 3.14 baseline alongside the existing
  four Python 3.12 lanes. Preserve the same F04 validator, reports and
  deadlines. Minimum remains 3.12; no blanket future-platform promise.

## Consequences

Separate application locks provide reviewable dependency inventories, not
hash-verified artifacts, actual container SBOMs or OS-layer advisories.
See the [release checklist](../release-checklist.md#f052c--control-api-dependency-review-and-python-314-compatibility)
for actual interpreter and audit results and [validation backlog](../validation-todo.md)
for Docker/desktop and hosted gates. No release or deployment is triggered.
