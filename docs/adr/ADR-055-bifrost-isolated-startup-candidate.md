# ADR-055 — Bifrost isolated startup and Compose candidate

- Status: Accepted (H04.3c2a2ii implementation candidate; no live qualification)
- Date: 2026-12-27
- Related: [ADR-046](ADR-046-private-model-runtime-candidate.md), [ADR-050](ADR-050-bifrost-release-and-synthetic-route.md), [ADR-053](ADR-053-bifrost-private-role-runtime.md), [ADR-054](ADR-054-bifrost-vendor-config-candidate.md)

## Decision

Preserve the exact vendor Alpine runtime rather than copy a CGO binary into
the Debian Python image. The derived [Dockerfile](../../services/bifrost-model-gateway/Dockerfile)
uses the Go 1.27.4 Alpine builder digest from the [pinned upstream Dockerfile](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/Dockerfile)
and the exact reviewed Bifrost v2.9.2 OCI index. Build a static Linux
standard-library-only launcher with module/network access disabled. No package
installation in the final image, no additional runtime interpreter or host Go
requirement for the normal Python/TypeScript baseline. The builder OCI index, linux/amd64 and linux/arm64 child manifests and
config bytes were independently hash-checked against the Docker Hub
registry, including architecture and GOLANG_VERSION=1.27.4. This is
metadata verification, not layer download, signature or provenance.
Builder image provenance, actual derived image build/scan and vendor
runtime remain unqualified.

The embedded template is the ADR-054 renderer with a single conservative alias
placeholder, appearing in exactly two quoted values; offline Python regression
compares it structurally to the renderer at representative aliases and maximum
length. The launcher validates the exact canonical role descriptor and key shapes,
nonroot UID, private directory/regular file ownership and permissions,
no symlink/hardlink/FIFO, bounded reads through an open directory descriptor,
and exactly three role files. Only fixed private role paths are used.

Require a fresh empty 0700 /app/data, owned by the staged nonroot UID, actual
tmpfs filesystem type with a maximum of 128 MiB and an exact dedicated mount
entry in /proc/self/mountinfo with rw/nosuid/nodev/noexec. Refuse persistent
or reused data instead of allowing vendor default bootstrap. Write only five
exclusive 0600 files, configuration last; any failure prevents vendor exec.
A partially populated or reused mount is deliberately not repaired/reset.
The vendor config store is confined to this mount; it may contain resolved
secrets, so the entire store is sensitive and not evidence. The image's
declared data volume must be overridden by tmpfs, not an anonymous volume.
Actual mount options, owner and size depend on Docker and require qualification.

Local catalog formats are based on pinned [pricing parser](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/framework/modelcatalog/datasheet/sync.go),
[parameter parser](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/framework/modelcatalog/datasheet/params.go),
[MCP library envelope](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/framework/modelcatalog/mcp_library_sync.go)
and [OpenAPI path validation](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/framework/configstore/clientconfig.go).
Pricing and parameter maps contain only the exact synthetic alias and openai
chat mode (zero fixture cost, chat completion endpoint only); no real pricing
or actual capability assertion. MCP catalog is an empty servers envelope;
the OpenAPI document has empty paths and no remote references. Relative OpenAPI
path is beside config.json, and the launcher changes to that directory.
The pinned server's Bifrost MCP options require a configured public base URL
to load tools; none is configured. Actual vendor catalog loading and absence of
external attempts are not inferred from these inputs.

Generate a fresh 32-byte admin password independent of inference and upstream
keys, pass only those three values and fixed HOME/TMPDIR via exec environment,
never argv/config/logs. Fixed /app/main flags: /app/data, 172.29.252.11:8080,
error-level JSON logs. No vendor default entrypoint, shell or alternate command;
only the literal probe argument selects a bounded two-second unauthenticated
GET /health, no proxy, redirect or compression, exact 1 KiB JSON body contract,
no model traffic. Readiness does not establish enforcement. Wrapper errors
emit a single generic denial; Docker logging is disabled, but actual vendor
logging and persistence need independent acceptance.

## Isolated candidate

[Standalone Compose](../../compose.bifrost-model-gateway.candidate.yaml)
uses a distinct explicit bifrost-model-candidate profile and the same four
roles and three fixed internal IPv4-only isolated bridge slots as LiteLLM.
Only ingress has the durable authority mount; workload has none, gateway
and upstream receive only their own read-only role. Gateway adds the bounded
private tmpfs over /app/data; other existing least-privilege restrictions
are unchanged (nonroot, read-only root, dropped capabilities, no forwarding,
no published ports, no default network, no logs, no restart).
Neither default stack nor registered deployment workflow references this
candidate yet. Do not launch raw Compose or merge with another stack.
Same slots intentionally conflict; c2b must preserve the one-daemon
lease, provider-specific exact image/profile arguments, registry and
resource guards; do not allow concurrent or unregistered deployment.

## Validation and remaining acceptance

Native Linux Go 1.27.4 tests exercise role/mode/link/FIFO/size/canonical
denials, separate runtime-only secret environment, local catalog inputs,
exclusive file writes, empty-storage requirement, mountinfo contract and
actual bounded loopback HTTP readiness including wrong type, malformed,
duplicate, oversized and redirect denial. These are not a vendor process
or actual mount qualification. Python static tests cover template parity,
immutable image specifications, private network/role boundary, no default
or registered launch and exact health/bind constants. Run native tests with
a matching compiler on Linux:

    cd services/bifrost-model-gateway
    CGO_ENABLED=0 GO111MODULE=off GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -v main.go main_test.go

Native tests passed all six top-level cases (22 subtests), with no skips.
Native go vet passed. The pinned-version Go compiler built static Linux amd64 and arm64 binaries
(the latter cross-compiled, not executed). The amd64 binary denied missing
role and unsupported CLI arguments with a generic error. In a separate
interop test, the native reader reopened an actual Python-staged
maximum-length alias role, rendered structurally identical configuration
to the Python renderer, excluded raw service keys and left all role files
unchanged. Exact pinned source-schema hash/check passed again on Python
3.13.5 and 3.14.11; 174/174 combined targeted regressions on both (five new).

Full pinned Linux Python 3.13.5 passed all eight gates, 825/834 regressions (294 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn
deprecation warnings remain. The initial environment lacked pip; installed
the environment tooling and ran the complete validation again.

The normal baseline does not require host Go. Native tests are separate
from Python baseline; Docker build and qualification remain pending.
Actual Bifrost health, virtual/admin key isolation, no direct bypass,
SQLite/database lifecycle, local catalog behavior, no unintended egress,
effective retry behavior, exact image/scan and actual cleanup remain
H04.3c2b/d. Do not claim provider readiness from launcher, template,
or Compose static checks.
