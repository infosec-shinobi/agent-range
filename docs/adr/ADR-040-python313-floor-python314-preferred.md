# ADR-040 — Python 3.13 minimum, Python 3.14 preferred

**Status:** F05.2f implementation; hosted, container and manual acceptance
remain pending. This supersedes the runtime floor in
[ADR-036](ADR-036-python-runtime-and-host-dependency-policy.md) and interpreter
selection in [ADR-037](ADR-037-control-api-lock-and-python314.md), not the
separate lock, audit or byte-preservation policy.

## Decision

The owner requested retirement of Python 3.12 and continuation of development;
adopt the recommended 3.13 minimum with 3.14 preferred. Retain a minimum
version gate rather than a maximum-version gate; untested combinations are not
certified. Recreate existing 3.12 or older virtual environments. Preserve
ignored evidence and Free Lab state; do not delete data or Docker volumes.

- Host launcher, manifest-dependent entry points, dashboard backend package,
  validator and audit entry points reject Python 3.12 and older before work.
- Four cross-platform baseline lanes (Linux Bash, Windows PowerShell 5.1 and
  7+, macOS Bash) target 3.13; the dedicated Linux 3.14 lane remains. The
  isolated control API check, independent advisory audit and explicit manual
  Lab 01 Docker host workflow target 3.14. Windows/macOS 3.14 and future
  interpreters need separate qualification. No gate, timeout, permissions or
  artifact scope is weakened.
- Retain the 24 host and 21 separate service exact dependency pins (including
  the unrelated `pycparser==3.12` library version); verify wheel-only installs,
  installed inventory, pip consistency and three independent advisory scopes.
- All three repository Python container bases (control API, SPIRE bootstrap,
  Free Lab experiment) select the same multi-architecture official immutable
  Python 3.14 slim Debian Bookworm index. The control API previously used an
  unpinned slim tag; it now joins the existing digest-pin strategy. No change
  to user IDs, mounts, network permissions, service contract or lifecycle
  ownership. Do not implicitly recreate containers or adopt existing ones.
- Document actual runtime/image acceptance separately. Existing owned Free Lab
  deployments retain their recorded resources; rebuild/redeploy only through
  documented scoped lifecycle operations and never assume that changing a base
  image has migrated a running environment.

## Image provenance

On 2026-12-24 queried the official Docker Hub Python tag
`3.14-slim-bookworm` and the Docker Distribution manifest endpoint
`https://registry-1.docker.io/v2/library/python/manifests/3.14-slim-bookworm`
with OCI index and Docker manifest-list Accept types. The registry's returned
Docker-Content-Digest equals the independently computed SHA-256 of the response
bytes:

```text
python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
```

Linux amd64 child `sha256:e08165d28f0b838b25aba0a791cbea74e5d7e1136c20b45652d70ce0e0663e2a`;
Linux arm64 child `sha256:424829d39445ded40211563e5d53fa5d492660fd3921e8e6deeb5202e78069ba`.
These are verified registry index metadata, **not** pulled images, builds, OS
advisories, actual runtime or architecture acceptance. Docker unavailable in
the development executor; requalify all affected services, actual built/running
IDs, provenance and advisory results on a supported dedicated Docker host.

## CI failure diagnosis boundary

H03 exact hosted run 51647647891 failed Windows PowerShell 7 retirement-facts
fixture setup and macOS backend deadline. F05.2f bounds the previously
unbounded pagination test to its known nine reports and detects cursor cycles
immediately; adds fixed scenario/outcome/HTTP/cleanup diagnostics to the
retirement fixture error. No retries, no extended deadlines, no changed
production route logic or assertion outcomes. These changes improve diagnosis,
not prove a root cause or fix those hosted failures. Review the exact new
candidate and retain unresolved gates in [validation backlog](../validation-todo.md).

[Platform validation](../platform-validation.md) ·
[Release checklist](../release-checklist.md) ·
[System requirements](../system-requirements.md).
