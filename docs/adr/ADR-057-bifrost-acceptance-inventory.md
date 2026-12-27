# ADR-057 — Independent Bifrost read-only acceptance inventory

**Status:** Accepted (H04.3d1 implementation; live qualification pending).
[ADR-058](ADR-058-bifrost-workload-acceptance.md) implements H04.3d2 controlled workload/effects acceptance; actual qualification remains open. Offline/no model
remains the default, with no change to approval, budget or deployment authority.

## Decision

Reuse the trusted registry-locked phase orchestration from
[ADR-048](ADR-048-model-acceptance-inventory.md), not the LiteLLM image
assertions. The explicit host-only `python -m tools.inspect_bifrost_acceptance`
entry point accepts **only** Bifrost registrations. LiteLLM inspection and
workload acceptance continue to deny Bifrost. The operator, registry, daemon,
generation, lease, owned network/container inventory, stable identity,
revocation-safe cleanup and normalized readiness semantics are unchanged
from [ADR-056](ADR-056-bifrost-registered-deployment.md). Preflight requires
the registered provider to be Bifrost (including newer approved generations
of that provider after release); it does not predict a cross-provider rotation.
No provider auto-detection, caller-supplied image selector or raw Docker output.

On 2026-12-27 independently retrieved and SHA-256 verified the Docker Hub
OCI index, both Linux amd64/arm64 manifests and their configuration blobs
for the exact Bifrost v2.9.2 and Python 3.14 slim-bookworm pins. The reviewed
projection is [bifrost.acceptance-images.json](../../infrastructure/model-gateway/bifrost.acceptance-images.json):
config digests, ordered uncompressed root filesystem diff IDs and relevant
public image config fields, including the vendor-declared `/app/data` volume.
It is not a signature or attestation. The offline checker binds the
projection and [release record](../../infrastructure/model-gateway/bifrost.release.json)
by SHA-256 and the exact final Dockerfile FROM references.

| Phase | Independent Bifrost checks |
| --- | --- |
| preflight | Current Bifrost approval/binding, same local daemon, both pinned local base images on the same supported Linux architecture, exact reviewed config ID, rootfs sequence, index RepoDigest under recognized Docker Hub repository names, user/entrypoint/Cmd/workdir/env/volume/port metadata, no project resources, no daemon lease or overlapping daemon subnet. |
| running | Both bases, owned four-role inventory (including bounded gateway data tmpfs and no anonymous volume), exact runtime image IDs and same platform, vendor-rootfs prefix plus one launcher copy layer; separate Python-rootfs prefix plus three recipe filesystem layers (optionally a WORKDIR layer); exact derived entrypoint, cleared image Cmd, image user 65532:65532, inherited/explicit config, running role command/working directory/environment/volume/ports matching the recipe; recheck unchanged identities and readiness. |
| cleanup | Exact Bifrost registered generation/daemon, no lease, no project resources and retained authority binding even after revocation, without requiring images or current approval. |

Returns only fixed phase IDs, scoped identifiers, normalized checks, timestamp,
base/runtime image artifact IDs/platforms and readiness states. All remaining
provenance, advisory, signature, routes, reachability, workload policy, effects,
budget, outage and isolation checks are explicitly not assessed. A phase pass
is a point-in-time observation, not an attestation, a launch authorization,
proof of actual layer contents or runtime qualification. Missing/malformed
metadata or Docker incompatibility fails closed. Exact Docker inspect config
and rootfs shapes, including canonical repository names, image-store index
digest behavior, environment order and builder layer counts, remain to be
verified on Docker 28+; do not weaken them to tag-based checks.

## Actual isolated qualification procedure (not executed)

Use a disposable dedicated Linux Docker Engine 28+ VM and trusted non-root
POSIX operator, repeat on Desktop/WSL when applicable. Review subnet overlap
with host/VPN routes. Explicitly stage/approve/register using ADR-056; no raw
Compose launch. OCI metadata verification is not signature verification:
Bifrost has no verified signature recorded; independently investigate
vendor signing/attestations, verify the exact index identity with a reviewed
verifier and record unavailable evidence as such. Review Python and Go builder
provenance and dependency locks independently. Never substitute LiteLLM's
Cosign outcome. Infrastructure downloads are distinct from model egress.

Explicitly obtain both exact local bases on the registered daemon:

```bash
docker pull docker.io/maximhq/bifrost:v2.9.2@sha256:1d0a243bf1d1c3e52c4673e0b8a0fca937774c3172e46023d1b5865cde76352e
docker pull python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
python -m tools.inspect_bifrost_acceptance preflight lab-one <generation>
```

Use ADR-048's reviewed checksum-pinned scanner, fresh vulnerability DB and
OS/application coverage. Scan each exact returned base image ID and the pinned
Go builder, record reviewed high/critical counts, tool and DB version/date,
exact IDs and disposition. Investigate scan errors, unsupported targets or
findings before launch. Raw reports stay in restricted operator storage.
The inspector neither scans nor trusts caller-supplied scan results.

Launch only via ADR-056, observe idle runtime and scan each unique derived
image ID (post-start trial check, not a pre-execution build admission gate).
Verify exact source/build materials, isolated builder and derived build
provenance independently. No inference during this inspection-only trial.
Stop via registered orchestration even after failed readiness/revocation;
never global prune, delete the registry or reset the authority.

```bash
python -m tools.manage_model_deployment start lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance running lab-one <generation>
python -m tools.manage_model_deployment stop lab-one <generation> --provider bifrost
python -m tools.inspect_bifrost_acceptance cleanup lab-one <generation>
```

The separate H04.3d2 trial and remaining live acceptance must measure the actual Bifrost virtual-key versus admin/
direct-key separation, exact provider translation, denial and independent
upstream effects (including retry behavior), scoped durable budgets across
outage/rotation, isolation, ephemeral config/SQLite and catalog behavior,
network reachability, credential exclusion and sanitized evidence. Actual
Docker and image scan execution are unavailable here; no live claims.

## Regression boundary

Controlled local SQLite + Docker inventory fixtures exercise both reviewed
platforms and all phases, provider mismatch, cross-provider lease, missing/
malformed/pin or config mismatch, mixed platforms, wrong derived layers/
environment/entrypoint/volume, replacement, unready state, revocation and
retained authority, normalized denial and native Windows refusal. Only
info/list/inspect commands are allowed in the observation fixture.
