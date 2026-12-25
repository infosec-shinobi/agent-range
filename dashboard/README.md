# Agent Range dashboard

Agent Range’s local dashboard provides B02 read-only manifest discovery; B03 host-side service probes; B04 allowlisted Lab 01 execution and E08 native Autopilot for Labs 05–10; B06 exact-ID evidence reads and manual guides; F02 control coverage; F03 historical evidence browsing and export, and E08.3a–b read-only multi-lab history and sanitized exports. React/TypeScript/Vite on 127.0.0.1:5173 proxies /api to FastAPI on 127.0.0.1:8090. No Docker socket, CORS wildcard, arbitrary command endpoint or external listener. TrustedHost middleware is defense in depth, not authentication. Do not expose either development server to a network. Existing lab ports 8000/8001/8081 are unchanged.

## Architecture

See [ADR-001 — Agent Range application stack](../docs/adr/ADR-001-playground-application-stack.md) for the decision, alternatives and tradeoffs.

Frontend navigation and typed API client are independent of lab internals. Versioned /api/v1 routes expose health and capabilities. The B02 backend discovers manifests via existing validators. B03 probes allowlisted services. B04 invokes the trusted host runner with a persistent dashboard lock. B05 streams structured observations; B06 displays detailed evidence; F01 aggregates validated Lab 01 assertions by canonical control. B07 handles packaging; no new Compose services in B01. Canonical control IDs remain in docs/controls/controls.json; G01 defines versioned external mapping packs, G04 projects evidence, G05 adds framework selection. No framework compliance inference. Proposed modules are not implemented yet.

The dashboard uses the [Agent Range brand kit](../docs/branding/README.md) for its theme-aware wordmark, application icon, typography, and palette.

The [Sandbox switch contract](../docs/architecture/sandbox-switch-semantics.md) defines the OPA fault and policy comparison controls, plus the distinction between configured settings and observed request outcomes.

## Prerequisites

Python 3.13+ (3.14 preferred) and Node.js 22 LTS or newer supported LTS, npm, existing repository virtual environment. Run commands from repository root unless noted. The committed npm and Python lockfiles pin the packaged build dependencies.

## PowerShell — terminal 1
```powershell
git pull origin main
.\.venv\Scripts\python.exe -m pip install -r dashboard/backend/requirements.txt
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_api -v
.\.venv\Scripts\python.exe -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090
```

## Bash — terminal 1
```bash
git pull origin main
.venv/bin/python -m pip install -r dashboard/backend/requirements.txt
.venv/bin/python -m unittest dashboard.backend.test_api -v
.venv/bin/python -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090
```

## Terminal 2 — both shells (repository root)
```sh
node --version
npm --version
cd dashboard/frontend
npm ci
npm run build
npm run dev
```

Open http://127.0.0.1:5173. Direct API docs http://127.0.0.1:8090/docs. Four API tests should pass, build should succeed, UI should report Connected. Navigate all pages; Overview/connectivity and Labs discovery are implemented. Toggle theme and reload to verify persistence. Stop backend with Ctrl+C and click Refresh; expect Unavailable. Restart backend and refresh; expect Connected. Stop both servers with Ctrl+C. Existing Docker services need not be stopped.

## Regression

For the current full regression baseline, use [F04 cross-platform validation](../docs/platform-validation.md): from the repository root run `python -m tools.validate_workspace` in the pinned environment after `npm ci` in `dashboard/frontend`. It includes exact host dependency checks, both Python suites, frontend test/build and packaged ASGI smoke; it does not start Docker or claim browser acceptance. [F05 CI and release checks](../docs/release-checklist.md) use the same baseline with separate online Python/npm advisory audits.

From root, with integration opt-in unset, run existing tools unittest discovery (PowerShell: .\.venv\Scripts\python.exe -m unittest discover -s tools -p "test_*.py" -v; Bash: .venv/bin/python -m unittest discover -s tools -p 'test_*.py' -v). Expect 22 passes and one skip. B01 validated by user on Windows: all 14 acceptance checks passed, including four API tests, frontend build, navigation, theme persistence, API failure/recovery and existing regression suite. Linux/macOS, dependency lockfile review and security audit remain outstanding.

## B02 — Lab discovery

See [ADR-002](../docs/adr/ADR-002-manifest-driven-lab-discovery.md). GET /api/v1/labs returns labs and issues; GET /api/v1/labs/lab-01 returns details. Unknown IDs return 404, unavailable catalog returns 503. Missing manifests are not discovered. Invalid entries are excluded with fixed diagnostic reasons. No execution or framework compliance claims.

Stop the prior development servers, pull main, reinstall backend requirements using the commands above and run:

PowerShell:
```powershell
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_api dashboard.backend.test_labs -v
```

Bash:
```bash
.venv/bin/python -m unittest dashboard.backend.test_api dashboard.backend.test_labs -v
```

Expected 12 tests, all pass or one symlink test skipped if OS permissions prohibit creating links. Restart API and rerun npm run build / npm run dev. Open Labs, verify Lab 01 shows five scenarios, six mapped controls and four required services. Expand both detail panels. Stop backend and refresh labs to verify error state; restart and retry. Re-run existing 23-test discovery with integration disabled. B02 validated by user on Windows: backend and original regression suites, API endpoints, frontend build, scenario/control details, themes, dynamic discovery and removal, duplicate-ID exclusion and diagnostics, and API failure/recovery all passed. Exact symlink skip count not reported. No new frontend dependencies.

### Optional manual discovery fixture (PowerShell)

From the repository root, use a new temporary directory (do not reuse an existing directory):

```powershell
New-Item -ItemType Directory labs/b02-discovery-test -ErrorAction Stop
Copy-Item labs/01-control-plane/README.md labs/b02-discovery-test/README.md
(Get-Content labs/01-control-plane/manifest.yaml -Raw) -replace '(?m)^id: lab-01\r?$', 'id: lab-99' | Set-Content labs/b02-discovery-test/manifest.yaml -Encoding UTF8
Select-String -Path labs/b02-discovery-test/manifest.yaml -Pattern '^id:'
```

Verify lab-99, refresh Labs and expect both cards. The optional carriage return handles Windows CRLF. Duplicate IDs instead exclude both entries; this behavior was manually validated. Remove the fixture after testing:

```powershell
Remove-Item labs/b02-discovery-test/README.md
Remove-Item labs/b02-discovery-test/manifest.yaml
Remove-Item labs/b02-discovery-test
```

Refresh and verify only Lab 01 remains.

## B03 — Service observations

See [ADR-003](../docs/adr/ADR-003-bounded-service-observations.md). GET /api/v1/services and GET /api/v1/services/{service_id} return point-in-time observations. No Docker socket or Compose changes. Unknown or failed observations do not establish container state. Control effectiveness always not_assessed.

From repository root with prior servers stopped and changes pulled:

PowerShell:
```powershell
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_api dashboard.backend.test_labs dashboard.backend.test_services -v
```

Bash:
```bash
.venv/bin/python -m unittest dashboard.backend.test_api dashboard.backend.test_labs dashboard.backend.test_services -v
```

Expect 24 tests (optional symlink skip). Start dashboard using commands above, build frontend and visit Services. With no lab running, four host endpoints should be unavailable and three internal services unknown, assuming ports are unoccupied. Start Lab 01 using docker compose up -d --build; wait for startup. Refresh Services: registry, gateway and Keycloak available; OPA and SPIRE unknown. OpenBao depends on whether optional overlay is running. Stop only gateway using docker compose stop gateway, refresh, then restore using docker compose start gateway. Stop OPA briefly only in a dedicated idle lab, refresh: gateway endpoint may still be available and OPA unknown. Restore using docker compose start opa. Do not infer enforcement from this view. Stop dashboard API, verify error, restart and refresh. Restore original lab state (docker compose stop only if you started the lab for this test; no volume deletion). Run original tools regression with integration opt-in unset. B03 validated on Windows by user: all 18 acceptance checks and optional live OpenBao test passed. Exact symlink skip count not reported. Linux/macOS remain unverified.

### Planned monitoring expansion

