# H02 — Internal service observation delivery

[ADR-008](../adr/ADR-008-service-observation-contract.md) remains authoritative.
Split H02 into five independently testable increments; these are milestones,
not additional formal roadmap packages. Keep B03 host-loopback observations
unchanged throughout.

| Milestone | State | Deliverable and acceptance boundary |
| --- | --- | --- |
| H02.1 | Implemented; fixture validation | Scoped snapshot codec, sequence recovery, atomic writer, host reader and normalized projection. Test actual filesystem I/O and deterministic clock/failure cases without Docker. |
| H02.2 | Implemented; fixture validation, live Docker pending | Fixed OPA internal HTTP adapter, bounded non-overlapping sampler, dedicated Compose collector/network and output mount. Validate pinned OPA response and real outage/recovery on Docker; no published internal port. |
| H02.3 | Implemented; fixture validation; live qualification depends on D01 | Native SPIRE server and agent HTTP readiness, without sharing either socket; validate pre-enrollment, enrollment and dependency failure on pinned SPIRE. |
| H02.4 | Implemented (H02.4a–c); live acceptance pending | Trusted deployment registration and inventory, generation lifecycle, serialized refresh, versioned read-only API, dashboard/topology freshness and coverage. Keep configured intent, deployment, availability and effectiveness distinct. |
| H02.5 | Acceptance harness implemented; live qualification pending | Cross-project isolation, collector interruption, recreation, stale/recovery, mounting/network inspection and Linux/Docker Desktop acceptance; close H02 only when demonstrated. |

## H02.1 implementation boundary

[service_observation.py](../../dashboard/backend/service_observation.py) is a
standard-library-only shared contract. The trusted lifecycle supplies the
canonical existing absolute output directory, exact scope and generation,
enabled/disabled intent and verified primary adapter IDs. The scope's writer
may submit only one observation per configured adapter per snapshot. All seven
current ADR-008 IDs are recognized; no network targets, credentials, raw
response bodies, Docker deployment states or control assertion claims enter the
wire contract. The fixture registration of OPA is not a claim that the live
adapter exists.

The sole final file is `observation.json`; UTF-8 JSON, schema version 1, maximum
64 KiB, sequence 1 through 2^53-1, and exactly one internal_http sample for
each adapter. Capture times are explicit UTC, checked against a five-second
future ceiling. Fixed states/reasons, duration 0–3000 ms and bounded HTTP
status are validated, including rejection of duplicate JSON keys, unknown
fields, incorrect types and arbitrary service IDs. Successful response requires
HTTP 200; timeout and connection failure have no HTTP status; a recognized
non-ready outcome has an observed non-200 status. Invalid response is unknown.

A new writer requires an empty final-file slot; a resumed writer must recover
the last valid snapshot for the same registration. The lifecycle must allocate
a fresh generation/directory if recovery fails. Each publish advances sequence
and strictly advances each capture time; equal or regressing times cannot
refresh an observation. The previous on-disk record must match the writer's
last accepted record. A temporary sibling is flushed/fsynced and atomically
replaced; interruption before replacement preserves the preceding record.
Temporary files are removed on handled failure. Process termination can leave
a temporary sibling, which the reader ignores; lifecycle cleanup and mount
qualification remain H02.2/H02.5. No interprocess lock is claimed: the
supervisor must enforce one writer per scope and serialize reader refresh.

The reader rejects linked/reparse-point directory components, linked/nonregular
or oversized final files, and changed file identity/size during bounded read.
A missing/rejected snapshot does not advance a previously accepted observation;
it is retained at its original capture time until stale. Replays, conflicting
same-sequence records and out-of-generation observations cannot update cache.
Duplicate identical rereads never extend freshness. A new accepted sample has
at most 30 seconds remaining, bounded by capture age and elapsed host time;
once stale it stays stale until a strictly newer valid snapshot. Freshness is
in-process; a host restart reconstructs it from original capture time. This
does not provide durable monotonic clock state across host restarts.

