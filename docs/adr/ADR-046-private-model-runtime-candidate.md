# ADR-046 — Private synthetic runtime and isolated Compose candidate

Status: Implemented as H04.2c2a candidate; H04.2c2b now provides the [registered preflight and operator launcher](ADR-047-registered-model-deployment.md). No raw Compose launch, actual Docker/OCI or LiteLLM runtime qualification.

## Decision

H04.3c2a1 [ADR-053](ADR-053-bifrost-private-role-runtime.md) extends the common
private runtime operations using an explicit Bifrost entrypoint and image
subset of its own; it preserves the shared fixed network slots and tightens
role loading to canonical staged bytes for both providers. No Bifrost
deployment or vendor qualification is implied.

Keep the default Compose stack, dashboard and offline provider unchanged.
Separate the existing local loopback transport from a private-only adapter
with the same bounded request/response implementation, no retry, redirect,
proxy, arbitrary URL or fallback. The intermediate standalone
[Compose candidate](../../compose.model-gateway.candidate.yaml) is not an
overlay to the main stack and all its services require the
`synthetic-model-candidate` profile. There are no published ports or
external/default networks. Do not run it directly or add it to default
launchers. H04.2c2b implements a trusted registered-root/approved-generation preflight and explicit start/stop path (including subnet conflict and Docker ownership checks). The fixed slots allow only one
isolated candidate project on a daemon at a time; a collision must deny
rather than share a network or implicitly allocate a different address.

| Network (internal) | Members / fixed IPv4 slots |
| --- | --- |
| 172.29.252.0/29 | ingress .2; future controlled workload .3 |
| 172.29.252.8/29 | ingress .10; gateway .11 |
| 172.29.252.16/29 | gateway .18; synthetic upstream .19 |

The ingress binds only the workload-facing .2:8000 and requires exact
workload peer .3, exact literal Host, no forwarded identity or Origin.
The model invocation still requires the scoped workload bearer,
independent lifecycle and route policy and one durable atomic reservation.
There is no workload container or arbitrary agent deployment in this
candidate. The transport calls only .11:4000/v1/chat/completions; DNS
resolution and endpoint overrides are not required. The gateway wrapper
binds only its front .11:4000; upstream binds only .19:8000, requires
the back-network gateway peer .18 and the separate upstream credential.
Network/peer checks are additional boundaries, not workload identity.
Docker daemon/host administrator are trusted and actual reachability,
including bridge routing and unintended egress, must be verified.

The Python runtime image uses the existing digest-pinned Python 3.14
base and a locked subset of the audited host dependencies. The gateway
image is derived from the exact signature-reviewed LiteLLM 1.115.1 pin.
The wrapper replaces the vendor entrypoint for this candidate only:
generate a fixed single-route config in private tmpfs, supply service
secrets to the child process through its environment rather than argv,
persistent config or Docker Compose environment. It denies arbitrary
provider settings, uses a literal synthetic upstream, disables telemetry
and message logging, no callbacks, retries or fallbacks. It deliberately
does **not** inherit external agent/provider credentials, proxy settings,
database settings or arbitrary host environment. The selected synthetic
model alias is a conservative ASCII identifier; verify vendor translation
and exact accepted response fields against the pinned image before use.

The staged gateway key is a privileged LiteLLM master credential, not
a LiteLLM inference-only virtual key. It is available only to trusted
ingress and gateway; ingress fixes the sole inference path and never
exposes admin requests/credentials. Do not attach a workload to the
gateway-front/back network. This does not qualify least-privilege vendor
key support; adding a distinct inference-only key or proxy boundary
requires independent qualification. Vendor documentation: [production
practices](https://docs.litellm.ai/docs/proxy/prod), [routing/retries](https://docs.litellm.ai/docs/routing),
[telemetry](https://docs.litellm.ai/docs/proxy/telemetry), [message
logging](https://docs.litellm.ai/docs/proxy/team_logging), [readiness](https://docs.litellm.ai/docs/proxy/deploy/ha/overview).
Documentation describes intent, not the observed pinned image.

Each service has only its read-only staged role directory; ingress alone
also receives the writable dedicated authority directory. No root,
generation root, host socket or broad host workspace mount. Role files
are rechecked for exact names, ownership, private mode, no symlink/hardlink
and bounded sizes. Runtime requires non-root POSIX UID and verified owner;
the candidate uses explicit owner UID/GID interpolation. Do not assume
host UID/GID mappings or Docker Desktop mounts match. Read-only root,
dropped capabilities, no-new-privileges, temporary filesystem, bounded
resources, no persistent container logs and no restart policy are candidate
settings to qualify, not evidence of actual enforcement.

## Readiness and acceptance

Each role has a fixed self-readiness check with a three-second Compose
outer deadline and no agent credential or model request. Ingress checks
the approval generation without reserving budget, upstream checks process
readiness, gateway uses vendor /health/readiness, status only. Workload
cannot use the ingress readiness endpoint. Readiness is not routing,
authorization, end-to-end upstream health or control effectiveness.
Gateway config and startup flags, mount ownership, images, network
reachability, readiness health, actual synthetic effect counts, failure/
restart and sanitized logging remain unqualified. Native Windows
provisioning still fails closed. No Docker executable was available.

Targeted tests check exact ASGI scope peers/Host, positive/negative
admission and budget effects, self-readiness/revocation, upstream peer
plus service key, exact private transport using controlled HTTP mock,
real staged role material and failed access, sanitized gateway config,
lock/pin and statically parsed Compose networks, mounts and default
exclusion. These are not live container or actual vendor protocol tests.

H04.2c2b implemented: register one scope/root against a trusted local daemon, validate
profile/generation ownership and exact staged material plus approved
generation, select controlled Compose invocation without arbitrary
overrides, reject collisions and unauthorized broad mounts, and qualify
fixed scoped readiness observation mapping without granting trusted
Docker access to the dashboard. H04.2d: live pinned image provenance,
advisory scan, network/negative controls and runtime qualification.
