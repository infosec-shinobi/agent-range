# ADR-048 — Read-only model runtime acceptance observations

**Status**: H04.2d1 implemented (controlled local inventory fixture).
Actual Docker, signature/advisory refresh and runtime qualification pending.
H04 remains Open. No change to the offline default, approved profile, runtime
image, authorization, budget authority or supported launch/stop boundary.

## Decision

Separate live acceptance into two reviewable milestones:

- H04.2d1: immutable vendor image identity, read-only registered deployment
  inventory plus explicit provenance/advisory procedure and sanitized report.
- H04.2d2: independently measured workload/issuer/policy/route/budget effects,
  actual isolation, outage, recovery, rotation and cleanup; qualify the
  exact deployed LiteLLM and reuse the evidence vocabulary for Bifrost.

The trusted terminal-only `python -m tools.inspect_model_acceptance` command
requires the same non-root POSIX operator, private registry, exact scope,
approved generation (except cleanup) and local pinned Docker Engine as
[ADR-047](ADR-047-registered-model-deployment.md). It holds the registry lock
while observing. It has no dashboard/workload API, arbitrary Docker args,
endpoint, image selector, registry path override, implicit pulls, builds,
launches, exec or cleanup mutations. It cannot change budget or approval.
No model request, privileged service credential or workload token is needed.

Three independent point-in-time phases:

| Phase | Required observations |
| --- | --- |
| preflight | Registered binding and current approved generation, local exact vendor image, empty project/no active lease on the registered daemon/no conflicting daemon subnet. Supports preflight of a newer approved generation after the old lease is released. |
| running | Same approved registration, exact local vendor image, exact owned containers/networks, actual container image IDs, declared entrypoints/commands and environment matching image config, gateway layers extending exact local signed candidate by one COPY layer, stable container/image/network identities across inspection, all candidate self-readiness states ready (four after ADR-049). |
| cleanup | Exact registered scope and generation/daemon, no reserved lease or matching resources, same retained scope/authority binding even after revocation. Does not certify previous startup occurred or measure budget effects. |

Inspect the local pinned GHCR reference only. Require the recorded
index repository digest and architecture-specific config digest, Linux
AMD64 or ARM64, declared non-root image user, entrypoint, workdir and
exposed ports; verify the SHA-256-pinned release inventory and Dockerfile
FROM reference. The report returns only fixed check IDs, scope/generation,
UTC capture-start time, approved image artifact IDs/platform, and normalized
service states; no raw inspect, env, logs, filesystem paths, secrets or
daemon identifiers. A malformed/missing inventory or changed identity fails
closed. A failed step is `failed_or_unavailable` and unexecuted later
checks remain `not_run`. A zero exit means that phase's observations
passed, **not** that a model or deployment is qualified. All unmeasured
signature, advisory, provenance, host route, reachability, workload,
upstream-effect, budget, outage and isolation gates are explicitly
`not_assessed`. No aggregation of saved reports into a pass; no claim
of adversarial tamper resistance or continuity across phases.

The image chain check relies on conventional Docker inspect config IDs and
RootFS diff IDs. This is a candidate assertion, not a signed derived build
attestation, not verification of filesystem contents or proof of the runtime
version. Actual Docker/containerd image-store format differences are pending;
do not weaken the check to accept a tag or arbitrary layer prefix. Image
IDs permit exact local scan selection without exposing sensitive metadata.

## Controlled actual acceptance procedure (not yet performed)

Use an isolated disposable Linux VM without sensitive data, with local Docker
Engine 28+, trusted tools and a dedicated operator. WSL/Desktop separately.
Verify host/VPN route conflicts before launch; Docker subnet inventory is not
host route evidence. Use one existing approved synthetic generation according
to [ADR-045](ADR-045-scoped-model-profile-staging.md) and ADR-047. Nothing
below contacts a commercial model. Image pulls, signature transparency
verification, vulnerability DB refresh and package builds intentionally
require operator-approved infrastructure network access, not model egress.

1. Verify the installed Cosign executable and exact signature identity/issuer
   using the immutable release and command in [ADR-042](ADR-042-litellm-release-and-synthetic-upstream.md).
   Record verifier version, verification date, index digest and outcome.
   Do not treat a historical verification as a fresh pass.
2. On the **same** local daemon, explicitly pull the pinned reference:
   ```bash
   docker pull ghcr.io/berriai/litellm:v1.115.1@sha256:77a5829661ef3bcf03ba661ce9e59668ceaab6e1d1dc6dc52b14811209c43110
   ```
3. Run preflight after profile registration. On the trusted operator host,
   acquire a reviewed, version-pinned Trivy binary from its official release,
   verify its checksum, and record tool/DB version and update timestamp.
   Scan the exact base config image ID returned by preflight with the
   current vulnerability DB and both OS/application package targets:
   ```bash
   trivy image --image-src docker --scanners vuln --pkg-types os,library --severity HIGH,CRITICAL --exit-code 1 sha256:<base-config-id>
   ```
   See [Trivy image scan documentation](https://trivy.dev/docs/latest/target/container_image/)
   and [CLI reference](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_image/).
   Run from a clean trusted operator directory without ignore rules or scanner
   overrides and verify the scanner targets the same local daemon. Do not
   ignore unfixed findings or accept a missing/stale database or
   unsupported OS/application scanner. Investigate any finding or scan error
   before the isolated runtime trial. Keep raw scanner results in restricted
   operator storage; record only reviewed counts, image IDs, DB metadata and
   disposition. No actual scan was run and no vulnerability claim is made.
4. Launch only with ADR-047; wait for readiness (do not blindly retry a failed
   start). Run the running phase; scan each distinct exact returned runtime
   image ID with the same reviewed scanner. This is a post-start trial
   observation, not a pre-execution derived-image admission gate: the current
   launcher builds and starts together. No workload inference should be invoked during
   this trial; the idle registered workload slot added by ADR-049 contains no credentials. Before broader support, qualify actual derived image provenance
   and review any scan findings; stop the trial on failure.
5. Stop only via ADR-047 on the exact registered generation, then run cleanup.
   On ambiguous failure, retain the registry lease and resolve ownership;
   never delete the profile/registry or use global prune to recover.

Example from the repository root (substitute actual approved generation):

```bash
python -m tools.inspect_model_acceptance preflight lab-one <generation>
python -m tools.manage_model_deployment start lab-one <generation>
python -m tools.inspect_model_acceptance running lab-one <generation>
python -m tools.manage_model_deployment stop lab-one <generation>
python -m tools.inspect_model_acceptance cleanup lab-one <generation>
```

The read-only utility does not execute scanning or verify external reports;
record actual results separately. It cannot establish network reachability,
host routes, process identity, credential isolation, provider behavior or
budget persistence; H04.2d2 must independently exercise them. Actual image
metadata, build, startup, scan, network isolation and inference remain pending.
