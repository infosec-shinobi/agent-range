# ADR-092 — Canonical desired selection and registered H04 authority join

- Status: Implemented (H05a3a; local POSIX owner enrollment and inspection)
- Date: 2026-12-30
- Extends ADR-090/091, ADR-047/056 and ADR-088; does not seal role bytes.

## Decision

Split H05a3 into three reviewable checkpoints: canonical join (a3a),
versioned sealed staging (a3b), and managed verification/rotation acceptance
(a3c). The trusted local caller independently resolves the existing fixed
per-account H04 registry, desired root and scope. No browser input, arbitrary
registry discovery or runtime operation. Use existing registry lock and
validated row, a protected desired read transaction, and existing H04
profile validation (registered provider/generation, exact staged layout,
active approved config and authority binding). The order is registry lock,
desired read, then existing H04 approval transaction. Disabled intent,
provider mismatch, missing/invalid/foreign store, stale/revoked generation,
or unavailable verification deny. Lease reservation is registry metadata,
not an observed running service.

Explicit enrollment requires an unreserved registered matching candidate.
Create one exclusive private management record per validated scope in the
registry directory, outside all mounted role/authority roots. Bind registry
root and DB file device/inode/path, H04 root and authority DB device/inode/path,
H04 random scope binding, registry daemon/project identity and canonical
desired root identity/random store binding. Require disjoint roots. No
automatic enrollment, overwrite, adoption or recovery; partially written
records fail closed. Existing H04 v1/v2 registry and approval schemas are
unchanged. Inspection revalidates the exact record and current registered
generation/provider, desired revision and role/approval checks; only fixed
gateway, revision, lease reservation and blocked/not-assessed labels leave
the private workflow. No scope, path, generation, binding or key material.

The permanent canonical association intentionally does not freeze desired
revision or approval generation; owner edits or H04-approved rotation can
be observed after the registry has been reconciled. An earlier inspection
is never an authorization to apply. The H04 approval transaction is released
before the result returns: a concurrent approval/revocation can make the
snapshot stale. H05a3c and H05c must revalidate under the appropriate locks
before any managed effect. No proof of live daemon, network, readiness or
control effectiveness; no Docker client or model dispatch is called by the
join. Enrollment while lease reserved is denied rather than adopting
existing runtime. Existing owner H04 starts/stops still work independently.

Owner trust is unchanged. The record is not tamper-proof against a trusted
owner/root who can delete/rewrite/restore state; scope uniqueness is within
the selected canonical H04 registry, not across arbitrary registries.
Device/inode checks reject copied/replaced objects, not coherent in-place
restoration by the owner. No signed attestation or power-loss qualification.
Windows ACL and actual deployment acceptance remain unavailable.

ADR-088 remains open: coordinated replacement of matching legacy key copies
still passes H04 role consistency. This join always reports
managed_apply=blocked_unsealed even when the registered candidate matches.
H05a3b must design explicit versioned private generation-bound commitments
during fresh staging; H05a3c must independently reject unsealed/mismatched
and stale material before managed use, with retained authority/budget history.
No silently sealing legacy bytes or downgrading existing protection.

## Validation

Ten new focused tests on Linux Python 3.13.5 pass, including both providers,
actual protected SQLite/record reads, alternate same-scope canonical store
denial, copied registry/replaced authority DB, linked/malformed record,
disabled/provider mismatch, lease denial, H04 rotation and revocation,
retained nonzero synthetic debit, paired credential substitution remains
blocked, sanitized CLI and simulated unsupported platform. FakeEngine
register/start/stop used only by fixtures to establish registry state;
the join itself performs no socket/process/Docker operations. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 2a2e3fc: 1210/1219 regressions (382 tools, 752 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.

Exact preceding H05a2 CI 52872198866 passed all six required jobs; both
Windows lanes tools 372 run/75 skips and backend 752 run/127 skips, zero
failures/errors. Retirement adapter and unsupported-platform denial passed
both; no historical root-cause claim or gate waiver. New exact hosted CI
pending, macOS advisory unscheduled. H05a3b next.


H05a3b [ADR-093](ADR-093-generation-bound-gateway-bundle-seals.md) implements
explicit fresh sealed staging. The canonical join still reports blocked_unsealed
until H05a3c integrates current registered-generation seal verification.


H05a3c [ADR-094](ADR-094-joined-sealed-gateway-verification.md) advances the local closed join summary to version 2, verifies seal and approval inside the authority transaction through canonical record checking, and adds strict expected-revision verification. Sealed matches report blocked_lifecycle, never permission to apply.