Projection includes intent and adapter coverage from registration, unknown
deployment, and control effectiveness always not_assessed. Disabled services
remain disabled regardless of reachability. Pending or missing sample is
unknown; stale includes original state and check time. This milestone is a filesystem contract, not itself an API, dashboard update
or live OPA/SPIRE observation. Trusted directory ownership and a dedicated writable mount are
essential; the reader does not defend against a privileged host attacker
replacing the directory hierarchy during a read or a compromised collector
misrepresenting its own observations.

## Validation

Run from the repository root with supported Python 3.13 or 3.14:

```bash
python -m unittest dashboard.backend.test_service_observation -v
```

The targeted tests exercise real temporary files, rejection, scope separation,
atomic update failure, restart/replay, and stale behavior. Symlink cases can
skip when the OS disallows symlink creation. Docker and Desktop validation,
live network segmentation and adapter-specific response criteria are tracked
in the [validation backlog](../validation-todo.md).

## H02.2 implementation boundary

The [OPA adapter and sampler](../../dashboard/backend/observation_collector.py)
uses one fixed, unauthenticated GET to `http://opa:8181/health`. No endpoint,
header, credentials or transport setting is accepted from environment or
snapshot data. The [pinned OPA 0.70.0 health API](https://github.com/open-policy-agent/opa/blob/v0.70.0/docs/content/rest-api.md#health-api)
documents 200 with an empty JSON object for a healthy built-in policy query,
and 500 plus a documented error object when unhealthy. The adapter implements
those exact signatures; other statuses, wrong media type/encoding, malformed
or oversized responses, and unrecognized 500 bodies remain unknown.
Connection failure and timeout are unavailable; a timeout carries no status
under v1. No response body or provider detail is persisted. This is built-in
health only, not bundle/plugin readiness, policy correctness, authorization,
or deployment inventory.

One sequential probe starts on a ten-second interval; the entire async HTTP
operation has a three-second deadline, not merely a per-read timeout. The
response body has a 64 KiB cap, no compression or redirects, no environment
proxy and no persistent cookies. The host session's pinned HTTP client
dependencies are reused as a seven-pin, no-deps collector image lock. The
collector has a read-only root, no capabilities, no-new-privileges, an
explicit non-root numeric user/group, resource ceilings (128 MiB memory,
0.5 CPU, 32 PIDs), no published ports and only one writable directory.
It cannot start if root UID or GID is supplied. Resource ceilings are
configuration, not measured sizing; Docker/Desktop still need qualification.

The explicit [Compose overlay](../../compose.observation.yaml) attaches only
OPA and the collector to a separate internal network; OPA also keeps its
default network for the existing gateway. The collector is not on the
default, identity or experiment network and has no socket, credential or
data mount. Monitoring network membership permits connectivity to OPA itself,
not an application-layer authorization boundary. No automatic launcher or
dashboard registration is enabled yet. Base Compose and B03 remain unchanged.
The host operator supplies one canonical dedicated existing output directory,
scope/generation, the matching non-root UID/GID (on Linux use the output
owner's IDs), and explicit new/resume mode. Never use an existing lab or
sensitive directory. The Docker Desktop bind ownership and atomic replacement
semantics are pending.

New mode requires no final snapshot; resume mode requires a valid matching
final snapshot. Stop the previous writer before recreating with resume.
Do not automatically restart a failed writer or reset its sequence. A damaged
directory/generation requires a new registration and dedicated directory; H02.4
will own lifecycle and serialized registration. The host remains responsible
for exclusivity, generation state and cleaning temporary siblings left by
process termination. The current collector registers only OPA intent;
other component intent is unknown until trusted inventory is integrated.

### Reproducible acceptance

Default offline test (supported Python, pinned host environment):

```bash
python -m unittest dashboard.backend.test_observation_collector dashboard.backend.test_service_observation -v
```

Separate **explicit** local Docker acceptance (dedicated Docker context,
non-root host output ownership, no existing project modified). The test
creates a random project and temporary output directory, starts only OPA and
the collector, verifies the actual snapshot, inspects mount/network/port and
privilege boundaries, stops/restores OPA, checks strictly later unavailable
and available states, then recreates only the collector with resume. It
removes the disposable project in a finally block. No model or external
provider is called. Record Docker Engine/Compose version and OS; a shared
daemon or remote Docker context without local bind support is unsuitable.
On Linux use a non-root user/group with access to Docker; on Desktop validate
that the default numeric UID/GID 65532 can write the shared temporary
directory or set explicitly qualified EAS_OBSERVATION_UID/GID. No root
fallback is supported.

Bash:

```bash
EAS_RUN_OBSERVATION_INTEGRATION=1 python -m unittest dashboard.backend.test_observation_docker -v
```

PowerShell:

```powershell
$env:EAS_RUN_OBSERVATION_INTEGRATION = '1'
try { python -m unittest dashboard.backend.test_observation_docker -v }
finally { Remove-Item Env:EAS_RUN_OBSERVATION_INTEGRATION -ErrorAction SilentlyContinue }
```

The opt-in test is skipped by default. Record actual pinned image IDs and
advisories separately for the new collector image, and do not enable
automatic orchestration until H02.4/H02.5 acceptance. This implementation
does not qualify the live OPA image, Docker build, Compose merge, isolation
or Desktop bind mounts in environments without Docker.

## H02.3 — SPIRE readiness adapters

The fixed profile `opa-spire` extends the same registered snapshot with
exactly three sequential samples: OPA, SPIRE server, SPIRE agent. The
existing default OPA-only collector is unchanged. A trusted operator selects
the additional [identity observation overlay](../../compose.observation.identity.yaml)
after base, identity, and OPA observation overlays. This enables static
[server](../../infrastructure/spire/server.observation.conf) and
[agent](../../infrastructure/spire/agent.observation.conf) health listener
templates on port 8082 internally, while preserving all baseline D01
configuration and token generation. The agent template is mounted read-only
into the existing networkless bootstrap; the collector sees neither
bootstrap data nor Server/Workload API sockets. Server and agent retain the
identity network and join a separate internal identity-observation network;
OPA stays on its separate observation network, and only the restricted
collector joins both. No host ports are published by any of those services.
These are static design constraints; validate effective Compose and actual
container membership. SPIRE listeners bind on both attached container
interfaces; other trusted identity-network members can reach them. Network
membership does not constrain the reachable service ports or authenticate a
health response.

Verified against v1.11.2 upstream
[server](https://github.com/spiffe/spire/blob/v1.11.2/doc/spire_server.md#health-check-configuration),
[agent](https://github.com/spiffe/spire/blob/v1.11.2/doc/spire_agent.md#health-check-configuration),
[shared HTTP handler](https://github.com/spiffe/spire/blob/v1.11.2/pkg/common/health/health.go),
[cache](https://github.com/spiffe/spire/blob/v1.11.2/pkg/common/health/cache.go),
[server check](https://github.com/spiffe/spire/blob/v1.11.2/pkg/server/server.go)
and [agent check](https://github.com/spiffe/spire/blob/v1.11.2/pkg/agent/agent.go).
Both use native GET `/ready` with JSON subsystem details: 200 ready, 500
not ready. The adapter requires the correct role marker, an empty role
details object on 200, and on 500 allows null (initial check), empty role
details (aggregate failure), or the expected role-specific error field
(`get_bundle_err` or `make_new_x509_err`). Unknown/wrong/ambiguous role,
unexpected statuses or malformed responses are unknown. Duplicate JSON keys,
non-JSON constants, excess size and unsupported encoding are rejected.
Other subsystem details are opaque, never persisted or logged. These
markers are format checks, **not cryptographic service identities**.

The native shared checker caches readiness (one-second initial checks until
all ready, one-minute steady-state checks). The server top-level check
fetches its local bundle; the agent's top-level check probes its local
Workload API and only treats gRPC Unavailable as failing that call.
Therefore agent readiness may remain available during server interruption,
and a fresh collector sample can reflect cached native readiness rather than
a new upstream check. No token issuance, enrollment, SVID validity, workload
authorization, server dependency connectivity, or control effectiveness is
inferred. Verify those independently in D01/D06 and the lab assertions.

All three fixed checks share H02.2 bounds (three seconds per request,
64 KiB body, no redirects/proxies), at most three sequential requests per
batch, on ten-second start intervals without overlap/catch-up. Publish one
atomic snapshot only after all results. Profile changes require a **new
generation and dedicated output directory**, not resuming an OPA-only
snapshot as an identity snapshot. Intent for other services remains unknown.
No dashboard registration/inventory is implemented. Actual SPIRE enrollment
and outage/recovery have not been executed in the local environment.

### H02.3 live qualification after D01

First complete the existing [D01 bootstrap acceptance](../validation-todo.md#d01--spire-bootstrap)
on a dedicated Docker context. Run the H02.3 independent disposable project
test (same non-root output owner requirements as H02.2):

```bash
EAS_RUN_SPIRE_OBSERVATION_INTEGRATION=1 python -m unittest dashboard.backend.test_spire_observation_docker -v
```

```powershell
$env:EAS_RUN_SPIRE_OBSERVATION_INTEGRATION = '1'
try { python -m unittest dashboard.backend.test_spire_observation_docker -v }
finally { Remove-Item Env:EAS_RUN_SPIRE_OBSERVATION_INTEGRATION -ErrorAction SilentlyContinue }
```

The test starts only OPA, SPIRE server and collector before the agent;
expects independent server available / agent unavailable, then starts the
agent via D01 bootstrap and waits for both native readiness responses.
Inspect actual mount, isolated network membership, and no published ports;
stop/restart server separately from agent. Do not require agent to report
unavailable when server stops; record its actual cached/local state and
independent D01 evidence. Stop/restart the agent to validate a newer
unavailable and recovered observation. Finally remove only the random
project and its volumes/networks. Record pinned image IDs, Docker versions,
startup/recovery durations and actual readiness semantics. On Linux/Desktop,
verify writable mount and isolated network boundaries. This test is
explicitly skipped by default, not evidence of a real SPIRE run.

## H02.4 — Trusted registration, deployment inventory and dashboard integration

Deliver this increment in three independently reviewable slices:

| Slice | Status | Boundary |
| --- | --- | --- |
| H02.4a | Implemented; local fixture validation | Trusted host-owned scope registration, generation rotation/revocation, serialized refresh and versioned read-only API. |
| H02.4b | Implemented; fixture validation, live Docker pending | Trusted explicit deployment-state inspection, scoped to the exact registered project and generation; independent freshness, unknown and unavailable states. No Docker access from the dashboard. |
| H02.4c | Implemented; frontend fixtures and live API contract, desktop smoke pending | Dashboard scope selection and topology projection; display intent, deployment, observational availability/freshness and control effectiveness separately. |

### H02.4a — Local registration and API

The trusted operator runs the following commands in the pinned host environment
(Bash or PowerShell). These write only local registration metadata; they never
start or stop a deployment.

```text
python -m tools.manage_observations register lab01-demo --profile opa --enable gateway --disable openbao
python -m tools.manage_observations show lab01-demo
python -m tools.manage_observations list
```

A registration automatically enables its fixed OPA or OPA/SPIRE adapter set.
Other service intent is unknown unless explicitly declared; conflicting intent
is rejected. Intent is operator-declared, not verified deployment inventory.
SPIRE needs the additional identity overlay and D01 qualification.

Each registration receives a host-generated UUID generation and a new,
exclusive empty directory at
`data/observations/snapshots/<scope>/<generation>`. Only this exact directory
may be mounted writable in the collector; never mount the parent, registry DB
(`data/observations/registry.sqlite3`) or another scope. Metadata is restricted
to 64 active scopes and 4 KiB per record. No database is created by read-only
dashboard requests. Linked paths are rejected; the workspace and its registry
parent must remain under trusted local operator control.

Use the terminal's `show` output to set `EAS_OBSERVATION_SCOPE`,
`EAS_OBSERVATION_GENERATION` and the absolute `EAS_OBSERVATION_DIR`. Set
`EAS_OBSERVATION_MODE=new` for a fresh generation and explicitly qualify
non-root `EAS_OBSERVATION_UID`/`EAS_OBSERVATION_GID` and writable directory
ownership on the target platform. Use `resume` only for a stopped previous
writer and a valid matching snapshot. Use the explicit overlays and acceptance
steps above, not a broad parent-directory mount.

Before changing intent/profile, recreating the project or recovering an
unrecoverable sequence, stop the previous writer and rotate with the exact
current generation. For removal, stop the writer and revoke:

```text
python -m tools.manage_observations rotate lab01-demo --profile opa --enable gateway --expected-generation CURRENT_GENERATION
python -m tools.manage_observations revoke lab01-demo --expected-generation CURRENT_GENERATION
```

Supply the new complete intent when rotating; omitted declarations are unknown.
The expected-generation guard prevents a stale terminal from overwriting a
newer registration. Rotation/revocation do not stop containers or delete
directories; old and orphaned generation directories are retained for manual
cleanup after confirming no mounts or writers remain. Old output cannot be
ingested by the newly registered generation.

The local dashboard exposes only these read-only routes:

| Route | Result |
| --- | --- |
| GET /api/v1/service-observations | Versioned registered scope list (empty by default). |
| GET /api/v1/service-observations/{scope_id} | Versioned scope intent, ingestion diagnostic and normalized observations. |

Responses are no-store; unknown/invalid scope returns 404, a concurrent
generation change 409, and unavailable registry 503. No paths, raw snapshot
payloads, Docker handles, credentials or mutation endpoints are returned.
An in-process serialized reader refreshes the exact registered generation,
evicts replaced scopes, and rechecks registration before returning. This
preserves the monotonic freshness latch within the existing single dashboard
process, not across process restarts. B03 host-loopback checks remain unchanged.
Registration alone leaves deployment unknown and effectiveness not assessed;
no live deployment ownership is inferred from registration. H02.4b below
adds independently captured deployment state; H02.4c presents those dimensions. Live acceptance remains required.

Offline regression:

```bash
python -m unittest dashboard.backend.test_observation_registry -v
```

### H02.4b — Trusted deployment inventory

The explicit trusted terminal command inspects a **local** Docker context,
with a fixed read-only, project-filtered `docker ps --all --no-trunc` format.
It does not invoke Compose lifecycle actions, access container environments,
or accept custom Docker commands, filters or remote addresses. It uses the
existing local-context validation and bounded CLI capture (10-second listing,
256 KiB maximum accepted CLI output; at most 32 rows), rechecking the local
daemon identity around the query. Docker availability is **not** a startup
requirement; the dashboard never executes this command, invokes Docker or
mounts a Docker socket.

Use the registration's scope as the exact Compose project name (`-p`), and
its generated generation for all selected services. The opt-in observation
overlay now adds a generation label to the four base services and collector;
the separate identity overlay labels the SPIRE services and bootstrap.
For a registered OpenBao deployment explicitly append both
`compose.secrets.yaml` and `compose.observation.secrets.yaml` in addition to
base and observation (and identity overlays if required). The extra secret
overlay only adds the label; it does not enable a new network or expose a
secret. Unregistered/default Compose files remain unchanged. Do not adopt an
existing deployment by relabeling or recreating it in place; use a fresh
dedicated project/generation and the lifecycle above.

Example after starting the intended registered lab with the explicit overlay:

```text
python -m tools.manage_observations inspect lab01-demo --expected-generation CURRENT_GENERATION
```

Supply the current generation printed by the registration CLI. Exit zero
means a successful scoped inspection, not service health or control success.
A nonzero exit indicates no anchor, unavailable inspection, identity conflict,
or a concurrent change. A successful initial inspection requires a matching
generation-labeled container; empty results before binding are unknown, not
absence. Subsequent inspections must use the same context/daemon fingerprint.
The host-only registry remembers each previously observed service container
identity, including across absent results and inspection failures. A replaced
service container must start a new registered generation. Collector/bootstrap
auxiliaries are checked for matching scope/generation but may recreate within
the generation (collector resume still requires the previous valid snapshot).
A mixed generation, foreign project, unknown service, one-off container,
duplicate service or malformed response fails the entire inspection. This
initial implementation supports one container per service, not scaled
deployments. An operator with Docker/host administrative privileges is trusted;
labels are not cryptographic workload identity or proof of ownership by an
untrusted daemon.

| Docker inspection | Deployment projection |
| --- | --- |
| Running matching container | running |
| Created/exited/dead matching container | stopped |
| Paused/restarting/removing matching container | unknown |
| Service missing from a complete successful query on the bound daemon | absent |
| Missing anchor, failed or ambiguous query, changed daemon, or expired inventory | unknown |

The SQLite record is outside collector writable directories. It stores the
generation, start time of the inspection, normalized state map, daemon
fingerprint and previously observed service container IDs (private host
metadata, not returned by the API or CLI). Writes compare both generation and
previous record; concurrent inspection or rotation cannot overwrite a newer
registration. Rotation/revocation clears deployment inventory. Each detail
response retains the original independently refreshed collector health and now
contains deployment `state`, `observed_at`, `source`, `freshness` and a fixed
`reason`. The API uses a process-local monotonic freshness latch and 30-second
capture-time TTL; stale inventory projects unknown, not a stale running state.
Failed inspections promptly replace the state map with unknown, preserving
the private binding for a subsequent valid inspection. No automatic refresh
or recurring Docker invocation is added; a trusted operator must inspect
again within the freshness window. Control effectiveness remains not_assessed,
and declared disabled intent can coexist with an actually running service.

Offline regression:
```bash
python -m unittest dashboard.backend.test_deployment_observation -v
```

The existing explicit H02.2 Docker qualification now also registers the
disposable project, checks actual scoped running/stopped/running inventory and
absent gateway, independently of the OPA HTTP probe. Run it on Linux and Docker
Desktop with the non-root writable directory permissions and local context
described above. Further real mixed-generation/second-project/recreate/daemon
mismatch and stale-inventory qualification remain H02.5. No actual Docker
inspection was possible in the implementation environment.

### H02.4c — Dashboard scope selection and topology

Open **Services**. Host loopback (unscoped) remains the default and retains
the original B03 probes and refresh. Registered environments are optional:
the scope selector fetches the read-only registration list independently,
and an empty or unavailable list does not prevent host checks.

Select a registered scope. The client binds the selected scope ID and exact
generation, validates the versioned registration, complete allowlisted
seven-service set, intent, coverage and normalized status fields before
rendering. A malformed, mismatched, revoked or rotated generation cannot
populate the selected view. Refresh registered scopes and explicitly choose
the current generation after rotation; the client never silently substitutes
another generation or host-loopback data. Scope switches/unmounts abort
in-flight requests, and a request error removes the displayed scoped data.

The view has separate service cards and a selectable logical service topology.
The four base-service nodes show authored Lab 01 dependency edges, and the
three optional service nodes are separate. Edges are never presented as
measured traffic or discovered Docker membership. Node color and text represent
only collector health; the node inspector and cards show configured intent,
deployment with independent freshness, observed health with timestamp/reason,
adapter coverage, and explicit not-assessed control effectiveness. A running
service with disabled intent, or available health with stopped deployment,
is not harmonized into a single status.

Scoped reads automatically refresh ten seconds after a completed request
(eight-second deadline, no overlap) and support manual refresh. This only
reads existing trusted SQLite metadata and collector snapshots; it never
launches Docker inspection or mutation. The UI also checks both observation
timestamps and monotonic elapsed time every second. It conservatively expires
records after 30 seconds and latches expiry for the same capture across
rereads and clock rollback; only a strictly newer capture can renew it.
The backend remains authoritative for generation and freshness, and the
UI is sampled rather than instantaneous. An existing successful response may
remain visible until the next bounded read or expiry, including while a
refresh is pending.

Regression:

```bash
cd dashboard/frontend
node --experimental-strip-types --test tests/scoped-observations.test.mjs
npm test
npm run build
```

The TypeScript client was also exercised against an actual loopback FastAPI
instance with two temporary SQLite registrations, atomic synthetic observations
and trusted synthetic deployment records. All seven rows in each scope parsed,
with contrasting health and independent deployment/disabled intent. This
is not live Docker evidence. Browser interaction could not be verified here
because the installed Chromium launcher points to a missing binary. Desktop
acceptance: exercise no-scope and registry-unavailable default behavior,
two scopes and mid-request switching/rotation/revocation, stale health and
deployment independently, refresh/timeout recovery, topology selection,
keyboard focus, mobile layout, and dark/light contrast. See H02.5.

## H02.5 — Isolation and recovery acceptance

H02 implementation is complete; the parent is **Awaiting validation**, not
Complete. This increment adds a cross-layer offline acceptance suite and a
separate opt-in two-project Docker qualification. H04.1 offline synthetic
model work can proceed without treating unavailable live H02 checks as passed.

### Offline acceptance

```bash
python -m unittest dashboard.backend.test_observation_isolation -v
python -m tools.validate_workspace
```

The cross-layer tests use real temporary SQLite, atomic files, the actual
FastAPI read routes and deterministic clocks. They verify two independent
scope/generation records including enabled, disabled and pending state,
selective outage and recovery, independent deployment/health expiry,
same-generation resume, cross-scope replay, rotation, revocation and
unaffected neighbor. Deployment/health inputs are synthetic; these tests are
not evidence of Docker networking, deployed control effectiveness or live
workload identity. The offline validator now explicitly removes all five
Docker integration opt-in flags from child processes, including the three
observation flags, even if the parent shell set them.

### Explicit two-project Docker qualification

Use a dedicated **local** Docker Engine or Docker Desktop context, the
pinned host dependencies, Docker Compose, and a qualified non-root writable
bind owner/group as in H02.2. Do not use a shared production daemon or remote
Docker context. This test checks the existing pinned local-context/daemon
identity before each command, refuses a random project name collision, and
only creates two disposable OPA/collector projects with no published host
ports. It does not start Keycloak, registry, gateway, SPIRE, OpenBao or any
LLM. Build/pull of the pinned images may require network access, but no
external model requests are made. Allocate time for first image build and
the real 30-second stale window.

Bash:
```bash
EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION=1 python -m unittest dashboard.backend.test_observation_isolation_docker -v
```

PowerShell:
```powershell
$env:EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION = '1'
try { python -m unittest dashboard.backend.test_observation_isolation_docker -v }
finally { Remove-Item Env:EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION -ErrorAction SilentlyContinue }
```

| Qualification case | Required observed result |
| --- | --- |
| Independent projects | Exact registration and generation labels; only OPA and collector are started, no published ports, separate internal networks and sole writable output mounts; non-root/read-only collector and capability drop. |
| Cross-network reachability | Each healthy collector cannot connect directly to the other disposable project's verified OPA observation-network address; both still observe their own OPA. |
| Selective outage/recovery | Stop one project's OPA only; its health becomes unavailable and deployment stopped, neighbor remains available/running; restart restores a newer available check with same service identity. |
| Collector interruption and replay | Stop one collector; its health becomes stale and independent deployment inventory expires to unknown. Neighbor continues sampling. Copy the neighbor's real snapshot into the stopped writer directory; rejection cannot renew freshness. Restore the original snapshot and recreate the collector with resume; observe newer availability. |
| Replacement and rotation | Force-recreate one disposable OPA under the old generation; trusted inventory rejects changed service identity. Down the old project, rotate the registration and confirm copied old generation data is rejected; new deployment/collector must become available independently. |
| Revocation and cleanup | Down and revoke the first scope; its inventory is unavailable, the second scope continues independently. Cleanup attempts both projects and checks Docker container/network/volume labels for leftovers. If daemon identity changes, stop rather than clean another daemon; inspect and remove only the disposable test projects on the original context. |

Record platform, Docker and Compose versions, immutable image IDs printed by
the test, actual observations, cleanup and any failure. The executable test
is opt-in and was skipped locally because Docker is unavailable; no successful
live qualification is claimed. Continue to run the H02.2 and D01-dependent
H02.3 live qualification and the H02.4c desktop checklist separately. Close
H02 only after those actual acceptance results are recorded, including the
Linux and Docker Desktop mount/network semantics.
