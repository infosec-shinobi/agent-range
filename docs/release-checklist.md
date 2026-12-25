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
| Baseline (linux-bash) | ubuntu-24.04 | Bash | Python 3.13 / Node 24 |
| Baseline (windows-powershell-7) | windows-2025 | PowerShell 7+ | Python 3.13 / Node 24 |
| Baseline (windows-powershell-5.1) | windows-2025 | Windows PowerShell 5.1 | Python 3.13 / Node 24 |
| Advisory baseline (macos-bash), separate manual workflow | macos-15 | Bash | Python 3.13 / Node 24 |
| Baseline (linux-bash-python314), added F05.2c | ubuntu-24.04 | Bash | Python 3.14 / Node 24 |
| Dependency audit | ubuntu-24.04 | Bash | Python 3.14 / pip-audit 2.10.1 / npm on Node 24 |
| Control API, added F05.2c | ubuntu-24.04 | Bash | isolated Python 3.14 version lock and contract tests |

Current table reflects F05.2f runtime migration and 2026-12-24 temporary owner-directed macOS exception. macOS is now [manual/advisory](../.github/workflows/macos-advisory.yml), not blocking automatic CI or release candidates. Review January–February 2027; do not claim macOS support without passing actual qualification. Linux and both Windows lanes, service/audit and Docker/manual acceptance remain required. The macOS workflow reports genuine failures; no continue-on-error or suppression. Historical 3.12 results below are retained unchanged. See [ADR-040](adr/ADR-040-python313-floor-python314-preferred.md).

The two Windows jobs check the actual shell version before declaring the
shell label. Each baseline creates an isolated venv, installs the Python
host lock, runs npm ci with the frontend lock, and invokes the F04 validator
on that specific checkout. Runtime patch versions, runner images and
auditor transitive dependencies are not fully immutable; the reports record
observed Python, Node and npm versions rather than claiming byte-identical
builds. Actual host/version support is limited to observed results.

The baseline jobs upload only `data/validation/ci-report.json` with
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

PowerShell 7 and macOS were still running after this observation. The final
hosted results are now known:

- [PowerShell 7](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287/job/158327460962):
  tools 205 run, one failure, ten errors, three skips; same digest and
  two authority timeouts, plus a separate containment read connection
  abort (WinError 10053). Backend 252 run, two skips, no failures/errors;
  frontend/build/smoke passed, report uploaded.
- [macOS Bash](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287/job/158327461570):
  tools 238 run, three skips, no failures/errors; backend process timed
  out at the validator's 600-second limit, no test count accepted;
  frontend/build/smoke passed, report uploaded. Investigate the slow or
  blocked backend path before changing its budget; preserve failure
  semantics. These are new acceptance blockers, not waived results.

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
  host version lock, including the conditional Windows pin (the former Python <3.11 exceptiongroup pin was removed in F05.2a).
  The marker-free inventory is for advisory lookup only, not an install
  file or a dependency-resolution proof. Each pin must have a matching
  result; skipped, missing or inconsistent rows fail the audit.
- **Control API Python:** scan the separate Linux/Python 3.14 service version
  lock using the same strict exact-inventory scanner and a distinct
  `control_api_lock_audit` row. All three checks are independently
  attempted; any unavailable result or finding blocks the combined gate.
  Audit JSON schema version 2 identifies the expanded three-check scope.
- **npm:** `npm audit --package-lock-only --audit-level=low --json`
  checks the committed frontend lock (including development dependencies).
  Nonzero command exit, findings, missing/incomplete summaries or unavailable
  scanners fail the combined audit. A validated nonempty audit summary is
  required; no findings is not the same as no scanner result.
- Reports preserve the raw Python advisory-row count and deduplicate exact
  package/version/advisory-ID pairs (aliases may still represent the same
  underlying issue); npm reports affected package counts by severity. They
  include observed versions and sanitized findings, not raw scanner errors,
  descriptions, URLs or local paths. All three scans are attempted independently.
- No automatic fix, ignore list, severity waiver, retries at the project
  level, or `continue-on-error`. Audit failures block the candidate.
  The optional MCP SDK, container image packages/layers, OS, actual
  installed container inventory, and auditor environment itself are outside this host/frontend lock audit and need separate review.

Run from the repository root in a clean disposable checkout. This creates
an independent auditor venv under the ignored validation directory.

