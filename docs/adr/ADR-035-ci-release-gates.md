# ADR-035 — Hosted CI and independent release gates

**Status:** Accepted design and implemented F05.1; hosted acceptance and
dependency remediation pending.

## Context

F04 established a fixed non-Docker host validation command with a versioned
JSON report. Windows/macOS execution and live services cannot be assumed
from local Linux test results. Historical Settings tests intermittently
observed 409/409 when concurrent writers expected one acknowledged result.

## Decision

Use a read-only GitHub-hosted push/PR/manual workflow with Linux Bash,
Windows PowerShell 5.1 and 7+, and macOS Bash matrix lanes. Set finite job
budgets, no matrix fail-fast, no untrusted-target PR trigger, no persisted
checkout credential, no application secrets or service containers. Pin
official actions to full reviewed commit SHAs. Each lane installs the
committed host and npm locks and invokes F04 unchanged. Select literal-shell
steps with matrix conditions, not a dynamic step shell expression (rejected
by GitHub in the first hosted run). Retain only
specific validation summary artifacts; failed setup is not a pass.

Separately scan the exact Python host pin inventory (including conditional
pins) through a dedicated pip-audit environment and the npm lock through
npm audit. Keep online advisory checks out of F04's default offline flow.
Use strict result validation, distinct findings/unavailable/pass statuses,
and an independent report. Include all affected package/advisory pairs
without inflating exact duplicate IDs. Never auto-fix dependency versions
or suppress audit failures. The initial host scan has actual unresolved
findings, so a reviewed remediation increment precedes release acceptance.
No branch protection, release, tag or deployment is automated.

For Settings PUT only, give SQLite a bounded one-second busy timeout,
rather than immediately abandoning an already staged valid update during
a short lock conflict. The single immediate transaction still performs
the revision comparison and commit. Do not retry a transaction, alter
retention lock ordering, change read/pin/cleanup timeouts, or hide a stale
revision. Persistent contention remains 409 with unchanged acknowledged
state. A held real reader/commit regression reproduces the zero-timeout
failure mechanism; the intermittent original two-writer pattern was not
reproduced by the 100-attempt pre-change stress exercise.

## Consequences

One workflow consumes the same baseline users can invoke locally. Tests
and advisory scans are separate gates, and no result implies compliance,
production security or interactive/Docker acceptance. Local tests verify
the workflow policy and audit failure semantics, not actual hosted
execution. Existing platform acceptance remains queued. See the
[release checklist](../release-checklist.md) for observed scan outcomes,
limits and remaining work.
