# ADR-093 — Explicit generation-bound gateway bundle seals

- Status: Implemented (H05a3b; controlled POSIX staging and verification)
- Date: 2026-12-30
- Extends ADR-088, ADR-092 and H04 profile staging.

## Decision

Add explicit host-only `stage-sealed` and `verify-sealed` operations to the
existing model profile tool for both synthetic gateway providers. No deployment,
approval, identity, route policy, budget, credential disclosure or real network
effect. The existing H04 stage/verify interface is legacy consistency checking;
it does not make a sealed eligibility claim. H05 apply remains blocked.

Use a profile-specific optional `profile_bundle_seals` table in the existing
private approval SQLite database, like the existing `profile_scope` extension,
without advancing the shared real-profile schema versions (1–12). No new
mount or file in the authority or role directories. Existing runtime readers
ignore the extension; existing owners do not need implicit migration. A missing
table, missing/incomplete row, unknown seal version or mismatched commitment
denies explicit sealed verification. Never make a seal from existing role bytes.

Under the authority write transaction, reject every known approved or reserved
generation and every existing bundle path; durably insert a generation
reservation with version 1, scope, random authority binding, exact provider and
NULL commitment. Commit before writing role files. Generate both independent
keys and canonical descriptors in memory and exclusively create the role
directories/files. Commit a SHA-256 commitment computed from the generated
material (not adopted disk bytes) before publishing the existing complete
marker. Frame each ASCII domain, authority binding, provider, scope, generation,
sorted role/file name and exact role byte string with an eight-byte big-endian
length. Verify all seven file contents with the same protected reads used to
validate canonical layouts and key shape, then constant-time compare the
commitment. No raw key or commitment leaves the CLI or evidence projection.
The commitment is not a signing key, and relies on independent high-entropy
generated credentials and protection of the authoritative database.

Never retry/resume a reserved generation; both legacy and sealed staging
deny a reservation even if its directory was removed. Interruption before
completion leaves the generation unusable, including interruption between seal
commit and marker publication. A new explicitly reviewed generation is the
recovery path; no history deletion, authority replacement or automatic repair.
An old unapproved legacy directory deleted before sealing existed cannot be
distinguished from a never-seen generation; require a newly generated owner
generation, never reuse a legacy ID. A missing/rewritten entire authority or
seal table cannot be treated as managed eligibility. Coherent trusted-owner
rewrites/restoration, directory replacement after a successful check, physical
power-loss durability, Windows ACL and live mount behavior are not qualified.

## Scope and follow-up

Verification checks staged bytes, not whether the generation is approved,
current, registered, running, or selected. Legacy `load` continues to validate
legacy consistency only (including paired substitution); the managed path
must require `load_sealed` or equivalent transaction-bound verification and
current authority join before effects. H05a3c must integrate these checks,
exercise stale/revoked/rotated generations with retained nonzero usage and
concurrency, and define read-only projection. No H04 historical bundle is
silently sealed; no changes to real-provider approval or credential lifecycle.
Actual runtime qualification remains separate.

## Validation

Nine new focused cases, eight private POSIX and one unsupported-platform denial:
both providers, no approval/usage, exact unchanged mount layout, legacy denial,
paired substitution of both credential roles, foreign same-generation bundle,
new keys, tombstone across interruption/reopen, failed marker publication,
invalid/missing commitment and fixed CLI output. Combined profile and binding
regressions exercised; workspace and hosted results recorded in the session log
and validation backlog.


H05a3c [ADR-094](ADR-094-joined-sealed-gateway-verification.md) joins exact sealed material with canonical enrollment, current H04 approval/registration and desired revision under existing locks, proves both cross-provider rotation directions and retained admission debits. No managed lifecycle effects until H05c.