Bash (Linux/macOS):

```bash
python3.14 -m venv data/validation/audit-venv &&
data/validation/audit-venv/bin/python -m pip install pip-audit==2.10.1 &&
data/validation/audit-venv/bin/python -m tools.audit_dependencies
```

PowerShell (Windows):

```powershell
py -3.14 -m venv data/validation/audit-venv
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
Python support (then documented 3.10–3.13 candidate range; now superseded by the owner decision below), test relevant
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
owner explicitly accepts a documented change. The owner has since approved
Python 3.12 as the new minimum; 3.10 and 3.11 are no longer supported.

## F05.2a — Python 3.12+ policy, host dependency remediation and checkout bytes

See [ADR-036](adr/ADR-036-python-runtime-and-host-dependency-policy.md).

Owner decision: minimum Python 3.12 for host tools, native labs and dashboard.
3.10 and 3.11 are retired; use a fresh compatible venv. The CI baseline
remains 3.12. Higher versions are allowed by the version gate, with actual
installed/validated version and platform recorded separately; not a promise
that every future Python version has compatible wheels. Native manifest
entry points and ASGI package require the floor; launcher, workspace
validator and auditor refuse an older interpreter before setup or checks.
Removed the old exceptiongroup conditional pin and marker handling.
Dashboard development, standalone native runner and manifest requirement
files use the same audited host transitive constraints.

Reviewed wheel-only candidate resolution retains direct HTTPX, Uvicorn,
PyYAML and jsonschema pins. An unconstrained resolution with old transitive
pins and the lowest patch floors backtracked to an ancient FastAPI;
rejected that candidate. Instead deliberately selected the publisher's
[FastAPI 0.168.4](https://pypi.org/project/fastapi/0.168.4/),
[Starlette 1.11.2](https://pypi.org/project/starlette/1.11.2/),
[AnyIO 4.16.0](https://pypi.org/project/anyio/4.16.0/),
[Certifi 2026.11.20](https://pypi.org/project/certifi/2026.11.20/) and
[IDNA 3.22](https://pypi.org/project/idna/3.22/), all beyond observed
advisory patch floors. Pydantic/core and typing pins updated for this
compatible resolution; annotated-doc and opentelemetry-api are new
framework-required transitives, not a telemetry exporter or new endpoint.
The removed sniffio and exceptiongroup pins are not required by the
resolved Python 3.12+ host graph. Keep unrelated pins. No hash-lock or
container audit claim. Python 3.12.16 and 3.13.5 Linux fresh wheel installs
succeeded. Actual local online audit (pip-audit 2.10.1, npm 11.21.3) returned
zero findings over 24 exact host pins including colorama, and zero npm
findings over 216 reported dependencies.

Git attributes set LF for tracked YAML/YML/JSON files, preserving original
byte hashes rather than changing digest comparisons. Isolated Git index
with core.autocrlf=true preserves all sampled seven lab manifests, ATLAS
trace/source and JSON schemas, including the exact historic Lab 01 digest.
The tests also reject legacy lock syntax and older interpreters before setup.
No manifest/evidence bytes or schemas were modified. Existing CRLF checkouts
may retain unchanged files after a pull: validate from a fresh checkout
rather than overwriting local edits or accepted historical evidence.
Windows physical checkout, real transport flake and macOS timeout acceptance
remain open.

**Clean candidate validation (2026-12-23):** local commit
`93d566a5b5cc65a5baf055644fce6cfede10a734` (tree
`ac155ba4e8af240e197f61dc6b6468880af71184`), before documentation-only
result recording. Both isolated Linux x86-64/Bash checkouts had clean
Python wheel installs and npm ci (Node 24.24.0/npm 11.21.3). Python
3.12.16 and 3.13.5 each passed all eight automated checks, with identical
counts:

| Suite | Run | Pass | Skip | Fail/error |
| --- | ---: | ---: | ---: | ---: |
| Tools | 243 | 240 | 3 | 0 |
| Backend | 252 | 250 | 2 | 0 |
| Frontend | 72 | 72 | 0 | 0 |
| Total per interpreter | 567 | 562 | 5 | 0 |

Skips are the same three opt-in Docker and two optional MCP SDK checks,
not omitted host tests. Build/packaged ASGI smoke passed. Independent
online audit rerun on the same clean commit passed both scanners (24 exact
host pins and 216 npm-reported dependencies, zero findings). The 3.13
environment used a separate venv without ensurepip and installed pip
through uv; no system package change. Both environments logged the new
Starlette TestClient warning about HTTPX compatibility; no test or
runtime dependency is waived. Review the test transport migration before
its support is removed. Existing npm/esbuild and Vite warnings remain.
No browser/Docker or hosted current-candidate pass is claimed.

Python 3.14 wheel-only resolver check failed at PyYAML 6.0.2 (no matching
wheel); no actual 3.14 interpreter run. Review PyYAML/rpds and remaining
wheel availability for 3.14+ instead of assuming the minimum version means
all newer interpreters are validated.

F05.2b: real Windows transport failure isolation, backend macOS timeout
root cause, remaining hosted checks and separately installed control API
container dependency remediation. Do not imply the host audit covers
container or optional SDK packages.

## F05.2b — Nested fixture transport budgets and timeout diagnostics

Reviewed exact [F05.2a hosted run 51279802403](https://github.com/infosec-shinobi/agent-range/actions/runs/51279802403)
(`221d6ed`): Linux Bash and the Python/npm advisory gate passed. Both
Windows lanes now ran all 243 tool tests (238 passes, two errors, three
skips); no manifest digest or class setup failures remain. Both failed on
the real authority-transport tests at the **outer** HTTP read. Backend
252 run, two skips, no failures/errors; frontend, build and packaged ASGI
smoke succeeded on both. Failed Windows reports uploaded. The earlier
separate connection abort did not recur; no diagnosis or waiver from one
non-recurrence. macOS was cancelled (no current result); its earlier
600-second backend timeout remains open.

The earlier test released its fault listener's ephemeral port before
allocating another listener. A test-only, exclusively owned bound but
non-listening loopback socket now prevents reuse until both failure probes
finish. This exercises actual OS connection failure, not a mocked 503 or
an available authority flag. The exact containment and retirement gateway
503 bodies and zero resource reads/zero retirement job dispatches remain
required. Retirement checks the independent scheduler path too.

Lab 09/10 HTTP clients previously shared the same two-second timeout at
every layer. A fresh real silent-authority regression using the former
all-two-second configuration reproduced an outer `httpx.ReadTimeout` on
Linux; the revised configuration observes the gateway's own 503 and zero
reads. Loopback timeout budgets now distinguish connection/write/pool
(2 s each), leaf audit read (2 s), authority/resource read (5 s), nested
scheduler-to-gateway read (13 s) and outer caller read (22 s). These are
per-phase budgets, not total elapsed-time guarantees or containment
propagation SLOs. With local bounded fixtures, they leave room for nested
calls to report their own failures. No retry, redirect, external URL,
role/decision/effect change or overall dashboard execution deadline change.
Delivery/evidence assertions and shutdown requirements still apply.

The F04 Python suites now print the ten slowest completed tests and, on
a timeout, may include a bounded `last_started_test` identity parsed from
the actual verbose unittest prefix (including byte/CRLF output). The
600-second per-check timeout remains unchanged. This diagnostic is not
proof that the last test caused the timeout; absent or incomplete identity
is permitted, partial counts and raw logs are never accepted or persisted
as a result. The timeout still fails the gate. Review new macOS results and
actual slow/last-started tests before changing any budget.

F05.2c: independently resolve and review control API dependencies, remediate
findings where applicable, preserve pinned install and runtime scope; review
Python 3.14+ compatibility and hosted F05.2b results. Docker image/OS layer
validation and user-local manual/browser acceptance remain separate.

### F05.2b clean candidate results (2026-12-23)

Linux x86-64/Bash, Python 3.12.16, Node 24.24.0/npm 11.21.3, clean local
commit `f5251476d712e4242f5070a25f330623357b5472` (tree
`89845c975776510a7c8a2b10ace54818a8b7504c` before documentation-only
result recording), newly installed pinned Python venv and npm ci:

| Suite | Run | Pass | Skip | Fail/error |
| --- | ---: | ---: | ---: | ---: |
| Tools | 246 | 243 | 3 | 0 |
| Backend | 252 | 250 | 2 | 0 |
| Frontend | 72 | 72 | 0 | 0 |
| Total | 570 | 565 | 5 | 0 |

All eight automated checks passed; the same five opt-in/optional skips,
actual production build and packaged ASGI smoke pass (existing Vite
bundle size and Starlette TestClient deprecation warnings). Separate
16 Lab 09/10 and 16 validator targeted tests passed. Tools suite took
35.35 s, backend 117.11 s; slowest backend test was the complete cross-lab
manager/read-surface matrix at 20.27 s. These local timings are reference
observations, not macOS diagnosis or timing guarantees. The actual online
host audit on the same clean commit passed all 24 pin and 216 npm-reported
dependency checks with zero reported findings. The remote candidate needs
fresh hosted results. No Docker or interactive browser claim.

### Preliminary separate control API audit (F05.2c input)

On 2026-12-23, a Python 3.12.16 Linux x86-64 wheel-only pip dry-run of
`services/control-api/requirements.txt` resolved 19 exact packages; this is
one prospective fresh install, **not** an image SBOM or deployed inventory.
A separate pip-audit 2.10.1 strict no-deps scan of those exact versions
returned exit 1, 36 raw rows and 24 distinct package/version/advisory-ID
pairs (no skipped packages). No scanner finding is suppressed:

| Package / resolved version | Distinct IDs |
| --- | --- |
| PyJWT 2.10.1 | PYSEC-2025-183, PYSEC-2026-120, PYSEC-2026-175, PYSEC-2026-176, PYSEC-2026-177, PYSEC-2026-178, PYSEC-2026-179, PYSEC-2026-4140, PYSEC-2026-4141, PYSEC-2026-4144, PYSEC-2026-4145, PYSEC-2026-4147, PYSEC-2026-4148, PYSEC-2026-4149, PYSEC-2026-4152, PYSEC-2026-4183, GHSA-pxh4-856f-4h89 |
| Starlette 0.41.3 (transitive under FastAPI 0.115.6) | PYSEC-2026-161, PYSEC-2026-1941, PYSEC-2026-1942, PYSEC-2026-2280, PYSEC-2026-2281, PYSEC-2026-248, PYSEC-2026-249 |

The scanner's PyJWT 2.15.0 patch floor for PYSEC-2026-4141 agrees with
[the publisher advisory](https://github.com/jpadilla/pyjwt/security/advisories/GHSA-42vr-xj54-vc7v).
[PYSEC-2025-183](https://osv.dev/vulnerability/PYSEC-2025-183) has no listed
fixed version in the scan; the published record describes supplier dispute
and an affected range ending at 2.10.1. Re-review full advisory set and
application key/algorithm/claim validation; don't infer exposure or ignore
a finding merely because it is disputed. Starlette floors were previously
reviewed for the related host framework chain.

A separate temporary wheel-only dry-run of candidate direct pins FastAPI
0.168.4, Uvicorn 0.34.2, HTTPX 0.28.1 and PyJWT[crypto] 2.15.1, constrained
by existing shared host pins where applicable, resolved 21 packages on
Linux/Python 3.12.16 (including cryptography 51.0.1, cffi 2.1.1,
pycparser 3.12). The separate exact-inventory candidate scan exited 0,
zero findings. **No service requirements or Docker files changed**; next
increment must deliberately lock and install the service in its own
scope, review publisher fixes, check actual service authentication,
JWKS, policy and lifecycle behavior, and integrate service lock audit
without hiding missing/failed results. Docker unavailable here; test the
built image, OS layers/base image digest and live Compose path independently.

### Python 3.14 resolver follow-up (F05.2c input)

Using a temporary copy of the host lock with PyYAML 6.0.5 then revealed
rpds-py 0.24.0 as a second blocker. With the additional temporary change
to rpds-py 0.30.0 (all other pins retained), a Linux x86-64 Python 3.14
wheel-only dry-run resolved successfully. This is metadata/wheel
availability only, not installed Python 3.14 runtime or other-platform
compatibility. The actual host lock remains unchanged. Review pins/advisories
and execute clean 3.12/3.13/3.14 baseline, add a tested CI lane if appropriate.

## F05.2c — Control API dependency review and Python 3.14 compatibility

See [ADR-037](adr/ADR-037-control-api-lock-and-python314.md).

- Reviewed the preceding exact [F05.2b hosted run 51383588275](https://github.com/infosec-shinobi/agent-range/actions/runs/51383588275) at `6adfe09`.
  Linux and host/frontend audit completed successfully; both report artifacts
  uploaded. Linux tools 246 run/three skips, backend 252 run/two skips,
  frontend 72 passed; all eight gates passed. PowerShell 5.1 passed all eight gates (246 tools/three skips, 252 backend/two skips, 72 frontend; report uploaded), including the prior real authority transport failures. PowerShell 7 was still running and macOS queued at the initial review.
  Final result subsequently retrieved: [PowerShell 7](https://github.com/infosec-shinobi/agent-range/actions/runs/51383588275/job/158759436760)
  passed all eight gates (246 tools/three skips, 252 backend/two skips,
  72 frontend; report uploaded). macOS was cancelled as the F05.2c
  candidate superseded it, so no macOS acceptance. The new exact
  [F05.2c run 51385423919](https://github.com/infosec-shinobi/agent-range/actions/runs/51385423919)
  at `1bcdc45` was queued. This status-only follow-up uses `[skip ci]`
  to avoid superseding that implementation run; it does not waive a
  future exact-candidate release check.
- The prior control API scan reported 24 distinct findings. The PyJWT scan
  supplied fixed-version floors from 2.12.0 through 2.15.0 (except the
  disputed record already discussed); selected 2.15.1, retaining the
  `crypto` extra and locking cryptography 51.0.1, cffi 2.1.1 and pycparser
  3.12. FastAPI 0.168.4 and Starlette 1.11.2 align with the previously
  reviewed host remediation. Keep HTTPX 0.28.1 and align Uvicorn 0.34.2.
  The service has its own 21-pin Linux/Python 3.12 version lock; Docker
  installs both lock and direct requirements and runs pip check. This
  is version pinning, not hash locking or image inventory.
- Require JWT expiry, issuer, audience and nonblank string authorized-party
  claim; preserve RS256 allowlist and signature, issuer and audience
  verification. JWKS uses a three-second network timeout; not an overall
  request deadline. The service still uses synchronous authentication
  and educational defaults; no production hardening or architecture
  certification claimed.
- Installed service in a fresh isolated Python 3.12.16 Linux environment
  using binary wheels; pip check passed. Four runtime tests passed:
  installed inventory matches the lock, actual RSA signatures and HTTP
  JWKS positive/negative claims, temp SQLite registry admin and transitions,
  and gateway authentication/allow/deny/503 interface using mocked
  dependency HTTP responses. This is not actual Keycloak/OPA execution
  or container validation. Existing Starlette TestClient warning remains.
- Actual strict online audit of clean local `091cf37` (pip-audit 2.10.1,
  npm 11.21.3): host 24 pins, separate service 21 pins, npm 216 reported
  dependencies; all three returned zero findings, exit 0. No skip or
  exception. The advisory service is time-varying; OS/image/bootstrap
  packages, optional SDK and actual deployed inventory remain outside scope.
- Updated PyYAML 6.0.5 and rpds-py 0.30.0 only for host interpreter
  compatibility, and kept direct manifest requirements aligned. The
  dedicated Linux CPython 3.14 CI lane supplements the four 3.12 lanes;
  Windows/macOS and future interpreter support remain separately scoped.
  The independent service test job runs on Linux 3.12 with a fresh
  isolated venv. It does not start Docker.

**Actual clean Linux candidate results:** separate clean checkouts of local
implementation commit `091cf3726e9a25929da1b6a6d8b1c9551a028fff` (tree
`90e3807385697178cdaa3b7a2ba090f5a601a127`, before documentation-only
edits), x86-64, Node 24.24.0/npm 11.21.3, freshly installed binary wheels
and npm ci. All three F04 JSON reports marked the revision clean at start
and finish, all eight gates pass, identical counts per interpreter:

| Python | Tools pass/run | Backend pass/run | Frontend pass/run | Total pass/run | Skips |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3.12.16 | 246/249 | 250/252 | 72/72 | 568/573 | 5 |
| 3.13.5 | 246/249 | 250/252 | 72/72 | 568/573 | 5 |
| 3.14.11 | 246/249 | 250/252 | 72/72 | 568/573 | 5 |

Three opt-in Docker and two optional MCP SDK skips, no errors or failures.
Production build and actual packaged ASGI smoke pass; existing bundle-size
and TestClient deprecation warnings. Four service-specific regressions
are separate, not included in the 573 host count. Other operating systems
on Python 3.14 have not been validated. No manual browser or live Docker
test performed.

Reproduce the service checks from root (in a dedicated clean checkout):

```bash
python3.14 -m venv data/validation/service-venv
data/validation/service-venv/bin/python -m pip install --only-binary=:all: -r services/control-api/requirements-lock.txt -r services/control-api/requirements.txt
data/validation/service-venv/bin/python -m pip check
data/validation/service-venv/bin/python -m unittest discover -s services/control-api -p 'test_*.py' -v
```

Docker not available in development environment. On a dedicated local
Docker host, use `docker compose build --pull registry gateway`, record
base image and resulting image IDs/digests, inspect installed package
inventory and run an image/OS-layer advisory scan. Follow Lab 01's README
or its explicitly opt-in Compose integration test; verify actual Keycloak
token claims and signature/JWKS, real registry state, OPA decision and
fail-closed behavior. Clean up only the disposable lab project; do not
remove existing user volumes. See [validation backlog](validation-todo.md).
F05 remains in progress pending exact hosted candidate and release gates.

## F05.2d — Hosted review and opt-in container acceptance

See [ADR-038](adr/ADR-038-container-acceptance-boundary.md).

Reviewed exact [F05.2c run 51385423919](https://github.com/infosec-shinobi/agent-range/actions/runs/51385423919)
at `1bcdc45` (the subsequent `53ce238` was documentation-only).
Six jobs completed successfully. Per completed host lane: tools 249
(three skips), backend 252 (two skips), frontend 72; 568/573 passes,
all eight gates, summary artifact uploaded. Both Windows transport
regressions remain fixed on this candidate. Backend durations observed:
Linux 3.12 119.65 s, Linux 3.14 124.56 s, PS7 330.80 s and PS5.1
432.70 s. No deadline increase. Isolated control API 4/4 passed.
The expanded independent audit logged pass for each of the three
inventories and uploaded the summary. macOS was cancelled and job
logs were unavailable: no current regression result or new timeout
diagnosis. Earlier macOS timeout remains unresolved. Do not infer
the reason for this cancellation or accept the run as a whole.

### Live Lab 01 acceptance

The separate [Lab 01 Docker acceptance workflow](../.github/workflows/lab01-docker-validation.yml)
is manual-dispatch only, on GitHub-hosted Ubuntu with read-only repository
permission and no persisted checkout credentials. Select main and **Run
workflow** in Actions. It uses the existing pinned host environment,
reports actual Docker versions, and executes the opt-in lifecycle suite.
It is an independent job, not a replacement for the non-Docker baseline.
No automatic Docker tests on PR/push; no deployment or release.

Local equivalent, on a disposable dedicated Docker host with ports
8000, 8001, 8081 free (activate the pinned host venv first):

```bash
EAS_RUN_INTEGRATION=1 python -m unittest discover -s tools -p 'test_compose_integration.py' -v
```

```powershell
$env:EAS_RUN_INTEGRATION = '1'
try {
    python -m unittest discover -s tools -p 'test_compose_integration.py' -v
    if ($LASTEXITCODE -ne 0) { throw 'Lab 01 Docker integration failed' }
} finally {
    Remove-Item Env:EAS_RUN_INTEGRATION -ErrorAction SilentlyContinue
}
```

Expect two tests, no skips: two independent full lifecycle runs with
403/403/200/403/403, fresh registry and verified project cleanup; plus a
separate real OPA stop/start with an active registry and same Keycloak
token (200 baseline, exact 503 while OPA stopped, 200 following bounded
readiness after restart). The outage test stops only its own randomly
named disposable Compose project and checks remaining project-labeled
containers/networks/volumes. A test failure is not a policy denial.
No live Docker execution was possible in the development environment.
Do not substitute mocked results or an isolated service pass.

### Exact local image advisory audit

Install a reviewed Trivy release from its publisher separately; record
the scanner version. See the [Trivy image CLI](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/)
and [JSON reporting](https://trivy.dev/docs/latest/guide/configuration/reporting/).
No automatic scanner install, remote image fallback, ignore list or
severity filter. The separate audit reads local Docker images only,
downloads advisory data into a temporary cache, and scans OS and
language packages; no start/stop/build/pull commands in the auditor.
It checks full local image IDs against scanner metadata, requires
usable inventories, checks all 21 service lock pins against each
control API image Python inventory, and reports sanitized findings
and scanner version. Any finding, unavailable/incomplete scan,
EOL or unidentified OS requires review and blocks a pass.
Scratch/distroless images with no usable inventory may require a
separate reviewed scan; no blanket waiver. This is not an SBOM or
a proof of base-image provenance, deployed configuration, or absence
of vulnerabilities.

Obtain **actual running image IDs**, not mutable tags, on a dedicated
disposable environment before teardown. For a manual Lab 01 run,
use a separate unique project and the guide's commands adapted with
that project on every Compose invocation. Record Docker/Compose
versions, base image provenance/build metadata and registry repository
digests; a local image ID is not a registry manifest digest. Do not
infer the base digest from a tag after the build. Confirm the tested
image IDs match those scanned; repeat if rebuilt. Example Bash
(using an already started, explicitly selected disposable project):

```bash
# Set PROJECT to the exact disposable project you own.
registry_id=$(docker inspect --format '{{.Image}}' "$(docker compose -p "$PROJECT" ps -q registry)")
gateway_id=$(docker inspect --format '{{.Image}}' "$(docker compose -p "$PROJECT" ps -q gateway)")
keycloak_id=$(docker inspect --format '{{.Image}}' "$(docker compose -p "$PROJECT" ps -q keycloak)")
opa_id=$(docker inspect --format '{{.Image}}' "$(docker compose -p "$PROJECT" ps -q opa)")
python -m tools.audit_container_images --registry "$registry_id" --gateway "$gateway_id" --keycloak "$keycloak_id" --opa "$opa_id"
```

PowerShell (same exact project):

```powershell
$registryId = docker inspect --format '{{.Image}}' (docker compose -p $project ps -q registry)
$gatewayId = docker inspect --format '{{.Image}}' (docker compose -p $project ps -q gateway)
$keycloakId = docker inspect --format '{{.Image}}' (docker compose -p $project ps -q keycloak)
$opaId = docker inspect --format '{{.Image}}' (docker compose -p $project ps -q opa)
python -m tools.audit_container_images --registry $registryId --gateway $gatewayId --keycloak $keycloakId --opa $opaId
if ($LASTEXITCODE -ne 0) { throw 'Image advisory audit did not pass' }
```

The command writes a new local ignored JSON under `data/validation/`
(or use `--report` for an unused path), and exits nonzero if not accepted.
Review findings and provenance; verify image IDs/digests separately,
and retain all release gates. Raw scanner output and image environment
are excluded. No Docker/Trivy installation was available during
development: the scan contract tests used fixtures, and **no actual
image audit result** is claimed. Other images outside these four Lab 01
services require separate inventory and review.

**Clean local implementation results:** local revision `5116775`
(tree `7a7fbbc0eecc724f9310f6aa613a66d2735e1b92`, prior to result-only
docs), Linux x86-64/Bash, Python 3.12.16, Node 24.24.0/npm 11.21.3,
existing pinned host venv (pip check passed) and fresh npm ci. All eight
F04 checks passed: tools 253/257, backend 250/252, frontend 72/72,
575/581 total, six skips (four opt-in Docker checks including the new
outage test, two optional MCP checks). Production build and packaged
ASGI smoke passed; TestClient deprecation warning remains. Seven new
image/workflow contract regressions and all 22 targeted audit/workflow
checks passed. Actual unavailable-path CLI check with deliberately
synthetic image IDs returned four unavailable rows, no scanner version,
exit 1 and `passed: false`. No actual image scan/hosted Docker execution,
no dependency pin changes or new online dependency audit in this increment.
The previous exact hosted audit is separate from the new candidate.

## F05.2e — Hosted review and acceptance handoff (2026-12-24)

Exact F05.2d [run 51462238653](https://github.com/infosec-shinobi/agent-range/actions/runs/51462238653)
at `90ec76a`: six jobs succeeded. Linux 3.12, Linux 3.14, Windows PS5.1
and PS7 logs each record tools 257 (four skips), backend 252 (two
skips), frontend 72, 575/581 passes, all eight gates and summary artifacts
uploaded. Backend suite elapsed times respectively 119.14, 110.11,
267.58 and 430.33 seconds. No change to timeout. Isolated control
API 4/4 and all three dependency inventory checks passed, audit artifact
uploaded. macOS attempt 1 cancelled; no successful current result.

Requested a **macOS-only rerun** of that same candidate through GitHub
Actions; GitHub acknowledged it and attempt 2 macOS job
[159634591849](https://github.com/infosec-shinobi/agent-range/actions/runs/51462238653/job/159634591849)
was queued at review. Do not count queued work as a pass. The manual
[Docker acceptance workflow](https://github.com/infosec-shinobi/agent-range/actions/workflows/lab01-docker-validation.yml)
had zero runs; the connector lacked manual dispatch and the browser
was signed out. It must still be explicitly started by an authenticated
repository user. Docker/Trivy unavailable locally; no runtime/image
acceptance claim.

F05 implementation is now **Awaiting validation** (not Complete);
F04/E08 and all release gates remain independently open. No code
change in this follow-up. F06 architecture/catalog review may proceed
because its F02 dependency is complete. Documentation-only publication
uses `[skip ci]` to avoid superseding the active macOS rerun; exact
candidate release validation is still required.

## F05.2f — Runtime retirement and H03 hosted diagnosis

[ADR-040](adr/ADR-040-python313-floor-python314-preferred.md) supersedes
Python 3.12 support: host minimum 3.13, preferred 3.14. CI, launcher,
runtime guards, host/service lock runtime labels, docs and three
digest-pinned Python container bases changed; actual dependency pins
unchanged. Verified official Docker OCI index SHA-256 against returned
manifest bytes. Actual image pull/build/runtime, OS advisory and
cross-platform acceptance all remain pending; no release waiver.

Two clean independent local copies of source candidate `96bf0e4`,
reconstructed from exact remote tree `28c5b0e`, fresh Python 3.13.5 and
3.14.11 binary-only pinned installs, npm ci, Linux x86-64/Bash, Node
24.24.0, npm 11.21.3: 589/595 tests each (255/259 tools, 262/264 backend,
72/72 frontend), all eight gates pass including packaged HTTP smoke.
Fresh isolated Linux Python 3.14 service install, pip check and 4/4
runtime tests. Independent 3.14 pip-audit 2.10.1 and npm scan pass: 24 host
pins, 21 service pins, 216 npm dependencies, zero findings in each.
Actual Python 3.12.16 rejects launcher setup, manifest entry point,
ASGI package, shared validator and both audit entry points before work.

H03 exact hosted run 51647647891 had three passing host lanes 587/593
each, isolated service and audit successes; PowerShell 7 retirement
fixture setup failed, macOS backend reached deadline at last observed
history-pagination test. Improved bounded test diagnostics without
changing actual route logic, retry policy or 600-second suite deadline.
Both formerly identified tests pass in the two new Linux suites; no
Windows or macOS reproduction/root-cause claim. Inspect exact new hosted
candidate and reports (F05 and H03 remain Awaiting validation).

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
- [ ] Clean exact commit on all four required CI baseline lanes, archived validation reports
  with all eight required automated checks, inspect actual skip reasons.
- [ ] Advisory macOS review January–February 2027: inspect capacity, run manual exact-revision workflow, investigate actual timeout if it recurs, and restore required coverage on owner review. Track as deferred, not a release blocker during temporary exception; macOS remains unqualified.
- [x] Remediate observed host Python findings; independent clean candidate
  scans return zero Python/npm findings. Re-run on each release candidate;
  no skipped/unavailable scan or unresolved finding treated as pass.
- [x] Implement separate service exact version lock, isolated runtime contract
  tests and third independent advisory scan.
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
- Retired Python 3.12 and older; Python 3.13 minimum, 3.14 preferred. Local Linux 3.13/3.14 full baseline passes; new hosted and image acceptance pending.
- Updated host dependency lock and verified both online scans pass.
- Preserved byte-pinned YAML/JSON checkout inputs, including historical manifests.
- Separated Lab 09/10 nested local HTTP read budgets, reserved real unavailable endpoints, and added fail-closed suite timeout diagnostics.
- Added a separate control API version lock, bounded JWKS request, required identity claims, isolated runtime checks, and a third advisory inventory.
- Updated PyYAML/rpds-py for 3.14 and added a dedicated Linux 3.14 baseline lane.
- Release remains blocked on hosted platform and container/manual acceptance.
