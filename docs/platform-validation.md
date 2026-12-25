# F04 — Cross-platform validation matrix

[Roadmap](../ROADMAP.md#build-snapshot) · [Detailed backlog](validation-todo.md) ·
[Cross-platform lab standard](labs/cross-platform-standard.md) ·
[ADR-034](adr/ADR-034-reproducible-platform-validation.md)

This matrix distinguishes the automated host regression baseline from actual
desktop, shell and infrastructure acceptance. A passing fixture or a generated
report is not proof of production readiness, compliance, or effectiveness
outside the tested scenarios. Historical checks remain historical.

## Historical F04 results

| Environment | Automated baseline (F04 candidate) | Packaged browser and guided lab commands | Actual Docker / services |
| --- | --- | --- | --- |
| Linux x86-64 / Bash | PASS — 543 passed, 5 skipped; eight automated checks | Not run for F04 | Not run |
| Windows / Windows PowerShell 5.1 | Not run | Not run for current revision | Not run for current revision |
| Windows / PowerShell 7+ | Not run | Not run for current revision | Not run for current revision |
| macOS / Bash | Not run | Not run for current revision | Not run |
| Other architecture, OS, Python or Node combinations | Not run unless explicitly recorded below | Not run | Not run |

**2026-12-22 development session (Linux):** x86-64, kernel 6.18.64,
Python 3.12.16, Node 24.24.0, npm 11.21.3, Bash. The F04 candidate was
tested in the existing exact-pinned environment, with base commit
`d2b33a812ddf14477c3914d9831fe5320b29af42` and a dirty worktree
(F04 implementation under development). This is not a clean-install or
clean-commit reproduction. The generated JSON had `passed: true` and
all eight required checks succeeded in about 157 seconds.

| Suite | Tests run | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Tools | 226 | 223 | 0 | 3 |
| Backend | 250 | 248 | 0 | 2 |
| Frontend | 72 | 72 | 0 | 0 |
| Total | 548 | 543 | 0 | 5 |

Skips: Lab 01 Docker integration, two Free Lab Docker integration tests,
and two optional MCP SDK 1.29.0 checks. No link-permission skips here.
Python lock and pip consistency, roadmap snapshot, TypeScript/Vite build
and actual packaged ASGI smoke passed. Existing Vite large-chunk warning
and npm execution-environment proxy-config warning were nonblocking.
No live browser, actual Docker/Collector or guided human shell acceptance
was performed; Windows/macOS current-revision results are not available.

Historically, the owner validated Lab 01 manual/automated operation and the
B01–B07 Windows desktop workflow; I03/I04 verified registry Apply, Stop,
dashboard restart and Resume with persistent data on Windows Docker Desktop.
See the [session log](roadmap-session-log.md) for those observations. The
historical shell and dependency versions were not uniformly recorded. These
checks do not certify the current Windows PowerShell 5.1 or 7+ environments,
the newer native labs, I05 experiment container or later dashboard features.

### F05.2a Linux candidate validation

Separate clean checkouts of local candidate `93d566a` (before result-only
documentation edits), Python 3.12.16 and 3.13.5, Node 24.24.0/npm 11.21.3,
fresh wheel installs and npm ci. Both passed all eight required checks:
243 tools (three skips), 252 backend (two skips), 72 frontend (no skips),
562 passed / 567 run per interpreter. Advisory scan independently returned
zero findings. Python 3.12 is minimum; 3.14 wheel-only resolution failed on
PyYAML 6.0.2, so no 3.14+ certification. The prior hosted PS5.1/7 and macOS
failures are detailed in [F05](release-checklist.md); current exact hosted
acceptance pending. Browser and real infrastructure remain separate.

### F05.2c Linux Python 3.14 candidate

Separate clean local checkouts of `091cf37`, Linux x86-64, Python
3.12.16, 3.13.5 and 3.14.11, fresh binary wheel installs and npm ci,
Node 24.24.0/npm 11.21.3. Each F04 report passed all eight gates:
249 tools (three skips), 252 backend (two skips), 72 frontend,
568/573 per interpreter. Production build and packaged ASGI smoke pass.
Independent control API Python 3.12 runtime 4/4, three-scope audit zero
findings; see [F05.2c](release-checklist.md#f052c--control-api-dependency-review-and-python-314-compatibility).
These are Linux automated results, not cross-platform 3.14 acceptance.

The four hosted 3.12 lanes remain; a fifth Linux 3.14 lane and separate
service/runtime job are added. Neither is a waiver of outstanding
Windows/macOS, manual/browser or actual Docker checks.

### F05.2c hosted candidate

Exact implementation `1bcdc45`, hosted Linux 3.12/3.14 and both Windows
shells all passed 568/573 (five skips); separate service and all three
advisory scans passed. macOS cancelled without logs. See the
[F05.2d review](release-checklist.md#f052d--hosted-review-and-opt-in-container-acceptance).
The new manual Docker workflow and image scan remain separate.

## F05.2f runtime policy migration

The current version gate rejects Python 3.12 and older. CI targets Python 3.13 on Linux and Windows, plus Linux 3.14. macOS 3.13 is temporarily a separate manually dispatched advisory workflow (owner decision 2026-12-24); revisit January–February 2027. This does not certify macOS or waive the four required lanes. Python 3.14 is preferred; isolated control API and manual Docker host checks also use 3.14. Previous results above are historical, not acceptance of the new candidate. See [ADR-040](adr/ADR-040-python313-floor-python314-preferred.md).

**Local F05.2f development validation (2026-12-24):** reconstructed the remote
main tree byte-for-byte (400 files, tree `28c5b0e`) using the authorized
connector. From clean local source candidate `96bf0e4`, two independent fresh
Linux x86-64 checkouts, binary-only host venv installs and npm ci, Bash,
Node 24.24.0/npm 11.21.3. Docs-only closeout follows the tested code candidate.

| Interpreter | Tools | Backend | Frontend | Total passed / run | Skips | All eight gates |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Python 3.13.5 | 255/259 | 262/264 | 72/72 | 589/595 | 6 | PASS |
| Python 3.14.11 | 255/259 | 262/264 | 72/72 | 589/595 | 6 | PASS |

Four tools skips (opt-in runtime/optional SDK) and two backend opt-in
Docker skips per interpreter; production build and packaged ASGI smoke pass.
Existing Vite chunk-size and Starlette TestClient warnings persist.
Isolated 3.14.11 service runtime 4/4; independent online dependency advisory
gate all three scopes passed with zero findings. No live Docker, interactive
browser or Windows/macOS run in this executor. Exact new main hosted results
are separate and outstanding.

## Run the automated baseline

Use a clean checkout of the revision you want to validate with no dashboard
process running in that checkout. Git, Python 3.13 or newer (3.13 is the cross-platform CI target; 3.14 preferred and has a dedicated Linux lane; validate other interpreter
versions separately), Node.js 22 LTS or newer
supported LTS, npm and dependency registry access are required for setup.
Install in an isolated repository virtual environment, not system Python.
The setup and build can change that environment and the ignored
`dashboard/frontend/node_modules` and `dist` directories. They do not
install Docker or start services.

### Bash (Linux/macOS)

From the repository root on main (omit the pull when testing a fixed revision):

```bash
git pull --ff-only &&
python3.13 -m venv .venv &&
.venv/bin/python -m pip install -r dashboard/backend/requirements-lock.txt &&
(cd dashboard/frontend && npm ci) &&
.venv/bin/python -m tools.validate_workspace --shell bash
```

Stop and resolve any setup error before running validation. When upgrading from an older Python or host lock, create a fresh compatible
virtual environment to avoid leftover packages. Preserve evidence in data/.

### PowerShell (Windows)

From the repository root on main in Windows PowerShell 5.1 or PowerShell 7+ (omit the pull when testing a fixed revision):

```powershell
git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw "git pull failed" }
py -3.13 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "venv setup failed" }
.\.venv\Scripts\python.exe -m pip install -r dashboard/backend/requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
Push-Location dashboard/frontend
try {
    npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw "npm ci failed" }
} finally {
    Pop-Location
}
$PSVersionTable.PSVersion
if ($PSVersionTable.PSVersion.Major -ge 7) {
    $shellLabel = "powershell-7"
} elseif ($PSVersionTable.PSVersion.Major -eq 5 -and $PSVersionTable.PSVersion.Minor -eq 1) {
    $shellLabel = "powershell-5.1"
} else {
    throw "Use Windows PowerShell 5.1 or PowerShell 7+"
}
.\.venv\Scripts\python.exe -m tools.validate_workspace --shell $shellLabel
if ($LASTEXITCODE -ne 0) { throw "Validation failed; review the JSON report and console" }
```

Stop on setup failure; the script selects the label for the invoking shell.
The shell label in the JSON is still self-reported by the caller.
No execution-policy change or virtual environment activation is required.
If the Python launcher is not installed, use the path to your compatible
Python executable to create the venv instead.

### What the command does

| Check ID | Expected result | Actual scope |
| --- | --- | --- |
| `roadmap_snapshot` | Pass | Status table and generated roadmap snapshot agree |
| `python_lock` | Pass | Active exact pins in host lock match installed versions, including Windows-only markers |
| `python_dependency_consistency` | Pass | `python -m pip check` |
| `python_tools` | Pass, with possible skips | Standard tools suite, actual loopback native fixtures; Docker opt-in disabled |
| `python_backend` | Pass, with possible skips | Standard backend suite, including all six native adapters, read parity, cancellation, event replay and mocked infrastructure |
| `frontend_tests` | Pass, with possible skips | `npm test` with stable TAP summary |
| `frontend_build` | Pass | TypeScript and Vite production compilation |
| `packaged_asgi_smoke` | Pass | Actual built index, linked JS/CSS, health, cache/CSP/nosniff, private file and untrusted-host rejection through the real packaged ASGI app |

No install or upgrade is performed by the validator itself. It strips
`EAS_RUN_INTEGRATION` and `EAS_RUN_FREE_LAB_INTEGRATION` from child
environments, even if set in the calling shell. Three Docker integration
tests therefore normally skip; the two optional MCP Python SDK checks can
skip if the exact optional SDK is not installed. Link-permission skips
are possible on some filesystems/Windows environments. Review actual
skip reasons printed by the tests. A skip is never a passing observation.

The suites run independently, including if an earlier check fails. Package
smoke runs only after a successful fresh build; missing compatible Node/npm
makes frontend checks not run and the overall result fail. A missing or
malformed test summary, zero passing tests, failed/cancelled/unexpectedly
successful tests, failed commands and timeouts are failures. The runner has
a ten-minute per-check timeout; if it expires, inspect the isolated test
processes and state before another attempt. Direct-child timeout does not
certify that every descendant has exited. No automatic retry or force cleanup.
Successful or failed completed Python suites print the ten slowest completed
tests. On timeout the validator may report a bounded `last_started_test`
from the verbose unittest start prefix, not a causal diagnosis or accepted
partial test count. No raw partial stdout/stderr is saved or printed by the
timeout handler. Inspect the observed identity and process state before
changing budgets or invoking another run.

## Reports and status semantics

The command writes a **new** version-1 JSON summary to
`data/validation/validation-<unique>.json` (ignored by Git). The printed path
identifies the report. Use `--report data/validation/f04-windows-ps7.json`
or another new path for an explicitly named artifact; existing paths are not
overwritten. The same option is supported in both shells and future CI.
The process exits nonzero if a required automated check fails or is not run,
or if the starting/ending Git revision or dirty-state indicator changes
or cannot be obtained. Report-write failure also exits nonzero.

- `pass` — completed successfully; for suites, at least one actual passing test.
- `pass_with_skips` — completed with actual passes and explicit skip,
  todo or expected-failure counts; inspect local output for reasons.
- `fail` — command, test outcome, summary or execution failure.
- `not_run` — no observation for that check (e.g. failed prerequisite,
  unavailable Node/npm or a manual/runtime check outside this command).

Reports include OS/release/architecture, Python/Node/npm versions, declared
shell, UTC start/end, starting/ending Git commit and dirty flag, fixed check
IDs, status, durations, exit codes, and observed test counts when available.
Python failures/errors are runner-result entries (multiple failing subtests
can belong to one test), so no synthetic passed count is computed for an
unsuccessful Python suite. The suite counts and frontend TAP counts are not
summed into a "coverage" or assurance score. Only successful automated suites
with skips count as `pass_with_skips`; manual checks remain `not_run`.

No environment-variable values, usernames, hostnames, absolute local paths,
test exception bodies, raw logs, lab evidence, or tokens are copied into the
summary by the validator. Raw unittest or Node/npm output is still
printed locally and can contain diagnostics; review before sharing. A dirty
checkout is explicitly labeled, not a clean-commit result. The start/end
Git indicators are informational, not a content digest or tamper-proof audit.
A complete baseline report is not a substitute for the package-specific
validation backlog. Do not commit private host logs or raw reports; copy
reviewed version/count/status observations to the matrix/session log.

## Manual / real infrastructure checks (separate opt-in)

Follow the existing checklists rather than repeating or replacing evidence.
Run these only in a dedicated local test environment with original data
backed up and ports available. Do not run them merely to complete the
automated baseline or on a remote Docker context.

| Scope | Procedure / expected result |
| --- | --- |
| Packaged desktop | [B07 packaged startup](../dashboard/README.md#b07--packaged-host-startup), then [E08.6b2 backlog](validation-todo.md#e086b2--trace-evidence-gate-and-event-reconnect); real browser navigation, themes, responsive layout and downloads, launch/reconnect/cancel and exact evidence |
| Native guided CLI | [Labs 05–10 checklists](validation-todo.md#e01--lab-05-local-mcp-authorization); actual human terminal input with the documented Bash/PowerShell paths, verify reports and owned cleanup |
| Lab 01 Docker | Opt-in A06 regression below; two distinct valid five-assertion runs, cleanup and no remaining owned resources |
| Free Lab Docker | Opt-in I03/I05 regression below; Apply/Stop/Resume, persistence and scoped cleanup; inspect any retained test recovery state |
| Identity / credentials | [D01 SPIRE](validation-todo.md#d01--spire-bootstrap), [D04 OpenBao](validation-todo.md#d04--openbao-policy-and-revocation); actual services and negative paths |
| Collector | [E04 Lab 08](validation-todo.md#e04--lab-08-correlated-telemetry); actual standalone Collector startup/debug comparison, not fixture mirror acknowledgement |

Record Docker Engine and Compose versions plus the verified local context
and actual test outcomes. Existing integration suites use explicit separate
opt-in switches and real Docker resources. In an isolated disposable
checkout with Docker running, free required ports and verified local Engine:

Bash:

```bash
docker version
docker compose version
docker context show
# Only after confirming local disposable Engine and free ports:
EAS_RUN_INTEGRATION=1 .venv/bin/python -m unittest discover -s tools -p 'test_compose_integration.py' -v
EAS_RUN_FREE_LAB_INTEGRATION=1 .venv/bin/python -m unittest dashboard.backend.test_free_lab_integration -v
```

PowerShell (fresh test shell without prior opt-in flags):

```powershell
docker version
docker compose version
docker context show
# Only after confirming local disposable Engine and free ports:
try {
    $env:EAS_RUN_INTEGRATION = "1"
    .\.venv\Scripts\python.exe -m unittest discover -s tools -p "test_compose_integration.py" -v
    if ($LASTEXITCODE -ne 0) { throw "Lab 01 Docker validation failed" }
} finally {
    Remove-Item Env:EAS_RUN_INTEGRATION -ErrorAction SilentlyContinue
}
try {
    $env:EAS_RUN_FREE_LAB_INTEGRATION = "1"
    .\.venv\Scripts\python.exe -m unittest dashboard.backend.test_free_lab_integration -v
    if ($LASTEXITCODE -ne 0) { throw "Free Lab Docker validation failed" }
} finally {
    Remove-Item Env:EAS_RUN_FREE_LAB_INTEGRATION -ErrorAction SilentlyContinue
}
```

Review the exit code and output after each suite; if one fails, stop and
inspect its owned disposable fixture and documented recovery state before
proceeding. Never remove unrelated containers, volumes, networks or operation
markers. Follow the corresponding lab's stop/cleanup instructions.

## Automated hosted validation (F05)

The [CI and release checklist](release-checklist.md) defines four hosted
baseline lanes invoking this same command and a separate online advisory
audit. Hosted CI and actual interactive local shell/browser/Docker checks
remain distinct; CI artifacts are not human-reviewed runtime acceptance.
Review actual job results before updating this matrix.

## Recording additional results

For each executed combination add a dated observation with Git revision
(and dirty flag), actual OS/architecture, exact Python/Node/npm/shell
versions, check statuses, observed pass/fail/skip counts and skip reasons.
For live checks include actual Docker Engine / Compose and browser versions
where applicable and expected versus actual outcome. A blocked attempt is
not a pass; record the blocker and next verification step. Keep previously
recorded results instead of overwriting them with a newer claim.
