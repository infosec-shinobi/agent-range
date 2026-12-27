# ADR-052 — Bifrost protected role staging

- Status: Accepted (host-only implementation; live qualification pending)
- Date: 2026-12-26
- Scope: H04.3c1
- Related: [ADR-045](ADR-045-scoped-model-profile-staging.md), [ADR-050](ADR-050-bifrost-release-and-synthetic-route.md), [ADR-051](ADR-051-bifrost-local-transport-and-authority.md)

## Decision

Extend the existing trusted POSIX staging implementation using narrow
provider-specific validation, descriptor, key and approval-store hooks. The
default ModelProfile and existing LiteLLM runtime subset remain LiteLLM-only;
BifrostModelProfile is an explicit host-only adapter. Both use exactly the same
root binding, authority database, scope and generation namespace. The retained
approval history also forbids staging an already approved generation if its
bundle is removed. Stage serializes with authority approval via the existing
transaction; there is no second ledger or reset on provider selection.

Use the existing exclusive private role layout (directories 0700, files 0600):
ingress has route.json and gateway.key; gateway has model.json, gateway.key and
upstream.key; upstream has route.json and upstream.key. Bifrost generates an
independent candidate inference credential of the pinned format sk-bf- plus
48 lowercase hexadecimal digits and a separate URL-safe upstream credential.
The canonical descriptor contains gateway=bifrost, model=openai/<alias> and
upstream_model=<alias>; it is not a vendor configuration or administration
credential. The default LiteLLM descriptor, key shape and completion marker
remain unchanged. Validate canonical config and descriptor, exact directories,
peer key equality, shape and private regular-file ownership on every load.
Neither CLI status nor the ledger contains service key material.

Use the existing `python -m tools.manage_model_profile --root ROOT --provider bifrost ACTION`
host CLI; omit --provider for the unchanged LiteLLM path. Init provisions a
scope root once, regardless of provider; stage/verify/approve/revoke and
revoke-config are explicit. Approval requires the same current-generation
compare-and-swap across providers; rotation retires the old generation while
retaining usage. Emergency revocation accepts the exact trusted config even
if role material is damaged. No staging action issues workload identity,
dispatches inference or launches anything. Native Windows ACLs remain
unqualified and fail closed; WSL/POSIX requires private ownership.

For an existing private scope root, prepare a trusted H03 JSON config based
on the synthetic example, with gateway set to bifrost, an unqualified model
alias and a fresh random nonzero generation. Do not use the all-zero example
generation. Example commands (placeholders are operator-owned paths/values):

```bash
python -m tools.manage_model_profile --root ROOT --provider bifrost stage CONFIG
python -m tools.manage_model_profile --root ROOT --provider bifrost verify SCOPE GENERATION
python -m tools.manage_model_profile --root ROOT --provider bifrost approve SCOPE GENERATION --previous OLD_GENERATION
python -m tools.manage_model_profile --root ROOT --provider bifrost revoke-config CONFIG
```

Use init SCOPE only for a new scope root, and omit --previous only when no
generation is active. Never copy the role directory or raw keys into Git,
logs, evidence or agent workspaces. No provider fallback is enabled.

## Qualification boundary

Local tests exercise staging with network forbidden, candidate key acceptance
by the local Bifrost transport/private upstream, same-root provider rotation,
retained usage, stale/wrong-provider approvals, unsafe storage, damaged/partial
role material and sanitized CLI. 149/149 combined targeted Linux Python
3.13.5/3.14.11 (nine new); the restricted LiteLLM runtime module subset
imports on Python 3.14.11 without Bifrost modules. Full pinned Linux Python 3.13.5 passed all eight gates, 800/809 regressions (294 tools, 430 backend, 85 frontend; nine skips), packaged smoke passed. No actual Bifrost virtual key has been
provisioned or accepted by a vendor runtime, no Docker service has started and
no external model is called. H04.3c2a must translate the descriptor into the
exact pinned vendor config and qualify the configuration/storage/readiness
contract; H04.3c2b must implement guarded registration and launch before any
deployment, H04.3d independently qualifies actual vendor controls and effects.
Offline/no-LLM remains default.