[ADR-008](../docs/adr/ADR-008-service-observation-contract.md) defines the service inventory, scope and freshness rules, and the internal collector handoff for H02. The Services view defaults to the B03 host-loopback checks. H02.4c adds a read-only registered-scope selector, separate deployment and health freshness, service coverage, and a selectable logical topology. To register, rotate or inspect a scope, follow the [trusted terminal workflow](../docs/architecture/h02-internal-monitoring-delivery.md#h024a--local-registration-and-api); dashboard refresh reads existing records only. On generation rotation, refresh registered scopes and explicitly select the current generation. No Docker access or control-effectiveness inference is added.

Internal OPA/SPIRE collector observations are scoped and optional; actual Docker qualification remains pending. Host-loopback OPA/SPIRE unknown states remain accurate and are never overwritten by a scoped observation. See H03–H05 for optional model gateways.

## B04 — Trusted execution

See [ADR-004](../docs/adr/ADR-004-trusted-runner-execution.md). Start the API as a single worker without reload, using the existing virtual environment. Run the application tests:

PowerShell:
```powershell
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_api dashboard.backend.test_labs dashboard.backend.test_services dashboard.backend.test_runs -v
```
Bash:
```bash
.venv/bin/python -m unittest dashboard.backend.test_api dashboard.backend.test_labs dashboard.backend.test_services dashboard.backend.test_runs -v
```

Expect 33 tests, optional symlink skip. Build and start frontend. Ensure local Docker context and ports 8000/8001/8081 free, no concurrent CLI or Compose operations. Stop existing Lab 01 services only if safe; do not delete volumes. Open **Autopilot**, click Run Lab 01 and confirm. Observe running then pass, exit 0, evidence path. Refresh or navigate away and back during execution; run continues. Verify duplicate POST returns 409 while active. Verify evidence using existing report CLI and scoped project resource checks. Repeat with a new run ID. Start existing Lab 01 manually, then submit a run: expect error exit 2, evidence with not_required cleanup and occupied-port reason; original environment preserved. Restore original state. Run original tools regression. B04 validated by user on 2026-11-25. Individual acceptance results, exact test/skip counts and platform were not restated; author did not independently execute validation. B05 is next.

API POST /api/v1/runs accepts only the JSON lab_id field with a code-allowlisted ID (currently lab-01, lab-05, lab-06, lab-07, lab-08, lab-09, lab-10) and Origin http://127.0.0.1:5173 and X-EAS-Action: start-run (other exact local development origins in ADR implementation). GET /api/v1/runs returns latest and lock state; GET /api/v1/runs/{id} returns latest matching ID. No raw logs or cancellation; B05 adds structured events. Browser disconnect does not cancel. Latest status is not durable; evidence is.

### E08.1 — Lab 05 native Autopilot pilot

Select **Lab 05 — MCP tool inventory and authorization** in Autopilot and select **Run Lab 05**. The approved runner starts a disposable, bounded loopback fixture in a child Python process; Docker and an LLM are not required. The same dashboard lock prevents concurrent supported lab runs. Do not start manual CLI runs concurrently. Expand **Execution timeline** and **Validated evidence**: all eleven assertions should pass with expected and observed HTTP results, and cleanup should be successful. The selector's manual guide explains how to run the interactive terminal mode separately.

The dashboard validates the current manifest, exact run/fixture identity and both saved reports before accepting the final outcome. Read the full fixture decisions, counters and effect verification locally at `data/lab-05/observations/<run-id>.json` with the evidence under `data/lab-05/evidence/<run-id>.json`. From the repository root use `python -m tools.run_mcp_lab --verify-run <run-id>` to revalidate the pair. The latest dashboard run remains visible while selecting another lab. Native report pairs do not enter the legacy Lab 01 history, export, retention or scorecard; after another run or restart use Evidence → Multi-lab history or the CLI verifier. No live topology or framework claims are inferred from these assertions.

[Integration milestones and constraints](../docs/architecture/e08-lab-integration.md) · [ADR-020](../docs/adr/ADR-020-dashboard-native-run-adapters.md)

### E08.2a — Lab 06 exact human approval Autopilot

Select **Lab 06 — Exact human approval and transaction authorization** and **Run Lab 06**. The confirmation starts a bounded native subprocess with a scripted fixture reviewer; it is not approval of a protected action by a human. For an interactive human participant, use the selected manual guide and run the separate terminal `--guided` workflow with Autopilot idle.

Expect 16 observed assertions, exit 0 and successful cleanup. Each scenario starts and tears down its own disposable fixture; repeated provisioning/readiness/cleanup events in the timeline belong to individual scenarios. The final status is only accepted after the exact evidence and observation pair has passed validation, including the scripted reviewer mode, current manifest, run identity and effect checks. The generic results omit approval IDs, preview digests and private fixture state. Inspect the pair at `data/lab-06/evidence/<run-id>.json` and `data/lab-06/observations/<run-id>.json`; verify using `python -m tools.run_approval_lab --verify-run <run-id>` from the repository root. The detailed observations show four writes across isolated scenarios, two in setup and two in the tested authorized actions, with zero added writes on denied actions.

The latest run and its evidence are shown independently of the lab selected in the picker; changing labs or restarting does not delete the local native report. The existing Lab 01 archive, export, retention and control coverage remain Lab 01-only.

### E08.2b — Lab 07 context trust Autopilot

Select **Lab 07 — Untrusted context and prompt-injection boundaries** and **Run Lab 07**. The fixed deterministic proposal stub exercises the trusted task boundary independently of untrusted context. It is not an actual prompt injection or model robustness evaluation. No Docker, external LLM or browser-supplied prompt is used. The manual guide offers the separate guided CLI.

Expect 22 observed assertions, exit 0 and successful cleanup. Repeated timeline provisioning and cleanup events refer to a fresh fixture for each scenario (114 events on a healthy full stream, including the manager acceptance/completion). A successful run validates the exact native report pair, automated mode, current manifest, expected decisions, task envelope, untrusted provenance, deferred lineage and independent protected state. Inspect `data/lab-07/observations/<run-id>.json` and `data/lab-07/evidence/<run-id>.json`, or run `python -m tools.run_context_lab --verify-run <run-id>` from the repository root. Four authorized reads and zero unauthorized reads, record writes or mock memory promotions were observed. The generic result view omits raw context content, IDs and digests. The Lab 01 historical archive, retention and control coverage remain unchanged.

### E08.2c — Lab 08 correlated telemetry Autopilot

Select **Lab 08 — Correlated agent security telemetry** and **Run Lab 08**. The fixed native runner performs actual local HTTP/W3C trace propagation and bounded OTLP/HTTP span reception. No Docker, external LLM, Collector mirror or browser-supplied collector address is used. The guided CLI and optional mirror remain separate.

Expect eight passing assertions, exit 0 and successful cleanup; 44 ordered events on a complete stream (eight independent fixture cycles). The native report pair must match the current manifest, exact run identity, native mode and non-guided flag. The generic result projection verifies the expected HTTP, independent effects and expected trace state without exposing span IDs or raw spans. Select **Open in Trace Explorer** on the completed run to load its exact ID in the independent read-only audit. Expect six complete traces, two expected incomplete traces, 50 received of 52 planned spans, three reads and one approved write. A deliberately dropped or rejected span accompanies an actual read; a policy denial has no tool span expected. Passing fixture assertions are not a claim of complete telemetry, Collector debug delivery or production control effectiveness.

Verify with `python -m tools.run_telemetry_lab --verify-run <run-id>` from the repository root. The local native pair and scoped trace audit/export remain accessible by ID after another lab replaces the latest dashboard run. The Lab 01 history, retention and scorecard are unchanged.

### E08.2d — Lab 09 emergency containment Autopilot

Select **Lab 09 — Emergency containment** and **Run Lab 09**. The fixed native subprocess owns one shared disposable fixture for all 23 sequential assertions. It performs actual local HTTP operations with synthetic opaque credentials, two live-check gateways, a protected-resource counter and an authenticated HTTP audit receiver. Recovery uses the scripted reviewer; there is no real human approval, production IAM, process termination or runtime isolation. No Docker, LLM or browser-supplied credential/target is used.

Expect 23 passing assertions, exit 0, successful cleanup and 31 ordered events on a complete stream (one provisioning and cleanup cycle for the whole run). A previously valid credential receives 403 from both gateways on suspension while introspection reports it valid; new issuance is blocked. Revocation changes the denial to 401, and restoration does not revive the old credential. Separate recovery prerequisites, fresh issuance, controlled authority outage and actual short-lived expiry are asserted. Four independently observed authorized reads and 38 received audit events were verified; no extra denied-case reads.

The generic result view checks the exact current manifest, non-guided mode, HTTP results, authority revisions, independent effects, audit correlation and propagation arithmetic. Inspect `data/lab-09/observations/<run-id>.json` and `data/lab-09/evidence/<run-id>.json`, or run `python -m tools.run_containment_lab --verify-run <run-id>` from the repository root. The sidecar preserves commit-to-denial, acknowledgement-to-probe-start and acknowledgement-to-denial measurements for both gateways at suspension and revocation. These are sequential observed upper bounds including local HTTP, audit, journal/scheduling overhead, not distributed convergence or an SLA. The generic view omits raw audit records/timing values; lab-specific visualization remains E08.5/J09. Native reports are not added to the Lab 01 archive, retention or scorecard, and Lab 08 Trace Explorer remains OTLP-only.

### E08.2e — Lab 10 retirement and recertification Autopilot

Select **Lab 10 — Retirement and recertification** and **Run Lab 10**. The fixed non-guided native subprocess owns one shared disposable fixture through 42 sequential assertions: registry and separate grant store, scoped gateway/resource, explicit job trigger and authenticated HTTP audit receiver. The reviewer is scripted. There is no actual external scheduler, production IAM, live human consent or periodic entitlement review; no Docker, LLM or browser-provided credential or proposal.

Expect 42 passing assertions, exit 0, successful cleanup and 50 ordered events on a complete stream (one fixture lifecycle). Retirement retains a tombstone and blocks valid original grants and old enrollment, but the first inventory still finds two valid residual grants, one orphan record and one orphan job. Custodian archive/cancellation and explicit revocation remove those exceptions; only then can an exact revision-bound review admit a distinct successor. The review is consumed and retained, the original cannot reactivate, old revoked grants get 401, the successor is denied the archived record and allowed its own record, and the cancelled job stays denied. Three independently observed reads (two original, one successor), one original job dispatch, no extra denied-case effects and 55 received fixture audit events were verified.

The adapter validates the exact manifest, run identity, guided false, returned inventory and independent source records, review, effects and audit before generic latest-run projection. Inspect `data/lab-10/observations/<run-id>.json` and `data/lab-10/evidence/<run-id>.json`; verify with `python -m tools.run_retirement_lab --verify-run <run-id>` from repository root. Raw inventory, review details and audit events remain local, not in the bounded generic table. The Lab 01 archive/retention/scorecard and Lab 08 Trace Explorer remain separate; multi-lab history is in E08.3a–b; additional visualization is future E08 work.

### Recover an Autopilot run with unconfirmed cleanup

Autopilot keeps the execution lock when cleanup cannot be verified. An occupied port, unreachable Docker Engine, or invalid Compose configuration detected before provisioning leaves all five assertions **Not run**. The lock releases after the dashboard validates the report. A Docker context inspection error detected before runner launch releases the lock without a report.

With the same dashboard still running, choose **Clear execution lock** in Autopilot if it appears. The dashboard offers it after observing the runner exit and receiving a validated report that Compose returned a cleanup error. It checks the original local Docker Engine for containers, networks, and volumes labeled with the exact disposable project. When all three checks are empty, the dashboard removes the marker and enables **Run Lab 01**. Saved evidence remains available.

If resources remain, keep the dashboard running, [inspect the disposable project](#inspect-the-disposable-project), clean up the verified resources, and select **Clear execution lock** again. Reloading the page keeps the option available while the original dashboard process is running.

Native latest-run **Validated evidence** uses the same bounded exact-pair read
as multi-lab history, exports and scenario facts, including file and manager
identity checks. A changed current run, unsafe or incomplete pair is rejected;
refresh Autopilot or explicitly select the historical lab/run instead. The
same bounded reader validates the native pair before acceptance.

**Request cancellation** is available during a running native Lab 05–10.
It requests a stop for the exact current run. The current scenario can finish,
then no new scenario starts and normal fixture teardown runs. The dashboard
waits for actual exit and validated partial evidence before unlocking. A
confirmed stop is an incomplete execution (exit 2, explicit cancellation
reason), not a failed assertion; observed results remain and later assertions
are not run. If normal completion wins the race its actual outcome is retained.
A prelaunch request may stop without evidence. Cancellation does not undo
effects or extend the 120-second native deadline.

Lab 01 does not offer this action. Deadline errors retain the execution marker
even after an owned child is killed and reaped, because verified fixture
cleanup may be missing. Closing the browser does not cancel a run. Losing
the parent pipe requests a stop, but a vanished dashboard cannot confirm
completion or release its lock.

For an exact native marker (Lab 05: `project == "ar-mcp-local-" + run_id`; Lab 06: `project == "ar-approval-local-" + run_id`; Lab 07: `project == "ar-context-local-" + run_id`; Lab 08: `project == "ar-telemetry-local-" + run_id`; Lab 09: `project == "ar-containment-local-" + run_id`; Lab 10: `project == "ar-retirement-local-" + run_id`; lowercase 32-character hex ID), there is **no Docker project**. Confirm the exact native child (`tools.run_dashboard_native`, matching run ID) and any related manual native CLI run have exited; its listeners and state are process-local. Stop the dashboard, inspect the marker and available local report pair, and remove only `data/dashboard-run.lock` once you have independently confirmed the process stopped. Do not apply Docker cleanup commands to native runs. If uncertain, retain the lock.

For older Docker markers, dashboard restarts, interrupted or timed-out commands, and unknown runner state, confirm the runner and its Compose commands have finished. Stop the dashboard to prevent another attempt during recovery. Follow the project checks below and remove the marker only after all three commands succeed and return no IDs. For an evidence maintenance marker with `"operation": "evidence-retention"`, verify the maintenance operation has stopped and review `data/retention-audit.jsonl` before removing its marker.

#### Inspect the disposable project

Run these checks in PowerShell from the repository root. Verify the marker matches the failed run and that the selected **local** Docker context is the same one the failed run used.

```powershell
$run = Get-Content .\data\dashboard-run.lock -Raw | ConvertFrom-Json
$run | Select-Object run_id, project
$context = docker context show
docker context inspect $context --format '{{.Endpoints.docker.Host}}'
docker --context $context info --format '{{.ServerVersion}}'
```

Only an exact `eas-a04-<run_id>` project is eligible for these checks. Each Docker command must succeed. Empty output from successful commands means no matching resources remain.

```powershell
if ($run.run_id -cnotmatch '^[a-f0-9]{32}$' -or $run.project -cne "eas-a04-$($run.run_id)") {
    throw 'The marker does not identify a disposable lab run.'
}
$label = "label=com.docker.compose.project=$($run.project)"
docker --context $context ps --all --quiet --filter $label
docker --context $context network ls --quiet --filter $label
docker --context $context volume ls --quiet --filter $label
```

If resources remain and you confirmed they belong to that disposable run, clean up that project with `docker --context $context compose -f compose.yaml -p $run.project down --volumes`. Repeat the checks. If the original dashboard process is running and offers **Clear execution lock**, use the button. For manual recovery, with the dashboard stopped and all checks empty, remove only the marker with `Remove-Item -LiteralPath .\data\dashboard-run.lock`, then restart the dashboard.

## Free Lab workspace

Free Lab creates persistent local environments alongside Manual, Autopilot, and Sandbox. I04 connects the catalog and lifecycle controls to the packaged dashboard. I05 adds an optional experiment container with a persistent workspace and scoped API relay. [Experiment quickstart](../docs/labs/free-lab-experiment.md) · [Validation to-do](../docs/validation-todo.md) · [Roadmap](../ROADMAP.md) · [Provisioning boundary](../docs/adr/ADR-009-safe-service-provisioning.md) · [Environment design](../docs/adr/ADR-010-free-lab-environments.md)

### J10 — Deployment topology

In Free Lab, choose a preset and any optional services and bindings, then select **Preview deployment**. Beneath the reviewed plan, **Deployment topology** has two views.

- **Dependencies** shows the selected services and their automatically included dependencies. Select any node to inspect its required services, conflicts, network membership, named volumes and endpoint declarations.
- **Networks & bindings** shows each service once and its declared bridge attachments. The experiment container attaches only to the experiment network; the approved relay also attaches to control. A published gateway binding adds the ingress bridge and an exact proposed IPv4 loopback port. Lines describe configuration, not traffic or an authorization result.
- **Plan identity** exposes the plan digest, catalog version and, after saving, exact environment ID, revision and generation. Saving reserves the reviewed bindings; Apply remains a separate explicit lifecycle action.
- The saved graph shows the last matching aggregate Docker inspection. Running, stopped, absent, partial, unknown, pending, recovery and inspection failures stay distinct. Only a matched running inventory verifies active port publication; a stopped environment retains its reservation. Service responsiveness and control effectiveness are not assessed. Refresh environment to get a new inspection.

Changing the draft invalidates the preview and its diagram. Importing a portable configuration resolves a fresh plan; selecting another saved environment resets diagram interaction. Pending adapters and declared conflicts remain in the configuration catalog. The diagrams make no extra service or Docker requests and do not replace the reviewed lifecycle controls.

[Desktop checks](../docs/validation-todo.md#j10--free-lab-deployment-topology)

### I07 — Portable configurations

Use **Export configuration** on a deployment preview or a saved environment to download its service selection. You can keep the file as a reusable preset. In **New environment**, choose **Import configuration** under **Presets**. Free Lab resolves the file against the current catalog, shows dependencies, and proposes any requested loopback port from current availability. Review the resulting plan, then choose **Save plan** to create a separate environment. **Apply environment** starts it.

Version 1 contains the schema version, explicitly selected service IDs, and requested loopback endpoint IDs.

```json
{
  "schema_version": 1,
  "service_ids": ["gateway"],
  "publish_endpoint_ids": ["gateway-tool-api"]
}
```

The export omits credentials, project and resource identities, assigned ports, and volume contents. It is a portable selection. The import endpoint accepts at most 8 KiB and rejects unknown fields, unsupported versions, and unavailable services or endpoints. Saving the reviewed plan reserves its proposed ports through the existing lifecycle API.

### Validate I04 in the dashboard

The registry-only save, apply, stop, and resume workflow was confirmed on Windows Docker Desktop, including reopening the saved environment after a dashboard restart.

Start the packaged dashboard with Docker running. Open **Free Lab** from Overview or the sidebar.

| Check | Expected result |
| --- | --- |
| Select **Core security** and preview. | The tool gateway is selected. Keycloak, OPA, and the registry appear as dependencies. The plan shows two persistent volumes and zero host bindings by default. |
| Select the optional gateway endpoint and preview again. | The previous preview clears on edit. The new plan shows the proposed `127.0.0.1` binding and container port. Pending adapters remain unavailable for selection. |
| Use **Registry only**, preview, then **Save plan**. | The environment appears in the picker as unapplied, with the registry volume in its saved plan. Docker provisioning starts when you choose **Apply environment**. |
| Apply, then stop the environment. | Observed state is **Running**, then **Stopped**. The project identity and named volume stay the same. The first build can take several minutes. |
| Restart the dashboard, select the saved environment, and resume it. | The original project and plan appear. Observed state returns to **Running** and the revision advances. |
| Refresh a stopped, saved environment while its Docker Engine is offline. | The last verified state stays visible. The Docker observation is **Unknown** and Resume is unavailable. Reconnect Docker and refresh before resuming. |
| Repeat in light and dark mode or a narrow window. | Both state labels and actions stay legible. The deployment table scrolls within its panel. |

Stop the test environment when finished. Saved environments and their reservations are persistent. **Recheck recovery** is available when the host confirms Compose exited successfully and needs to verify inventory again. [Lifecycle and recovery](#i03--free-lab-lifecycle-api)

### I02 — Free Lab catalog and deployment preview

The [versioned catalog](../infrastructure/free-lab/catalog.v1.json) makes the four Lab 01 services available for planning. Selecting the tool gateway adds Keycloak, OPA, and the agent registry. The SPIRE, OpenBao, LiteLLM, and Bifrost entries show why their adapters are pending. Preview defaults to internal endpoints. Selecting `gateway-tool-api` proposes an IPv4 loopback binding from TCP `18080–18179`.

Start the packaged dashboard and run this in PowerShell:

```powershell
$base = 'http://127.0.0.1:8090'
$catalog = Invoke-RestMethod "$base/api/v1/free-lab/catalog"
$selection = @{
    catalog_version = $catalog.catalog_version
    service_ids = @('gateway')
    publish_endpoint_ids = @('gateway-tool-api')
}
$plan = Invoke-RestMethod "$base/api/v1/free-lab/preview" -Method Post `
    -ContentType 'application/json' -Headers @{
        Origin = $base
        'X-EAS-Action' = 'preview-free-lab'
    } -Body ($selection | ConvertTo-Json -Compress)
$plan.services | Select-Object id, requires, networks, volumes
$plan.bindings
$plan.plan_digest
```

In Bash:

```bash
curl -fsS http://127.0.0.1:8090/api/v1/free-lab/catalog
curl -fsS http://127.0.0.1:8090/api/v1/free-lab/preview \
  -H 'Origin: http://127.0.0.1:8090' \
  -H 'Content-Type: application/json' \
  -H 'X-EAS-Action: preview-free-lab' \
  --data '{"catalog_version":"1.1.0","service_ids":["gateway"],"publish_endpoint_ids":["gateway-tool-api"]}'
```

Expect `keycloak`, `opa`, `registry`, then `gateway`, with one proposed binding on `127.0.0.1` and two planned named volumes. Repeating the same selection under the same catalog and port availability yields the same plan digest. A stale catalog or exhausted port pool returns HTTP 409. An unknown service, pending adapter, or disallowed endpoint returns HTTP 422. The preview checks current host availability and the reservations saved by Free Lab. Create rechecks the acknowledged digest under the operation marker. [Provisioning boundary](../docs/adr/ADR-009-safe-service-provisioning.md) · [Port policy](../docs/adr/ADR-010-free-lab-environments.md#port-policy)

### I03 — Free Lab lifecycle API

The localhost API stores the approved environment and its port reservations in `data/free-lab/state.sqlite3`. Each environment owns an `eas-free-<id>` Compose project. Create saves the approved plan. Apply provisions it on the verified local Docker Engine. Stop and Resume use the recorded containers and volumes. [Lifecycle and ownership design](../docs/adr/ADR-010-free-lab-environments.md)

#### Run the live Docker check

The registry lifecycle check passed on Windows with Docker Desktop and PowerShell. Live macOS and Linux verification is tracked under F04 in the [roadmap](../ROADMAP.md).

From the repository root, check that `docker info` and `docker compose version` both succeed with your local Docker Engine or Docker Desktop running. The opt-in test starts its own disposable registry project, writes a test value to its named volume, and checks the value, resource identities, and deployment generation after Stop and Resume in a fresh Python process. It cleans up the verified fixture on success and prints the exact project and state path if a lifecycle check fails.

On Windows, use PowerShell 5.1 or later.

```powershell
$env:EAS_RUN_FREE_LAB_INTEGRATION = '1'
try {
    .\.venv\Scripts\python.exe -m unittest dashboard.backend.test_free_lab_integration -v
} finally {
    Remove-Item Env:EAS_RUN_FREE_LAB_INTEGRATION
}
```

On macOS or Linux, use Bash or Zsh.

```bash
EAS_RUN_FREE_LAB_INTEGRATION=1 .venv/bin/python -m unittest dashboard.backend.test_free_lab_integration -v
```

#### Walk through the lifecycle API

For a manual check, run the packaged dashboard with Docker Desktop running. Use a dedicated registry environment in PowerShell. The fixture uses a named volume and internal networking.

```powershell
$base = 'http://127.0.0.1:8090'
$root = "$base/api/v1/free-lab"
$previewHeaders = @{ Origin = $base; 'X-EAS-Action' = 'preview-free-lab' }
$manageHeaders = @{ Origin = $base; 'X-EAS-Action' = 'manage-free-lab' }
$catalog = Invoke-RestMethod "$root/catalog"
$selection = @{ catalog_version = $catalog.catalog_version; service_ids = @('registry') }
$preview = Invoke-RestMethod "$root/preview" -Method Post -Headers $previewHeaders `
    -ContentType 'application/json' -Body ($selection | ConvertTo-Json -Compress)
$selection['plan_digest'] = $preview.plan_digest
$selection['request_id'] = [guid]::NewGuid().ToString('N')
$lab = Invoke-RestMethod "$root/environments" -Method Post -Headers $manageHeaders `
    -ContentType 'application/json' -Body ($selection | ConvertTo-Json -Compress)

function Send-FreeLabAction($environment, $action) {
    $payload = @{ expected_revision = $environment.revision; request_id = [guid]::NewGuid().ToString('N') }
    Invoke-RestMethod "$root/environments/$($environment.id)/$action" -Method Post -Headers $manageHeaders `
        -ContentType 'application/json' -Body ($payload | ConvertTo-Json -Compress)
}

$lab = Send-FreeLabAction $lab 'apply'
$lab = Send-FreeLabAction $lab 'stop'
Invoke-RestMethod "$root/environments/$($lab.id)"
```

Restart the dashboard while the fixture is stopped, then run `$lab = Send-FreeLabAction $lab 'resume'` in the same PowerShell session. Read the environment again and verify `observed_state` changes from `stopped` to `running` with the original deployment generation. Compare the container and named volume identities on the recorded project before and after. The preview example can also check gateway loopback allocation on a qualified Docker Engine 28 or newer. A reservation stays assigned while its environment is stopped.

A timed-out or unconfirmed lifecycle operation keeps its exact request ID in `data/dashboard-run.lock`. Inspect the environment and the original Engine before making changes. The environment response reports fresh observed state, the last verified state, and any pending operation ID. If `can_reconcile` is true, POST to the same environment's `/reconcile` endpoint with the pending operation ID as `request_id` and the last verified environment revision as `expected_revision`. Use the lifecycle headers above. This rechecks inventory after a known successful Compose exit and records the result if it matches the approved scope. If Compose termination is uncertain after restart, use operator review. Keep both the state database and marker until the helper and Compose operations have ended and the owning project has been reconciled. The Autopilot recovery action applies to Autopilot run markers. [Provisioning recovery](../docs/adr/ADR-009-safe-service-provisioning.md#coordination-and-recovery)

## B05 — Structured operation events

See [ADR-005](../docs/adr/ADR-005-structured-operation-events.md). Run the B04 application test command with dashboard.backend.test_events appended (40 tests expected, optional symlink skip). Run original tools regression and npm run build. Start single-worker API and frontend as above. With lab ports free, start Lab 01 from **Autopilot**. Observe accepted, manifest validation, provisioning, readiness/authentication, five assertion events, cleanup, evidence saved and terminal outcome. Verify sequence IDs increase, no credentials or raw logs, and final status matches validated evidence. Navigate away and back or reload during execution: replay from beginning, no duplicate sequence IDs, no new execution. For a completed run, use curl.exe (PowerShell) or curl (Bash) -N -H "Last-Event-ID: 3" http://127.0.0.1:8090/api/v1/runs/<run-id>/events; expect only IDs greater than 3 and terminal close. Invalid cursor 400, unknown run 404. E08.6b2: terminal cursor already caught up returns 204, and all stream slots are released on disconnect. The event journal is in-memory for the current operation only; reconnect does not cancel the run. Repeat occupied-port test: no invented readiness or assertions, terminal error, original infrastructure preserved. Verify lock release and scoped cleanup on successful run. User confirmed 17 of 18 acceptance checks passed on 2026-11-25: dashboard and tools regression, frontend build, live events, assertion results, ordered SSE replay and reconnect, invalid cursor rejection, browser independence, evidence agreement, lock release, scoped cleanup and occupied-port protection. Original tools suite reported 22 tests and one skip; discrepancy from expected 23 remains unreconciled. Light/dark timeline verification outstanding, carried into B06. No independent execution by author.

Event journal is latest-run only and memory resident; restart loses replay, not evidence. Spool is bounded to 32 KiB / 128 runner observations and removed after supervision; abnormal termination can leave ignored files. Eight simultaneous SSE streams maximum. Heartbeats approximately every 10 seconds. REST polling remains authoritative. Sandbox and Free Lab adapters are planned, not implemented. No new dependencies.

## B06 — Results and manual mode

See [ADR-006](../docs/adr/ADR-006-read-only-evidence.md). Append dashboard.backend.test_results to the B05 application test command (49 tests expected, optional symlink skip). Run original tools regression (user previously reported 22 tests, one skip; discrepancy from 23 expected remains open) and frontend build. Start dashboard as before. Execute Lab 01 with ports free; verify five passing assertions, six mapped controls, safe reasons, manifest match and successful cleanup. Compare with CLI evidence. GET /api/v1/runs/{run_id}/evidence exposes a projected report, not raw content. Known active run returns 409, missing ID 404, malformed evidence 422. Historical exact-ID reads supported; no listing. Open manual guide in **Labs** and **Autopilot**; check Bash and PowerShell variants, safety warnings and escaped text. Do not execute manual operations while Autopilot runs. Repeat occupied-port test using only an existing safe lab environment; verify accurate reason, five not_run assertions and no claimed effectiveness. Check timeline and results in both themes, SSE replay and cleanup regression. B06 validation complete (user-reported).


B06 follow-up (2026-11-30): User confirmed all 22 original acceptance criteria, including lock/spool removal and B05 theme verification. UI refinement remains pending validation: duplicate sibling React keys corrected with distinct evidence/timeline prefixes; evidence collapsed by default with run ID, finish time, compact table and outcome colors; manual rendered using pinned react-markdown 10.1.0 and remark-gfm 4.0.1, raw HTML skipped, links inert and images suppressed. Run npm install and npm run build; verify one evidence panel across polling and successive runs, collapse state, both themes and rendered manual. Lockfile generation and independent build validation remain outstanding. Refinement subsequently validated; B06 complete.


2026-11-30: User confirmed all 22 original B06 checks and all 12 UI refinement checks, including lock/spool cleanup, both themes, rendered Markdown, compact collapsible evidence, run identity, no duplicate panels during polling, replacement on subsequent runs and SSE continuity. B05 theme check closed. No independent runtime execution by author; dependency lockfile and original tools test-count discrepancy remain outstanding.


## B07 — Packaged host startup

See [ADR-007](../docs/adr/ADR-007-host-packaging.md). Stop development servers first. Python 3.13 or newer (3.14 preferred; 3.13 CI baseline; actual version acceptance recorded separately), Node 22 LTS, Docker CLI/Compose and a local Docker context required for setup. Create .venv if missing (Windows: py -3.14 -m venv .venv; Bash: python3.14 -m venv .venv). Committed npm lock is synchronized; use npm ci via launcher. From root run Windows: .\\.venv\\Scripts\\python.exe dashboard/launch.py --setup; Bash: .venv/bin/python dashboard/launch.py --setup. Open http://127.0.0.1:8090. Subsequent launches omit --setup. Node not required at runtime. Stop with Ctrl+C when idle. Preserve data/ on upgrades; never remove recovery marker automatically. No Compose dashboard profile or Docker socket mount. Python version pins are candidate lock, not hash verified. Run python -m pip check and all dashboard tests including dashboard.backend.test_static_ui (54 expected total); original tools tests unchanged. Verify root/assets, API 404, untrusted Host, origin rejection, run/stream/results/manual, cleanup, restart and exact-ID historical evidence. No independent execution yet.


B07 closure (2026-11-30): User reported 25/25 functional and 5/5 final checks, 54 application tests passing, clean environment setup, Vite 6.4.6, npm ci and audit zero findings, production build and packaged startup. Vite started; API proxy refused connections because backend was stopped, so simultaneous development API integration was not reverified. esbuild 0.25.12 install-script approval warning nonblocking; no blanket approval recommended. Python hash lock, Python/container audits, Linux/macOS and independent execution remain unverified. B07 complete; J01 next.


J01 initial implementation: native SVG Components workspace, typed authored Lab 01 dataset, validation, geometry, node inspection and bounded step navigation. No dependencies or backend changes. Run npm ci, npm run build and npm audit from dashboard/frontend. J02/J03 retain whole-path/reset/playback and additional examples. No live telemetry claims.

J01 validation: Windows manual validation passed all 22 initial checks. The Components legend now sits above the diagram and shows the renderer’s arrow styles, resources, active resources and boundaries. Independent verification passed `npm ci`, the production build with TypeScript checks, `npm audit` (zero findings), all 54 dashboard tests and 22 tools tests (one opt-in Docker lifecycle test skipped). Packaged Chromium checks passed at 360px and 1280px in both themes, including legend placement and wrapping, edge swatches, favicon response, all nine flow steps and keyboard selection. The esbuild install-script notice was nonblocking. Frontend lint and test scripts are absent.

J01 closure: The Windows follow-up passed all three remaining checks. Five invalid fixtures displayed actionable errors. Swapping a dataset with reused IDs cleared the primary flow and inspector. Two diagrams kept independent selection, progress, SVG IDs, arrow markers, and accessibility references. Independent Chromium validation also passed all three checks. The dashboard and temporary validation page use the Agent Range network A at `/assets/agent-range-favicon.svg`. J02 is next. Windows validation confirmed the Agent Range icon appeared after the favicon fix.

## J04 — Component catalog and health

Open **Components → Catalog & health** to see the reference architecture for the repository's combined Compose definitions, including optional identity and secrets profiles and the one-shot SPIRE bootstrap helper. Select a resource to see its purpose, source, dependencies, observed health, and check scope.

- **Available** and **Unavailable** describe fixed loopback checks of the default service ports. **Unknown** indicates missing or unverified observations, including the internal services awaiting H02. **Stale** preserves a previous result after 30 seconds; choose **Refresh services** for a new check. A failed refresh never extends freshness. The one-shot helper is **Not applicable**.
- The declared profile, actual deployment and observed health are separate fields. A matching loopback response does not identify its Compose project, or establish whether a control works. Deployment and enabled state remain unknown until a scoped inventory is available.
- Keycloak and OpenBao offer approved local console links only when their default endpoints have a fresh available observation. They open a new tab on explicit click. No credentials are included and the links are unrelated to dynamically allocated Free Lab or disposable-run ports.
- Switch to **Lab 01 flows** to use the original diagrams. **Services** still provides the independent B03 observations.

Run `npm ci`, `npm test`, `npm run build`, and `npm audit` from `dashboard/frontend` (use a current Node 22 LTS release or newer for the native TypeScript test runner). [Desktop smoke checks](../docs/validation-todo.md#j04--component-catalog)

## J07 — Autopilot execution progress

In **Autopilot**, start Lab 01 with Docker running and the lab ports free. Watch **Execution progress** for the six checkpoints and five assertion rows. Expand **Service observations** to inspect the gateway, registry, and Keycloak checks as they arrive. The diagram leaves OPA and the protected operation unknown because the execution stream has no independent observations for them. Its lines show the logical architecture.

- During the run, expand **Execution timeline** to inspect event sequence numbers. Reload the page and return to **Autopilot** to check that the same run replays without duplicates.
- A successful run shows five passes with actual HTTP statuses of 403, 403, 200, 403, and 403 in manifest order. Once the exact-run evidence loads, the assertion table uses its outcomes and HTTP values. **NOT RUN** comes from validated evidence. A missing observation stays **Unknown** when the run ends or the stream reports a gap.
- Start another run and check that the previous run's observations clear. The in-memory event journal covers the latest run and resets with the dashboard. Saved reports remain browsable in **Evidence**. If Autopilot reports an invalid or unavailable stream, **Replay execution events** opens a fresh subscription.

## J02 — Diagram flow controls

Open **Components**, choose **Lab 01 flows**, and use **Flow** to select one of the illustrative Lab 01 paths.

| Flow | What to check |
| --- | --- |
| Allowed read | Nine steps reach the synthetic record operation. The final step shows expected HTTP 200. |
| Credential return | Three steps visit the client, Keycloak, and the client again. The dashed return edge points back toward the client. |
| Blocked delete | Eight steps end at the tool gateway. The dash-dot blocked edge and expected HTTP 403 are shown at the last step. The protected operation stays dimmed. |

- Advance to step 3 of **Allowed read** and select **Whole path**. The selected flow is highlighted and its numbered visits remain visible. Click **Next** to resume at step 4, or toggle **Whole path** off to return to the retained step.
- Select **Reset** to return to step 1 while keeping the current flow. **Clear** restores the full topology.
- With a flow active, click a node or focus it and press Enter or Space. Its inspector takes over the highlight. Close the inspector to restore focus to the selected node, then select a flow to confirm the inspector clears.
- Test Left Arrow, Right Arrow, and Escape from the diagram or its buttons. At narrow widths, the SVG scrolls inside the diagram while the controls wrap.

The paths illustrate expected behavior. J02 checks can run with the dashboard alone because the diagram reads local topology data.

## J03 — Diagram playback

Open **Components**, choose **Lab 01 flows**, select a flow, and choose **Play**. The active node and narrative advance together. The moving dot follows the authored path for each step that has an incoming edge.

- **Speed** sets the step interval. **0.5×** gives four seconds, **1×** gives two seconds, and **2×** gives one second. Changing speed during playback starts a fresh interval on the current step.
- **Pause** keeps the current step and hides the moving dot. **Play** starts that step again. At the final step, **Play** restarts the flow from step one.
- Back, Next, Reset, Whole path, Clear, and inspecting a node stop playback. Choosing a different flow starts it at step one, ready for manual navigation or Play.
- Turn on your device or browser’s reduced-motion preference to step through the same narrative on the clock with the packet hidden.

For a quick check, play **Credential return** at **2×** and watch the dot travel to Keycloak and back to the client. **Blocked delete** finishes at the tool gateway with expected HTTP 403. The last step stays visible for a full interval, then playback stops. These are illustrative paths. Run results and evidence are available in **Autopilot**.

## C02 — Sandbox configuration API

With the local backend running, read the default settings and try apply and reset from PowerShell.

```powershell
$SandboxConfig = 'http://127.0.0.1:8090/api/v1/sandbox/config'
$SandboxCurrent = Invoke-RestMethod $SandboxConfig
$SandboxCurrent

$SandboxUpdate = @{
    expected_revision = $SandboxCurrent.revision
    settings = @{ opa_dependency_fault = 'on'; policy_comparison = 'off' }
} | ConvertTo-Json
$SandboxApplied = Invoke-RestMethod $SandboxConfig -Method Put -ContentType 'application/json' `
    -Headers @{ Origin = 'http://127.0.0.1:8090'; 'X-EAS-Action' = 'configure-sandbox' } `
    -Body $SandboxUpdate
$SandboxApplied

$SandboxReset = @{ expected_revision = $SandboxApplied.revision } | ConvertTo-Json
Invoke-RestMethod "$SandboxConfig/reset" -Method Post -ContentType 'application/json' `
    -Headers @{ Origin = 'http://127.0.0.1:8090'; 'X-EAS-Action' = 'reset-sandbox' } `
    -Body $SandboxReset
```

The apply response shows the committed settings and revision, with runtime availability reported separately. Reset returns both switches to `off`. Try the old revision again and expect HTTP 409 after a change. Restart the backend and read the configuration again to verify persistence.

## C03 — OPA dependency fault experiment

Start with both Sandbox switches off. With the local backend running, use the C02 commands to read, apply, and reset the configuration. At each state, run this PowerShell command with the current acknowledged revision.

```powershell
$SandboxConfig = 'http://127.0.0.1:8090/api/v1/sandbox/config'
$SandboxRevision = (Invoke-RestMethod $SandboxConfig).revision
$SandboxRun = @{ expected_revision = $SandboxRevision; scenario = 'active-read' } | ConvertTo-Json
Invoke-RestMethod 'http://127.0.0.1:8090/api/v1/sandbox/experiments' -Method Post `
    -ContentType 'application/json' `
    -Headers @{ Origin = 'http://127.0.0.1:8090'; 'X-EAS-Action' = 'run-sandbox' } `
    -Body $SandboxRun
```

| Configuration | Scenario | Gateway status | Outcome |
| --- | --- | --- | --- |
| OPA fault off | `active-read` | 200 | `allowed` |
| OPA fault off | `active-delete` | 403 | `policy_denied` |
| OPA fault on | `active-read` | 503 | `decision_unavailable` |
| After reset | `active-read` | 200 | `allowed` |

For each completed experiment, expect the dashboard endpoint to return HTTP 200 with the actual gateway status in `gateway_http_status`. During the outage, expect `opa_fault_reached: true`, `protected_operation_reached: false`, and `opa_availability: unknown`. The experiment runs the shared gateway handler with Sandbox fixtures and needs only the local dashboard backend.

## C04 — Policy outcome comparison

Use the C02 PowerShell apply command with `opa_dependency_fault = 'off'` and `policy_comparison = 'on'`. Then run the C03 experiment with `scenario = 'active-delete'` and the acknowledged revision.

- The gateway result should show `gateway_http_status = 403`, `outcome = policy_denied`, and `protected_operation_reached = false`.
- `policy_comparison.status` should be `simulated` and `projected_outcome` should be `protected_operation_would_be_reachable`.
- With both settings on, repeat the delete at the new revision. The gateway returns 503 with `decision_unavailable` and the comparison is `unavailable`.
- Reset, then repeat the delete at the reset revision. The gateway returns 403 and the comparison is `disabled`.

## C05 — Sandbox workspace

Open **Sandbox** in the dashboard. The configuration card shows the backend's acknowledged revision and applied switch settings. Presets stage the switch settings and choose a request scenario. Select **Apply settings** if the draft differs from the applied settings, then select **Run experiment**.

| Check | Expected result |
| --- | --- |
| Reset Sandbox settings, then run Baseline read | Gateway HTTP 200, Allowed, assertion PASS |
| Select OPA outage | The draft fault switch is on and the applied value stays off. Run is disabled until you apply the draft. |
| Apply OPA outage, then run | Gateway HTTP 503, Decision unavailable, assertion PASS. The configured fault was reached and live OPA availability is Unknown. |
| Select Compare delete policy, apply, then run | Gateway HTTP 403, Policy denied, assertion PASS. The permissive outcome is labeled a simulated projection and the observed protected operation was unreached. |
| Reset Sandbox settings | Both applied switches are off, the scenario returns to active-agent read, and the observation clears. Run again for HTTP 200. |
| Open two dashboard tabs. Apply a change in one tab, then try to run from the older revision in the other. | The stale run is rejected. The second tab shows the latest acknowledged settings and asks you to review them before retrying. |

Run the same checks in either theme. These experiments use the shared gateway with an isolated fixture and need only the local dashboard backend. Use **Services** for live infrastructure checks and **Evidence** for saved Autopilot results.

## J08/C06 — Sandbox topology

Run the C05 checks and watch **Sandbox topology** below the experiment. Inspect a node by clicking it or focusing it and pressing Enter. Close the inspector with Escape.

| Scenario | What to check in the diagram |
| --- | --- |
| Before a run or after reset | Paths are Unknown. The configuration card shows baseline and applied settings. |
| Baseline read | The request, registry response, allow decision, and record operation are observed. Keycloak stays Unknown. |
| Delete with comparison off | The gateway shows HTTP 403 and the record operation is Not reached. |
| Compare delete policy | The denial stays highlighted. The dotted projection points toward the record operation, which remains Not reached in the observed result. |
| OPA outage | The request to OPA is Unavailable, the gateway shows HTTP 503, and the policy return path is Unknown. |

Changing a draft setting leaves the acknowledged settings and observed paths tied to the previous revision until Apply succeeds. A changed revision clears the overlay until you run again. The diagram shows activity inside the isolated fixture. Use **Services** for live infrastructure health.

## J12 — Architecture comparisons

- **Components → Compare flows** opens independent reference and comparison diagrams, initially showing Allowed read and Blocked delete. Both are authored examples, not measured runs. Change each flow, step, play/pause, inspect, and zoom independently. Fit shows the whole drawing; Readable size and Enlarged allow local scrolling. On narrow screens the panels stack. Existing **Lab 01 flows** and **Catalog & health** remain available.
- **Sandbox → Compare architecture → Baseline vs applied** compares the selected scenario's expected behavior with the acknowledged switch settings and the matching isolated fixture observation. Run explicitly to populate the actual result. Draft changes do not change the applied revision; applying or resetting settings invalidates the old result.
- Load **Compare delete policy**, apply, and run. A verified HTTP 403 denial enables **Enforcing vs permissive**. The left graph shows the actual blocked operation; the right shows hypothetical reachability. No permissive request is executed and there is no projected status code or assertion. Expand **Observation provenance** for the exact scope, revision, operation ID and timestamp.

These views require no Docker services and issue no experiment or infrastructure requests merely to compare diagrams. They are not a historical evidence comparison or a live infrastructure health assessment. Run the typed model regressions with `cd dashboard/frontend` then `npm test`. The production build includes TypeScript checking; the frontend has no standalone lint command. [Desktop smoke checks](../docs/validation-todo.md#j12--architecture-comparison).

## J05 — Guided Lab 01 walkthrough

In **Labs** or **Autopilot**, open **Guided walkthrough** under Manual mode. Choose **Bash** or **PowerShell**, then use **Back** and **Next** to move through all nine steps. Each step shows its commands and expected outcome from the original manual and highlights the relevant components. Run the selected commands in your own terminal. The SVG is an illustration of the current step.

For a quick check, step from obtaining a credential to testing an unregistered agent. The highlight should move from Keycloak to the gateway, registry, and policy path. At **Allow read and deny delete**, the guide should show expected HTTP 200 for the read and HTTP 403 for the delete. Switch shells and check that only the selected command block appears. **Open Bash / PowerShell guide** shows the full manual with prerequisites and troubleshooting.

## F01 — Control evidence API

With the dashboard running, query the local read-only endpoint in PowerShell.

```powershell
$coverage = Invoke-RestMethod http://127.0.0.1:8090/api/v1/controls
$coverage.controls | Select-Object id, name, coverage
$coverage.controls | Where-Object id -eq REG-01 | ConvertTo-Json -Depth 8
```

In Bash, use `curl -fsS http://127.0.0.1:8090/api/v1/controls`. The endpoint shows all 71 canonical draft controls (catalog version and digest included), mapped Lab 01 scenarios, and run IDs for their latest validated attempt and conclusive result. A fresh archive shows every control as `untested`. After a successful run against the current manifest, six controls show `assertions_passed`. The corresponding report remains available at `/api/v1/runs/{run_id}/evidence`. [Coverage rules](../docs/labs/evidence-format.md#f01--control-coverage)

## F02 — Controls scorecard

Open **Controls** from the navigation or Overview. Select **Legacy Lab 01 scorecard** in Evidence scope to reproduce the original F02 view. Search by control ID or name, or filter by coverage. Select a control to see its objective, enforcement point, and mapped lab scenarios. Each scenario shows the expected HTTP status and the latest recorded attempt when available. If a newer attempt was inconclusive, the earlier completed assertion remains visible with its own timestamp and run ID.

To validate the view with your existing results, choose **REG-01** and open **View run evidence** on its unregistered-read scenario. A passing result should show expected and actual HTTP 403. The evidence panel should identify the same run. Choose **REG-02** to check that an unmapped control remains **Untested**. A fresh archive shows all 71 controls as Untested. A passing historical Lab 01 fixture affects only its original six mapped controls, not expanded criteria. **Refresh coverage** reloads the snapshot after a run.

The source counts flag reports from another manifest version, invalid evidence, and reports awaiting runner confirmation. Coverage describes the validated lab assertions. Control effectiveness remains unassessed.

## F03 — Historical Evidence workspace

Open **Evidence → Lab 01 archive & pins** to see legacy saved runs, newest first. Filter by lab, outcome, or an inclusive UTC completion date range. Choose a run ID to open its assertions. **Download JSON** and **Download Markdown** export the same validated run with its manifest hash, assertion results, and control IDs. Downloads use the projected evidence with allowlisted diagnostics.

For a quick validation, open two different run IDs and check that each shows its own results and manifest match status. Download both formats for one run and verify the ID in the filename and contents. Restart the dashboard and confirm those runs still appear. If you have more than 20 reports, check **Next** and **Previous**. The **Autopilot** workspace continues to show the latest dashboard run. [History API and export format](../docs/labs/evidence-format.md#f03--historical-index-and-export)

## J06 — Saved-run relationship diagram

Open **Evidence → Lab 01 archive & pins**, choose a saved run ID, and expand **Relationship diagram**. Select an assertion, control, or enforcement point to highlight its connected records and open the inspector. Press **Escape** or close the inspector to restore the full diagram.

For Lab 01, select `unregistered-read` and verify its recorded links to **REG-01** and **AUTH-04** against the assertion table. Use the legend to distinguish stored assertion-to-control mappings from current catalog enforcement references. Compare two saved runs to verify the run ID, manifest hash, and results update together. If a historical run has a different manifest, check for the drift label and compare its mappings with its JSON download. Skipped assertions display **Not run**, and an executed assertion without a recorded HTTP result displays **Unknown** for actual HTTP.

[Diagram delivery plan](../docs/architecture/interactive_diagrams_delivery_plan.md#j06-saved-evidence-relationships)

## F07 — Application settings for evidence retention

The dashboard stores the retention policy in `data/settings.sqlite3`. Defaults are disabled, a 500-run target, unlimited age, and protection for failed, errored, and pinned runs. The settings API saves these preferences separately from preview and activation. [Retention design and API contract](../docs/architecture/evidence-retention.md)

With the dashboard running, read and save a run-count preference in PowerShell. Restart the dashboard and query the API again to check the saved revision and count.

```powershell
$SettingsUrl = 'http://127.0.0.1:8090/api/v1/settings'
$current = Invoke-RestMethod $SettingsUrl
$current.evidence_retention.max_saved_runs = 250
$body = @{
    expected_revision = $current.revision
    evidence_retention = $current.evidence_retention
} | ConvertTo-Json -Depth 4
Invoke-RestMethod $SettingsUrl -Method Put -ContentType 'application/json' `
    -Headers @{ Origin = 'http://127.0.0.1:8090'; 'X-EAS-Action' = 'configure-settings' } `
    -Body $body
```

## F08 — Evidence retention engine

Read the preview before applying a retention policy. This request is read-only and reports the exact candidates and protections.

```powershell
$preview = Invoke-RestMethod 'http://127.0.0.1:8090/api/v1/retention/preview'
$preview.candidates | Format-Table run_id, finished_at, outcome, reasons
$preview.protected | Format-Table run_id, outcome, protections
```

Pins persist alongside settings. Confirmed manual cleanup applies the reviewed candidate list. Automatic cleanup requires activation of the saved policy revision and runs after a dashboard-managed run has finalized its evidence. For validation, use disposable reports and verify the removed IDs in the Evidence workspace and audit log. [Retention API and safeguards](../docs/architecture/evidence-retention.md#f08-retention-engine)

## F09 — Retention controls

Open **Settings** to set the run target, maximum age, and protections. Leave either limit blank for unlimited retention by that criterion. **Save policy** records the revision. To schedule cleanup after future dashboard runs, enable the automatic preference, save the policy, and choose **Review automatic activation** followed by **Activate automatic cleanup**.

The storage card shows report count, validated bytes, pins, and protected candidates. The preview lists the exact run IDs with their eligibility and protections. For manual cleanup, review the list and choose **Review manual cleanup**, then confirm the displayed removal count. Refresh the preview if settings, pins, or reports changed in another tab.

In **Evidence → Lab 01 archive & pins**, expand a saved run and choose **Pin run** or **Unpin run**. Pins protect evidence when **Preserve pinned runs** is enabled. For a cleanup walkthrough, use disposable reports and check the removed IDs against the preview and audit log. [Retention safeguards](../docs/architecture/evidence-retention.md)

## E05 — Lab 08 Trace Explorer

Generate the native scenario evidence through Autopilot and choose **Open in Trace Explorer**, or run `python -m tools.run_telemetry_lab` from the repository root and open **Trace Explorer** manually. It provides read-only saved run discovery/by-ID access, expected tree and recorded timing, gap filtering, actual policy/approval/effect attributes and independent tool-state comparisons, and a validated JSON audit export. No new service or Docker is needed for native inspection; see [Lab 08](../labs/08-telemetry/README.md#e05--inspect-saved-traces-in-the-dashboard) and [ADR-017](../docs/adr/ADR-017-lab08-trace-audit-view.md).

Routes: GET `/api/v1/telemetry/lab-08/runs`, GET `/api/v1/telemetry/lab-08/runs/{run_id}`, GET `/api/v1/telemetry/lab-08/runs/{run_id}/export`. This view uses the shared exact native pair and manager gates. Current or retained unconfirmed runs are pending, invalid pairs are excluded, and historical CLI modes are preserved. Discovery scans both directories with bounded work; exact ID lookup and export revalidate, even if discovery hits its limit. See [ADR-033](../docs/adr/ADR-033-trace-gates-and-event-reconnect.md). It is not the Lab 01 archive or a Collector query. E08.2c connects the exact run ID from Autopilot; E08.3b also links it from multi-lab history.

### E08.3a — Multi-lab historical evidence API

With the local dashboard running (root: `http://127.0.0.1:8090`), use the independent bounded history endpoint to discover validated saved reports for Labs 01 and 05–10, including CLI pairs and older Autopilot runs. Example in PowerShell:

```powershell
$base = "http://127.0.0.1:8090/api/v1/evidence/multi-lab"
$page = Invoke-RestMethod "${base}?lab_id=lab-10&limit=20"
$page.counts
$page.runs
if ($page.runs.Count -gt 0) {
    Invoke-RestMethod ("${base}/lab-10/" + $page.runs[0].run_id)
}
```

Bash: `curl -fsS 'http://127.0.0.1:8090/api/v1/evidence/multi-lab?lab_id=lab-10&limit=20'`. To read exact detail use the returned lab ID and run ID under the same base path. The optional outcome filter is pass/fail/error; pass the returned next_cursor as a URL-encoded query value. Valid/invalid/pending counts explain why an entry is absent; 503 means the scan could not complete safely (try one lab or exact detail), not an empty archive. Recorded guided/mode fields are not authenticated execution provenance. Native failure can have equal expected and actual HTTP status. Generic results never expose raw sidecars, and control effectiveness is not_assessed. E08.3b adds the dashboard view and composite-ID exports described below; the legacy Lab 01 archive, scorecard, retention and pinning are unchanged. See [ADR-021](../docs/adr/ADR-021-multi-lab-historical-evidence.md).

### E08.3b — Multi-lab historical dashboard and exports

Open **Evidence → Multi-lab history** to browse saved runs across Labs 01 and 05–10, including validated CLI pairs. Filter by lab and outcome, apply filters, use next/previous for 20-entry pages, or look up an exact lab and 32-character lowercase hexadecimal run ID if the list is unavailable. Counts by lab are independent of outcome and cursor filters. A pending count means completion is unconfirmed; invalid means the report or required pair could not be validated. A 503 is unavailable, not an empty archive. No raw sidecars are displayed.

Expand a run to revalidate its exact detail. Check the outcome and assertion table, scope (legacy HTTP report or native pair), recorded mode and guided flag, UTC time, manifest match and recorded digest. Native evidence must match the current manifest; stale pairs are invalid, not converted to passes. Mode is recorded metadata, not attested provenance. Matching HTTP statuses may coexist with a failed native assertion if an independent effect or audit check fails. Choose **Open exact trace audit** on Lab 08 to independently validate its exact audit in Trace Explorer. Choose **Download JSON** or **Download Markdown** to revalidate the same composite identity and download its sanitized projection.

API: GET `/api/v1/evidence/multi-lab/{lab_id}/{run_id}/export?format=json` or `format=markdown`. Filename includes lab and run identity. JSON includes the scope, recorded mode, guided flag and nested sanitized evidence; Markdown includes the same context and assertion results. No raw observations, project IDs, or diagnostic strings.

Use **Lab 01 archive & pins** for existing Lab 01 date filters, original exports, relationship diagrams and pins. The Settings retention policy and legacy Controls scorecard apply only to Lab 01; E08.3c completed the retention review, with native mutation deferred behind safety gates ([ADR-022](../docs/adr/ADR-022-native-evidence-retention-boundary.md)). E08.4 adds the independent multi-lab coverage view below. See [ADR-021](../docs/adr/ADR-021-multi-lab-historical-evidence.md#e083b--historical-dashboard-and-export).


### E08.3c — Retention scope and identity review

**Settings → Lab 01 evidence retention** explicitly limits policy, storage
totals, pins, manual cleanup and post-Lab 01 automatic cleanup to the legacy
archive. Native Labs 05–10 retain both report and observation files; neither
component participates in legacy cleanup. The legacy Evidence and Controls
drilldowns request GET `/api/v1/evidence/{run_id}/detail`; a native latest run
with the same ID cannot replace that detail or affect its pin, export or
coverage. Multi-lab history retains its composite exact detail/export routes.

Native retention/pinning is a future opt-in feature, not a current Settings
option. [ADR-022](../docs/adr/ADR-022-native-evidence-retention-boundary.md)
documents why coordinated writers, committed bundles and recoverable
quarantine/migration must precede any destructive maintenance.


### E08.4 — Multi-lab control coverage

Open **Controls**. **All supported labs** is the default Evidence scope; select any supported lab or the original **Legacy Lab 01 scorecard**. The 71-control catalog remains visible in every scope. Seven current manifests map 127 distinct scenarios to 32 controls. Expand the evidence sources to inspect manifest pins and matching, mismatched, invalid and pending reports. Refresh after new runs. Search/filter controls, expand a row and open **View run evidence** on a latest attempt or a previous conclusive result. The saved assertion is revalidated against its original lab, run, manifest, mode and outcome, not replaced by the latest run. Equal HTTP statuses can still mean FAIL when native effect or audit checks fail. An unresolved evidence source or interrupted attempt blocks complete passing coverage; unmapped and unattempted controls remain untested. The scope is assertion evidence only, not production effectiveness or framework compliance.

API: GET `/api/v1/controls/multi-lab` (optional `lab_id=lab-05`, etc.); exact detail uses the existing composite historical endpoint. A failed bounded scan returns an error, not an empty or partial scorecard. See [ADR-023](../docs/adr/ADR-023-multi-lab-scoped-coverage.md).


### E08.5a–b1 — Evidence-aware MCP scenario walkthrough and facts

Run Lab 05, then open **Validated evidence → Scenario walkthrough and recorded evidence**. The same section is available under **Evidence → Multi-lab history** for a validated Lab 05 run and in its scoped **Controls** drilldowns (initial selection matches the assertion). Choose any of the eleven scenarios; step through the expected logical path, inspect nodes and resize the diagram using the shared topology controls. The checkpoint ordinal matches the terminal guided lab. A separate recorded assertion panel preserves exact lab/run ID, pinned manifest, run and assertion outcomes, actual HTTP and recorded reason.

**Recorded decision and effect facts** independently revalidates that exact saved pair and assertion. Expected versus actual decisions, response/effect verification and counter deltas for both approved and unregistered servers are displayed. A matching HTTP value can still have ERROR or FAIL; NOT_RUN has no actual status or numeric observation. Missing, stale or inconsistent facts are explicitly unavailable, not replaced by another run or zero counters. Refresh facts or refresh the entire run evidence.

This is an authored walkthrough, not a recorded packet trace, observed node overlay or dashboard-operated terminal guide. All six native labs (05–10) now have authored walkthroughs; legacy Lab 01 retains its separate evidence view. API: GET `/api/v1/evidence/multi-lab/lab-05/{run_id}/scenario-facts/{scenario_id}`. See [ADR-024](../docs/adr/ADR-024-evidence-aware-lab-visualization.md) and [ADR-025](../docs/adr/ADR-025-native-scenario-fact-projection.md).


### E08.5b2 — Exact human approval walkthrough and facts

Run Lab 06 and expand **Scenario walkthrough and recorded evidence** in Autopilot, exact multi-lab historical detail, or a scoped Controls assertion. Choose any of sixteen checkpoints; the expected graph distinguishes original agent, different agent, reviewer, approval gateway, in-process proposal state and independently protected record. Alternate actor handoffs represent runner checkpoint progression, not recorded traffic. The terminal guide remains manual.

The recorded fact panel shows scripted fixture reviewer versus guided terminal review mode, expected/actual decision, response/effect verification, reviewer preview check and reference presence only. No approval identifier, digest or reviewer principal is displayed. Each snapshot shows expected / observed initial state, immediately before the selected action (including setup) and after it. Replay and stale preview should show one setup write with zero additional writes; a matching HTTP status may still have FAIL on independent effects. Missing/declined/unexecuted observations return null facts, not zero counters. Approval reference presence does not prove validity or current proposal state. API: GET `/api/v1/evidence/multi-lab/lab-06/{run_id}/scenario-facts/{scenario_id}`. See [ADR-026](../docs/adr/ADR-026-exact-approval-visualization.md).


### Context trust and provenance walkthrough

Run Lab 07 and expand **Scenario walkthrough and recorded evidence** in Autopilot, exact history or Controls. All 22 authored paths distinguish source admission, task and turn, deferred lineage, protected action and recovery. The exact recorded mode (automated or guided) and bounded metadata (source, origin, turn, untrusted label, parent presence) are separate from expected path and initial/final effect snapshots. No raw identifiers, context contents, marker or traces; no real LLM evaluation. API: GET `/api/v1/evidence/multi-lab/lab-07/{run_id}/scenario-facts/{scenario_id}`.


### Lab 08 correlated telemetry walkthrough

Run Lab 08 and expand **Scenario walkthrough and recorded evidence** in Autopilot, exact Multi-lab history or Controls. Select any of eight authored paths. The exact read-only fact panel compares expected and actual decisions, independent state, trace state, expected/actual missing span names, received/full-plan counts and exporter/receiver counters. A complete denial can have no tool call; an incomplete trace may have a verified read. The logical delivery checkpoint is illustrative and does not show exporter chronology. **Inspect exact scenario in Trace Explorer** reopens the exact run and scenario for actual span IDs, parents, timing, events and semantic audit. Native/mirror and guided metadata are displayed; mirror acknowledgement is not Collector debug verification. See [ADR-028](../docs/adr/ADR-028-correlated-telemetry-visualization.md).


### Lab 09 emergency containment walkthrough

In Autopilot, exact Multi-lab history or Controls, expand **Scenario walkthrough and recorded evidence** and select any of 23 checkpoints. Observe separate responder/reviewer and gateway A/B expected paths for suspension, revocation, expiry, blocked issuance, fail-closed authority outage and constrained restoration. The exact facts panel compares prior/final cumulative state, expected/received audit events and correlation/verification checks. Only verified transition/denial pairs display local elapsed-time upper bounds; no credentials, trace IDs, raw time or runtime reachability inference. Guided and automated modes are recorded; this is not a production kill-switch interface or distributed SLA. See [ADR-029](../docs/adr/ADR-029-emergency-containment-visualization.md).


### Lab 10 retirement and successor walkthrough

In Autopilot, exact Multi-lab history or Controls, expand **Scenario walkthrough and recorded evidence** and select any of 42 checkpoints. Compare original retirement, still-valid residual primary/deferred grants, orphaned job/record, accountable dispositions, exact successor review and distinct activation. The facts panel compares prior/final cumulative state and independently returned inventory, including per-grant status, orphan flags, review revisions, read/dispatch counters and expected/received audit correlation. No raw IDs or credentials; no physical deletion, actual human approval, distributed timing or production control-effectiveness inference. See [ADR-030](../docs/adr/ADR-030-agent-retirement-visualization.md).
