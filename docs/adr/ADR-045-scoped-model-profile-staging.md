# ADR-045 — Protected scoped model profile staging

Status: Implemented (H04.2c1); no Compose profile enabled or live gateway
qualified. H04.2c2 must consume this contract and qualify deployment
ownership and addressing.

## Decision

A trusted terminal operator explicitly initializes a new, private POSIX
directory outside the repository, bound to one exact H03 scope. Initialization
creates one durable ADR-043 approval authority, with a random root binding
recorded both in the host-only binding file and in the authority DB. A
different root's authority, missing database, conflicting scope, or corrupt
binding is denied rather than initialized again. This prevents accidental
database substitution, not deliberate rollback by a trusted filesystem
administrator. Never delete, restore an earlier copy, or create a replacement
root to renew a budget. H04.2c2 must bind the root to trusted deployment
registration so duplicate registered roots cannot enable a parallel profile.

Staging accepts only a valid non-example-generation single synthetic
LiteLLM H03 configuration; no commercial, DIY, Bifrost, offline configuration
or arbitrary destination. It uses exclusive directories and files, not
caller-supplied credentials. The staged scope must match the root. Each
generation has two independently generated random service keys. A completion
marker is written last; partial or completed generations cannot be reused,
overwritten, or automatically cleaned up. Verification rechecks the exact
role layout, private access, config/model consistency, key shape and
matching peer copies. It returns configuration, never keys. Scope/root
binding and generation are not selected by an agent.

| Role | Read-only staged material | Network membership (H04.2c2 target) |
| --- | --- | --- |
| Ingress | route.json, gateway.key | workload and gateway-facing |
| LiteLLM | model.json, gateway.key, upstream.key | gateway-facing and upstream-facing |
| Synthetic upstream | route.json, upstream.key | upstream-facing only |
| Workload | No staged material | workload only |

Only ingress is to use the separate durable authority directory (or a
separately qualified authority service); neither gateway nor upstream nor
workload receives that directory. The profile root, generation root and
sibling role directories must never be mounted broadly. Each service key
is supplied only to its two peers; no raw workload token is persisted in
this bundle. Runtime users and mount ownership, fixed internal addressing,
independent networks, readiness and actual pinned image behavior are still
to be implemented/qualified. POSIX file mode checks do not implement
Windows ACLs; Windows native staging fails closed. WSL/Linux and Docker
Desktop mounts still require actual ownership tests.

No staging operation grants admission. Scope and exact generation must
be explicitly approved through the sole original authority, using the
expected previous generation for rotation. Workload issuance, activation
and independent route grant remain separate ADR-043 operations. Reopening
the staged bundle cannot reset usage. Emergency revocation can use a
trusted exact original config even if role material is damaged.

**H04.3c1 extension:** [ADR-052](ADR-052-bifrost-protected-role-staging.md)
adds an explicit Bifrost host-only adapter using this same root and
authority, while preserving the original LiteLLM role layout and key shape.
A provider change requires a fresh generation and the same approval CAS.

## Trusted CLI

These commands are deliberately host-only and do not start Docker. Use a
new private root outside the checkout; existing parent directory required.
Prepare an H03 JSON document with explicit scope and fresh random nonzero
generation; never use the checked-in all-zero example unchanged.

```bash
python -m tools.manage_model_profile --root /private/operator/model-lab init lab-one
python -m tools.manage_model_profile --root /private/operator/model-lab stage /private/operator/route.json
python -m tools.manage_model_profile --root /private/operator/model-lab verify lab-one <generation>
python -m tools.manage_model_profile --root /private/operator/model-lab approve lab-one <generation>
python -m tools.manage_model_profile --root /private/operator/model-lab revoke lab-one <generation>
```

Rotation requires staging a fresh config then approving with
`--previous <old-generation>`. For emergency revocation after role-file
damage use `revoke-config /private/operator/route.json` with the exact
approved config. Terminal output is limited to fixed status/diagnostics.
Do not put the root, material, or raw keys in Git, evidence or logs.
An interrupted staging operation is intentionally quarantined; use a new
generation only after reviewing the abandoned directory, never reuse it.

## Acceptance boundary

Offline tests exercise actual files, mode/link rejection, missing and
swapped authority refusal, generation CAS, budget persistence, explicit
revocation, credential role copies, incomplete provisioning, wrong scope
and real-provider denial, sanitized CLI output and Windows fail-closed
behavior. No use of Docker, model call, image execution, provider config
rendering or service networking. H04.2c2 must implement the standalone
opt-in isolated profile consuming the staged bundle; H04.2d must prove
actual image security/reachability, readiness, credential isolation,
failure/restart/revocation and cleanup.
