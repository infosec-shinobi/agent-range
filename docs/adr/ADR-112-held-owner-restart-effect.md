# ADR-112 — Held owner restart effect with retained lease

- Status: Implemented (H05c3b2b2, controlled synthetic effect; native qualification pending)
- Date: 2027-01-01
- Extends ADR-088, ADR-102, ADR-109, ADR-110 and ADR-111.

## Decision and operator boundary

Connect the exact live v8 restart claim to a one-shot held recreation of the
four owned synthetic services. Add an explicit trusted-local-owner command:

```sh
python -m tools.restart_model_gateway --registry /private/registry \
  --selection /private/desired --scope lab-one \
  --desired-revision 1 --expected-revision 6 OPERATION_ID
```

Use actual paths, scope, revisions and the exact operation from separate
ADR-110 review and confirmation. The example assumes adoption at revision 4,
review 5, confirmation 6, and explicit ADR-111 v8 upgrade. No implicit upgrade,
new selection/approval, imported preview, arbitrary targets/arguments or real
upstream is accepted. Neither review nor confirmation itself executes.
Core offline/no-model defaults and dashboard behavior remain unchanged.

## Held orchestration

The coordinator first commits restart_claimed_uncertain using ADR-111's
exact strong review, latest adopted baseline, current canonical desired,
approved seal, generation/lease, pinned manifest and resource witness. A known
or possible claim never retries automatically. Only normal committed handoff
can enter the fixed one-shot closure; consume it before further checks, so a
failed attempt cannot be called again through the same context or after exit.

The private Registry._restart_locked requires the exact live registry lock,
active query-only transaction, registered generation/provider/daemon/lease,
expected row and held callbacks. It is not a standalone authorization API.
Unlike first start, it performs no registry write transition, lease creation,
release or manifest write. Do not call stop/start as a restart shortcut.
Retain registry, desired and approved-seal contexts throughout; never reacquire
the approval writer or release the lock between claim, checks and effect.

Read the exact protected manifest and compare its pinned render. Check current
original resources and durable claim, run fixed Compose config --quiet, then
revalidate exact resources, authority, storage and freshness again before any
mutation. Run only the registered project/profile and sorted fixed four-service
list with:

```text
up --detach --no-build --pull never --force-recreate --no-deps
```

The [official Compose up reference](https://docs.docker.com/reference/cli/docker/compose/up/)
documents these options. Cached images are required; there is no build, image
pull, dependency expansion, orphan/volume cleanup, alternative command or
retry fallback. The existing engine wrapper bounds command time and discards
stdout/stderr for mutation/config calls. No raw Docker output reaches the
closed command result. Actual version-specific behavior remains native
acceptance work, not established by reading the CLI reference.

## Post-effect distinction

Split private held validation into original-resource and authority checks.
Before mutation require the exact original IDs/states. After recreation,
revalidate durable claim, current approved seal, canonical desired, registry
identity/row, daemon, manifest and freshness without assuming the old IDs.
Independently inspect current owned inventory: require all fixed services and
networks, unchanged network IDs, and no original container ID remaining.
Recheck authority/identity after inspection. Foreign, partial, stale, replaced
networks or no-op observations deny; no deletion or compensation follows.

The same generation and lease are retained. Current service health does not
become qualification: complete recreated but unhealthy resources may yield a
normal command return, still requiring independent reconciliation. Existing
freshness limits remain binding through postchecks; an overlong effect can
finish yet report denial with retained claim. No inferred rollback or success.
Pinned manifests and seals do not attest running image contents or eliminate
trusted-host/daemon TOCTOU and coherent-owner-rewrite limits of ADR-088.

## Attempt result and uncertainty

Return a closed local attempt classifier, not an applied revision or portable
evidence. Track not_attempted, commit_unknown and committed separately.
Normal return is restart_returned with exit 0, committed claim, execution and
status reconciliation_required. Every known or possible claim requires fresh
independent inspection. Errors after claim remain committed uncertainty;
lost commit acknowledgement reports commit_unknown with no asserted phase.
Interruption returns a fixed diagnostic and exit 130. Syntax errors exit 2
without reflecting malformed caller values. Denial exits 1.

Results include only fixed outcomes/reasons and, for a known committed event,
its opaque operation ID, provider and scoped revisions. Applied revision stays
null; runtime qualification and control effectiveness remain unassessed. No
private paths, generation/lease/resource IDs, credentials, manifest/witness
bytes, raw exceptions or provider text. History stays authoritative after
lost acknowledgement or interruption; never rerun based on an exit code.

All exits retain the claim, lease, original adoption/review history, approval,
credentials and charged budget. H05c3b2c must implement independent post-restart
reconciliation and durable historical disposition for the retained lease and
new resources. First-apply adoption/recovery cannot close a restart claim.
No automatic release, cleanup, rollback or model/provider request.

## Controlled validation

Thirty-three focused cases and 159 combined lifecycle cases pass against
controlled engines and real protected SQLite/filesystem: both providers,
actual fixture ID replacement with unchanged networks/lease/manifest and
nonzero usage, stopped-resource review, fixed CLI/results and argument
redaction, live lock/authority retention, one-shot lifetime including failure,
concurrent attempts, generic/stale/foreign/changed request denial, config/up
failures, no-op/partial/foreign/network/daemon drift, unhealthy post-state,
freshness before/after effect, seal/claim substitution, unknown acknowledgement
before/after durability and interruption before/after recreation. No actual
Docker/Desktop, vendor/model, Windows ACL or power-loss qualification.
Historical Windows fixture investigations remain open and macOS advisory.

Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `92686de`: 1546/1555 regressions passed (709 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed.
