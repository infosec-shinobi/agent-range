# F05 — CI, dependency audit and release acceptance

[Roadmap](../ROADMAP.md#build-snapshot) · [Platform matrix](platform-validation.md) ·
[Validation backlog](validation-todo.md) · [ADR-035](adr/ADR-035-ci-release-gates.md)

This is a release **candidate** checklist, not an announcement of a release.
Build/fixture success does not establish enterprise control effectiveness,
framework compliance, production readiness or absence of vulnerabilities.
No release tag, package publishing, deployment, required-check settings or
branch protection are changed by the workflow.

## F05.1 — CI implementation

The [validation workflow](../.github/workflows/validation.yml) runs on pushes
to main, pull requests targeting main, and explicit manual dispatch.
It uses GitHub-hosted ephemeral runners, read-only contents permission,
no persisted checkout credentials, no repository secrets, no
`pull_request_target`, no service containers, and no opt-in Docker flags.
Repeated pushes to the same ref cancel superseded runs; the matrix itself
does not fail fast, so one host failure does not hide other host results.

| Job | Runner image | Shell | Runtime lane |
| --- | --- | --- | --- |
| Baseline (linux-bash) | ubuntu-24.04 | Bash | Python 3.12 / Node 24 |
| Baseline (windows-powershell-7) | windows-2025 | PowerShell 7+ | Python 3.12 / Node 24 |
| Baseline (windows-powershell-5.1) | windows-2025 | Windows PowerShell 5.1 | Python 3.12 / Node 24 |
| Baseline (macos-bash) | macos-15 | Bash | Python 3.12 / Node 24 |
| Dependency audit | ubuntu-24.04 | Bash | pip-audit 2.10.1 / bundled npm on Node 24 |

The two Windows jobs check the actual shell version before declaring the
shell label. Each baseline creates an isolated venv, installs the Python
host lock, runs npm ci with the frontend lock, and invokes the F04 validator
on that specific checkout. Runtime patch versions, runner images and
auditor transitive dependencies are not fully immutable; the reports record
observed Python, Node and npm versions rather than claiming byte-identical
builds. Actual host/version support is limited to observed results.

The four baseline jobs upload only `data/validation/ci-report.json` with
separate matrix and run-attempt artifact names. The audit job uploads only
`data/validation/dependency-audit.json`. Retention is 14 days. A failed
validation/audit still attempts to upload its summary; missing summary is an
error. If installation or setup stops before a summary is generated,
inspect that failed step instead of treating absence of a report as a pass.
No evidence, real data, settings database, whole workspace, dependency
cache, logs or credentials are uploaded as artifacts by this workflow.
Initial CI execution/acceptance requires review of the actual run jobs and
reports; local YAML/policy tests cannot prove that hosted runners executed.

The [first hosted run (51255774328)](https://github.com/infosec-shinobi/agent-range/actions/runs/51255774328)
at `b49b948` failed before any jobs were scheduled. GitHub's annotation
rejected `matrix.shell` expressions in the step shell field. F05.1 follow-up
uses explicit literal Bash, PowerShell 7 and Windows PowerShell 5.1 steps
selected by matrix conditions; Windows setup checks native command exit
codes explicitly. Three local workflow policy regressions pass, including
shell lane selection and success/failure artifact conditions. Hosted
acceptance remains open until actual jobs and reports are reviewed.

Follow-up at clean revision `72dcb4b`: Linux x86-64/Bash (existing
pinned app environment, not a clean install), all eight checks passed,
557/562 regressions (238 tools, 252 backend, 72 frontend; five skips).
The [corrected hosted run 51256306287](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287)
scheduled all five jobs. Linux job logs confirm the same 557/562 results
and all eight gates, including packaged smoke, and successful report
artifact upload. The independent audit logged Python findings and npm
pass, exited 1, and uploaded its report. The overall release gate remains
blocked. Windows PowerShell 7, Windows PowerShell 5.1 and macOS Bash
were still in progress at the observation; recheck all three, inspect their
actual counts/skip reasons and artifact uploads before acceptance. This
**documentation-only** observation commit uses `[skip ci]` so a new main
push does not cancel the active run. No new code or configuration is in
that commit and it is not an exact-commit CI pass or a release waiver.
F05.2 must run the full gate on its resulting exact candidate.

Later result from the same run: [Windows PowerShell 5.1 job](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287/job/158327461447)
completed **failure**. The tools suite reported 205 tests, one failure,
nine errors and three skips (several class setup failures prevented tests
from running). Backend 252 tests, two skips, zero failures/errors;
frontend 72 tests passed; production build and packaged ASGI smoke
passed. The failed validation still uploaded its JSON report.

- Exact Lab 01 manifest digest mismatch cascaded into seven ATLAS test
  errors and one historical-manifest assertion failure. Locally hashing
  the unchanged manifest bytes after replacing LF with CRLF yields the
  **exact** observed Windows digest `f6f87936523b304cb75e3cc33368672b674f6062581f1590ab2bd14f1d4bc362`;
  LF yields the expected `22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335`.
  Fix checkout byte preservation for pinned inputs (e.g. reviewed
  `.gitattributes` LF policy), not the expected digest or fail-closed check.
  Test fresh CRLF-configured Windows checkout.
- Two real closed-authority tests in containment and retirement timed out
  at the outer HTTP response read instead of observing expected 503 and
  zero protected effects. Investigate deterministic unavailable-port
  reservation and outer/inner timeout budgets; port reuse and equal
  timeout budgets are hypotheses, not confirmed causes. Preserve the
  network failure assertions, bounded execution and zero-effect checks.

PowerShell 7 and macOS were still running after this observation.
Record their actual results during F05.2 as well. This follow-up
documentation-only commit also preserves the active workflow.

Local F05.1 candidate validation (Linux x86-64/Bash, Python 3.12.16, Node
24.24.0, npm 11.21.3, dirty worktree from `163b082` with existing pinned
app environment): eight automated F04 checks passed. Tools 234/237,
backend 250/252, frontend 72/72; total 556 passed, five opt-in/optional
skips (no failures). Production build and packaged ASGI smoke passed;
existing Vite large-chunk warning. Final 11 audit/workflow regressions
passed after dedup refinement. No clean-install or interactive browser
claim from the local baseline.

The selected official actions are pinned to reviewed full commit IDs:
[checkout v6.0.2](https://github.com/actions/checkout/releases/tag/v6.0.2),
[setup-python v6.2.0](https://github.com/actions/setup-python/releases/tag/v6.2.0),
[setup-node v6.2.0](https://github.com/actions/setup-node/releases/tag/v6.2.0),
[upload-artifact v6.0.0](https://github.com/actions/upload-artifact/releases/tag/v6.0.0).
See [GitHub secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use)
and [hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
Re-review publisher provenance, runner requirements and action changes before
updating pins. No claim these are the latest releases.

## Dependency audit

The online audit is separate from the non-Docker F04 baseline. It needs
registry/advisory-service connectivity and a dedicated auditor environment;
it never installs or upgrades application dependencies or starts Docker.

- **Python:** [pip-audit 2.10.1](https://pypi.org/project/pip-audit/2.10.1/)
  with `--strict --no-deps --disable-pip` scans an exact inventory from the
  host version lock, including both conditional Windows/Python pins.
  The marker-free inventory is for advisory lookup only, not an install
  file or a dependency-resolution proof. Each pin must have a matching
  result; skipped, missing or inconsistent rows fail the audit.
- **npm:** `npm audit --package-lock-only --audit-level=low --json`
  checks the committed frontend lock (including development dependencies).
  Nonzero command exit, findings, missing/incomplete summaries or unavailable
  scanners fail the combined audit. A validated nonempty audit summary is
  required; no findings is not the same as no scanner result.
- Reports preserve the raw Python advisory-row count and deduplicate exact
  package/version/advisory-ID pairs (aliases may still represent the same
  underlying issue); npm reports affected package counts by severity. They
  include observed versions and sanitized findings, not raw scanner errors,
  descriptions, URLs or local paths. Both scanners are attempted independently.
- No automatic fix, ignore list, severity waiver, retries at the project
  level, or `continue-on-error`. Audit failures block the candidate.
  The optional MCP SDK, container image packages/layers, OS, unpinned
  transitive control-api container requirements, and auditor environment
  itself are outside this host/frontend lock audit and need separate review.

Run from the repository root in a clean disposable checkout. This creates
an independent auditor venv under the ignored validation directory.

Bash (Linux/macOS):

```bash
python3.12 -m venv data/validation/audit-venv &&
data/validation/audit-venv/bin/python -m pip install pip-audit==2.10.1 &&
data/validation/audit-venv/bin/python -m tools.audit_dependencies
```

PowerShell (Windows):

```powershell
py -3.12 -m venv data/validation/audit-venv
if ($LASTEXITCODE -ne 0) { throw "Auditor venv setup failed" }
.\data\validation\audit-venv\Scripts\python.exe -m pip install pip-audit==2.10.1
if ($LASTEXITCODE -ne 0) { throw "Auditor install failed" }
.\data\validation\audit-venv\Scripts\python.exe -m tools.audit_dependencies
if ($LASTEXITCODE -ne 0) { throw "Audit did not pass; review the JSON summary" }
```

The report is written to a fresh `data/validation/audit-<unique>.json`
(default); `--report` specifies a new path. Report creation never overwrites
a prior artifact. Review the recorded commit, dirty state and scanner
versions. For an unavailable scan, inspect setup/connectivity to the
advisory service and rerun explicitly; never label it clean.

## Initial dependency audit observation — 2026-12-23

Actual Linux development candidate (base `163b082`, dirty F05 worktree),
pip-audit 2.10.1 in a separate freshly installed auditor venv and npm
11.21.3. Both online scanners returned parseable full results. The Python
scanner inspected all 24 host pins, including conditional entries, and
returned 20 rows, 11 distinct package/version/advisory-ID pairs after
deduplication. The npm scanner reported 216 dependencies and zero findings.
Overall audit exit 1 — **release blocked**.

| Package / pinned version | Distinct reported advisory IDs |
| --- | --- |
| anyio 4.9.0 | PYSEC-2026-4024, PYSEC-2026-4025 |
| certifi 2025.4.26 | PYSEC-2026-4320 |
| idna 3.10 | PYSEC-2026-215 |
| starlette 0.46.2 | PYSEC-2026-161, PYSEC-2026-1941, PYSEC-2026-1942, PYSEC-2026-2280, PYSEC-2026-2281, PYSEC-2026-248, PYSEC-2026-249 |

These are observed scanner identifiers, not proof of exploitability. A separate
patch-version cross-check below confirms the corresponding published advisories,
but not the application-specific impact, severity assessment or eleven
unique root causes. The advisory service can change. No lock versions have been
updated during F05.1. This is a real outstanding security review, not a
test flake. F05.2 must verify publisher advisories and fixed versions,
review FastAPI/Starlette compatibility and the remaining pins, update
candidate locks deliberately, repeat the baseline and online audit, and
record the new results. No ignored advisory or blanket exception.

### F05.2 preliminary advisory triage

A repeat four-package scanner query returned the same 11 distinct IDs.
The following patch versions agree with the published advisory pages or
GitHub-reviewed advisory database (checked 2026-12-23). These are minimum
corrective-version candidates for the **observed** advisory set, not an
installed/resolved lock or a guarantee against new advisories.

| Package | Published advisories (GHSA) and patched versions | Candidate floor |
| --- | --- | --- |
| AnyIO | [5p39-cfhj-2xmp](https://github.com/agronholm/anyio/security/advisories/GHSA-5p39-cfhj-2xmp) 4.14.2; [82r6-8w77-94w6](https://github.com/advisories/GHSA-82r6-8w77-94w6) 4.14.2 (reviewed database; publisher page inaccessible) | 4.14.2 |
| Certifi | [6q48-6c7w-9gw2](https://github.com/certifi/python-certifi/security/advisories/GHSA-6q48-6c7w-9gw2) 2026.10.18 | 2026.10.18 |
| IDNA | [65pc-fj4g-8rjx](https://github.com/kjd/idna/security/advisories/GHSA-65pc-fj4g-8rjx) 3.15 | 3.15 |
| Starlette | [2c2j-9gv5-cj73](https://github.com/Kludex/starlette/security/advisories/GHSA-2c2j-9gv5-cj73) 0.47.2; [7f5h-v6xp-fcq8](https://github.com/Kludex/starlette/security/advisories/GHSA-7f5h-v6xp-fcq8) 0.49.1; [86qp-5c8j-p5mr](https://github.com/Kludex/starlette/security/advisories/GHSA-86qp-5c8j-p5mr) 1.0.1; [wqp7-x3pw-xc5r](https://github.com/Kludex/starlette/security/advisories/GHSA-wqp7-x3pw-xc5r) 1.1.0; [x746-7m8f-x49c](https://github.com/Kludex/starlette/security/advisories/GHSA-x746-7m8f-x49c) 1.1.0; [jp82-jpqv-5vv3](https://github.com/Kludex/starlette/security/advisories/GHSA-jp82-jpqv-5vv3) 1.3.0; [82w8-qh3p-5jfq](https://github.com/Kludex/starlette/security/advisories/GHSA-82w8-qh3p-5jfq) 1.3.1 | 1.3.1 |

The existing installed FastAPI 0.115.12 package metadata requires
`starlette>=0.40.0,<0.47.0`. Simply changing the Starlette pin is
therefore inconsistent. Resolve a compatible FastAPI/Starlette pair and
its transitive requirements in a separate fresh environment, review
Python support (documented 3.10–3.13 candidate range), test relevant
HTTP/ASGI, SSE, authorization and evidence boundaries, and re-run all
baseline and advisory checks. The separately installed control API
(`services/control-api/requirements.txt`) also has its own FastAPI pin
and runtime scope; review it separately rather than implying host lock
remediation covers containers. No dependency changes yet.

A preliminary pip wheel-only dry-run (no application installation or
version-lock modifications) retained direct Uvicorn, HTTPX, JSON Schema
and PyYAML pins while requesting the four patch floors and a compatible
FastAPI. The unconstrained Python 3.12 resolution selected FastAPI 0.168.4
and Starlette 1.11.2, both requiring Python >=3.11. A second dry-run with
`--python-version 3.10` selected FastAPI 0.162.5 and Starlette 1.7.0,
with both declaring Python >=3.10; also AnyIO 4.16.0, Certifi 2026.11.20
and IDNA 3.22. This is a resolver/metadata observation only, not endorsement,
a clean audit, a portable lock, or an actual Python 3.10 run (environment
markers may still differ). Review smaller compatible changes and new
transitives, exercise the candidate in actual supported interpreters and
hosted platforms, and retain existing minimum Python support unless the
owner explicitly accepts a documented change.

## Settings concurrency investigation

The historically intermittent 409/409 from competing settings PUT requests
is consistent with the previous SQLite zero-second busy timeout: a writer
which has staged a valid snapshot can fail immediately when a brief reader
still holds a shared rollback-journal lock at commit. The original
two-writer test passed 100 consecutive attempts before the change; the
original intermittent pair of failures was not reproduced in that stress
run. A controlled **real SQLite reader/commit** regression did fail before
the change (writer finished immediately instead of waiting).

Only Settings PUT now requests a one-second SQLite busy timeout (per lock
wait, not a total HTTP deadline). Keep its single `BEGIN IMMEDIATE`
transaction, revision comparison, atomic commit and existing 409/503
mapping. No transaction retry, blind overwrite, execution marker change
or new storage schema. Read, pin and retention transaction connections
remain zero-wait. Long-held writer contention returns the existing busy
409; an enabled retention cleanup holds its original policy throughout its
transaction. After the fix, the controlled reader and same-revision
contender return 200/409, long-held lock returns busy 409 without changing
acknowledged settings, and the original two-writer test passed 100 more
consecutive attempts. Settings/retention targeted suite passed all 25
tests in Linux. Windows/macOS filesystem and actual hosted acceptance
remain to be observed.

## Release candidate checklist

- [x] Shared F04 command and CI workflow implemented; local policy and
  negative report tests pass.
- [x] Local advisory audit executed; host findings **block release**.
- [ ] Clean exact commit on all four CI lanes, archived validation reports
  with all eight required automated checks, inspect actual skip reasons.
- [ ] Review/remediate Python findings and re-run both online audits; no
  skipped/unavailable scan or unresolved finding treated as pass.
- [ ] Verify container image/base image and separately installed dependency
  advisories where relevant. Record exact image versions/digests and scope.
- [ ] Review changed manifests, control IDs, schema/contract and historical
  evidence compatibility. Back up prior state before any migration.
- [ ] Complete applicable manual/browser, local Docker and human-review
  checklists; verify exact run identity, evidence scope, cleanup, no secrets
  in exports, error/recovery behavior, and both desktop shell paths.
- [ ] Record known limitations, tested versions/platforms, dependency results,
  deferred items, release notes and rollback/recovery instructions.
- [ ] Owner reviews the exact candidate and chooses tag/distribution
  separately. No release or deployment is triggered automatically.

## Unreleased notes

- Added unified cross-platform CI and versioned validation/report artifacts.
- Added independent Python and npm advisory gate and a release checklist.
- Settings PUT briefly waits for a SQLite busy lock while retaining revision
  conflicts and fail-closed storage behavior.
- E08 native walkthroughs and historical evidence contracts are unchanged.
- Initial online audit surfaces unresolved host advisories; no release is
  recommended before reviewed remediation and applicable acceptance.
