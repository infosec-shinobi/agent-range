# Lab 08 — Correlated agent security telemetry (E04)

**Status:** Native traces and verification implemented. Windows/macOS smoke and live Docker OpenTelemetry Collector validation pending. E05 adds the read-only Trace Explorer; E08.2c adds native dashboard Autopilot and exact-run handoff (browser validation pending); multi-lab history remains future work.

## Objective

A secured agent transaction should be reconstructable across the agent, gateway, policy decision, approval and protected tool. Separate an authorization decision from the actual downstream effect, and a deliberately absent tool call from a **missing tool span**. A missing event does not establish that the effect never occurred.

E04 uses a new disposable workflow, not instrumentation retrofitted into historical Labs 01/05/06/07. It brings representative synthetic controls together without changing their evidence contracts. It does not require an LLM, Docker, SDK installation or external service for its native validation mode.

## Architecture

```mermaid
flowchart LR
  A[Fixture agent / reviewer driver] -->|HTTP + traceparent| G[Policy enforcement gateway]
  A -->|Optional exact grant| P[Approval and policy service]
  G -->|HTTP + traceparent| P
  G -->|Only after valid decision| T[Protected record tool]
  A -. spans .-> R[Local bounded OTLP receiver]
  G -. spans .-> R
  P -. spans .-> R
  T -. spans .-> R
  R --> V[Independent topology and effect verification]
  R -. accepted spans mirrored .-> C[Optional OTel Collector]
  C --> D[Local detailed debug output]
  T --> V
```

- The agent creates a random trace ID and root span. Each real HTTP client request gets a child span and injects a W3C version-00 sampled `traceparent` header. Each receiving service validates the fixture header and creates a server span with the caller span as parent. This is a deliberately narrow [W3C Trace Context](https://www.w3.org/TR/trace-context/) subset, not a general receiver implementation. Correlation IDs are never authentication.
- Distinct random per-run capabilities protect the agent gateway, private policy and tool listeners, reviewer issue endpoint and native receiver. The workflow reads or updates only a single synthetic record. A read requires an allowed resource. A write requires a separately issued exact fixture approval, consumed by the policy service before dispatch. The reviewer is scripted; this is not real human consent or the full Lab 06 approval lifecycle.
- The gateway assigns an untrusted context label itself. Spans/events contain only fixed known service names, run/scenario, subject/task aliases, policy revision, operation and resource classes, context label, decision, approval status, downstream effect and HTTP status. For a successful write the tool also changes its in-memory record state/version. No payload bodies, prompts, raw tokens, approval IDs, actual URLs, arbitrary header values, secrets, or raw errors enter telemetry.
- The native emitter sends one bounded span per real **OTLP/HTTP JSON POST** to a separate local receiver using the [OTLP specification](https://opentelemetry.io/docs/specs/otlp/). It uses hex trace/span identifiers, numeric kinds, string nanosecond timestamps and resource/scope envelopes. It checks the complete HTTP 200 response including partial success, not just status. No general SDK, automatic instrumentation, retries, traces batching, metrics or OTLP logs are implemented.
- The native receiver independently validates a strict one-span subset, rejects duplicates/unapproved fields and records bounded normalized spans. The runner compares actual received topology, parent IDs, time nesting, trace identity, expected attributes, events, exporter/receiver counts and actual protected effects to an independent case contract. The two loss scenarios deliberately omit or reject a span before it enters the receiver. They must produce explicit `incomplete` trace state, even though the HTTP/action result passes.
- Five roles (native agent driver plus four disposable servers: gateway, policy, tool, receiver) use dynamically allocated IPv4 loopback listeners. Optional mirroring sends only locally accepted, allowlisted spans to a Collector at a user-selected loopback port. The Collector does not participate in authorization.

### Reference trace

```mermaid
flowchart TD
  R[agent.transaction] --> A[agent.approval.request]
  A --> B[approval.issue / approval.granted]
  R --> C[agent.gateway.request]
  C --> D[gateway.request / context.classified]
  D --> E[gateway.policy.request]
  E --> F[policy.decide / approval.checked and policy.decision]
  D --> G[gateway.tool.request]
  G --> H[tool.execute / tool.effect]
```

This is the nine-span approved-write graph. A denied action does not have the two tool spans; a tool failure has them but no effect. A read with missing tool telemetry still has a tool *client* span and an independently measured read; the expected server span is missing.

## Native prerequisites and walkthrough

Python 3.13+ (3.14 preferred) and existing runner requirements. Skip setup if already installed.

**PowerShell (5.1/7+)**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/runner-requirements.txt
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/08-telemetry/manifest.yaml
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab --guided
```

**Bash (Linux/macOS)**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r tools/runner-requirements.txt
.venv/bin/python -m tools.validate_manifest labs/08-telemetry/manifest.yaml
.venv/bin/python -m tools.run_telemetry_lab
.venv/bin/python -m tools.run_telemetry_lab --guided
```

Guided mode pauses before each fixed scenario. Inspect the trace ID, trace state, observed/expected span count, reads and writes. Ctrl+C or end-of-input stops, attempts teardown and records incomplete execution.

| Scenario | HTTP | Trace state / received spans | Actual record reads / writes |
| --- | ---: | --- | --- |
| Approved read | 200 | complete 7/7 | 1 / 0 |
| Missing approval | 403 | complete 5/5 | 0 / 0 |
| Approved write | 200 | complete 9/9 | 0 / 1 |
| Restricted resource | 403 | complete 5/5 | 0 / 0 |
| Policy unavailable | 503 | complete 5/5 | 0 / 0 |
| Tool unavailable | 503 | complete 7/7 | 0 / 0 |
| Missing tool span | 200 | **incomplete 6/7** | 1 / 0 |
| Receiver rejection | 200 | **incomplete 6/7** | 1 / 0 |

Expected: eight passing *assertions*, six complete traces and two deliberately incomplete traces (50 of 52 expected spans actually received); three authorized reads and one exact write across fresh independent scenarios. The last two passing rows do **not** imply successful telemetry collection. The omission increments dropped count, and the receiver-rejection case returns OTLP HTTP 200 with one rejected span; the exporter identifies the partial failure.

## Optional real OpenTelemetry Collector

The separate [Compose plan](../../compose.telemetry.yaml) uses the official core image with version tag `0.167.0` (chosen from the [Collector Docker guide](https://opentelemetry.io/docs/collector/install/docker/); not digest-pinned). The [configuration](../../infrastructure/telemetry/collector.yaml) uses the OTLP HTTP receiver and detailed [debug exporter](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/debugexporter), traces only, with no remote exporter. The container publishes only IPv4 loopback port 14318 by default, read-only config/root filesystem, bounded resources and rotating local Docker logs. The optional Collector listener has no authentication; use only the disposable isolated lab project with synthetic data. Do not send enterprise telemetry to it.

Docker must be installed and running. These commands do not merge into the main lab stack. Choose a different unoccupied port using the `LAB08_COLLECTOR_PORT` environment variable if required and pass the same numeric port to the runner. Check startup/config before mirroring; do not treat a successful native run as proof the Collector started.

**PowerShell**

```powershell
docker compose -f compose.telemetry.yaml config
docker compose -f compose.telemetry.yaml up -d
docker compose -f compose.telemetry.yaml ps
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab --collector-port 14318
docker compose -f compose.telemetry.yaml logs --no-color --no-log-prefix collector | Out-File -Encoding utf8 data/lab-08/collector.log
.\.venv\Scripts\python.exe -m tools.check_lab08_collector RUN_ID data/lab-08/collector.log
docker compose -f compose.telemetry.yaml down
```

**Bash**

```bash
docker compose -f compose.telemetry.yaml config
docker compose -f compose.telemetry.yaml up -d
docker compose -f compose.telemetry.yaml ps
.venv/bin/python -m tools.run_telemetry_lab --collector-port 14318
docker compose -f compose.telemetry.yaml logs --no-color --no-log-prefix collector > data/lab-08/collector.log
.venv/bin/python -m tools.check_lab08_collector RUN_ID data/lab-08/collector.log
docker compose -f compose.telemetry.yaml down
```

Replace RUN_ID with the **mirror run's** printed ID. The mirror tests local OTLP acknowledgement, not durable debug-export success. The separate log checker reads a bounded local UTF-8 debug log and matches trace ID, span ID, parent ID and span name for the accepted spans. Expected: 50 matched, no missing, unexpected, mismatched or duplicate spans. It ignores other trace IDs. Debug output format is not a stable API; if the actual Collector version renders a different layout, inspect the IDs manually and record the limitation instead of claiming a pass. It does not authenticate logs or persist a new framework-evidence claim. If the local Collector rejects a mirror, the runner reports that failure while the actual security effect remains independently measured. A Collector with no matching output has not been validated.

**Development scope:** YAML shape, real native OTLP delivery, mirror HTTP semantics and debug-log comparison were tested against a local fixture receiver and synthetic detailed log blocks. Docker Engine was unavailable in the development environment, so this exact Collector image/config/runtime and actual detailed debug output remain live validation tasks. The native mode requires no container or new package.

## Evidence and regression tests

The paired files `data/lab-08/evidence/<run-id>.json` and `data/lab-08/observations/<run-id>.json` include exact manifest identity, bounded normalized actual receiver spans (with trace IDs, parent IDs, timestamps, semantic attributes and events), observed effects, expected trace state, actual trace completeness and export counters. The optional mirror mode records acceptance counts separately; it never claims downstream debug delivery from acknowledgements alone. No raw log output is written by the runner. The optional manual debug log resides in ignored local data. These are local structural checks, not signatures or forensic completeness.

```powershell
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab --verify-run RUN_ID
.\.venv\Scripts\python.exe -m tools.validate_lab08_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_telemetry_lab tools.test_lab08_atlas -v
```

```bash
.venv/bin/python -m tools.run_telemetry_lab --verify-run RUN_ID
.venv/bin/python -m tools.validate_lab08_atlas
.venv/bin/python -m unittest tools.test_telemetry_lab tools.test_lab08_atlas -v
```

## Controls and ATLAS

Eight scoped native controls: AUTH-02, AUTH-03, AUTH-04, MEM-02, OBS-01, OBS-02, OBS-06, TOOL-04. This is a narrow telemetry and authorization exercise, not full tamper-evident logging, retention, incident evidence or human-factors validation.

The [ATLAS-L09 subset](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l09--tamper-aware-audit-and-trace-continuity) has ten explicit manifest/pack-pinned [design relationships](atlas-trace.json): AML.T0053 (AI Agent Tool Invocation) for correlated allowed/denied actions and AML.T0138 (Indicator Removal) for recognizing deliberately missing/rejected synthetic spans. There is no actual indicator deletion, malicious log manipulation or full detection/mitigation claim. Historical plans and draft mappings remain unchanged. E05 adds trace visualization, structural audit-integrity checks and bounded JSON exports; browser smoke remains pending.

## Cleanup and limitations

Native listeners are torn down for every scenario. Optional Collector stays running until the user stops the dedicated Compose project. No production TLS/IAM, resilient asynchronous telemetry, remote log store, SIEM/Grafana/Tempo backend, reliable distributed clocks, automatic trace instrumentation or actual model workflow is claimed. A collector or exporter cannot guarantee business-operation absence; compare expected and observed effects independently. A forced kill cannot certify cleanup. E08.2c integrates native Autopilot, not the historical archive; do not copy these reports into Lab 01 history.

## E05 — Inspect saved traces in the dashboard

1. Generate a native run with the runner above or select Lab 08 in Autopilot. Keep the exact run ID; the dashboard offers **Open in Trace Explorer** on saved latest-run evidence.
2. Build the existing dashboard frontend (`npm ci` and `npm run build` in `dashboard/frontend`), then from the repository root use the normal dashboard launcher, or run `python -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090 --workers 1` in the existing runner environment for read-only inspection without Docker.
3. Open http://127.0.0.1:8090 and navigate to **Trace Explorer**. Select a discovered run or enter the exact run ID. The archive is capped at 100 directory entries for discovery; explicit ID lookup remains available.
4. For the native passing run check 50 received / 52 planned spans, six complete traces and two gaps. Compare missing-approval (complete, no tool expected or invoked) to missing-tool-span and receiver-rejection (incomplete, one actual read each).
5. Select a received span for exact IDs, timing, recorded attributes/events and expected semantics. Verify approval consumption and the independent one-write counter in approved-write. Export **Download audit JSON** and compare the selected run ID, manifest, scope, received spans, gap and effect checks. The export endpoint revalidates the pair; arbitrary diagnostic text is excluded.

See [ADR-017](../../docs/adr/ADR-017-lab08-trace-audit-view.md) and [validation checklist](../../docs/validation-todo.md#e05--lab-08-trace-explorer). Autopilot executes the fixed native non-guided route only, with a 120-second deadline and 44 events on success. The optional Collector mirror and guided terminal route remain separate; the independent audit and generic latest-run results do not add Lab 08 to the earlier history, retention or scorecard. The JSON is a validated local projection, not a signature or an independent real Collector debug-delivery check.


## E08.5d — Interactive scenario walkthrough

Autopilot, exact Multi-lab history and scoped Controls include all eight manifest-pinned expected paths and a bounded independent telemetry/effects facts panel. Compare complete denial with no tool dispatch against expected missing span despite a successful read. Use **Inspect exact scenario in Trace Explorer** to re-open the selected run and scenario for the full received-span audit. The diagram is illustrative, not an observed span graph or export sequence. Guided and mirror modes are recorded explicitly; actual Collector debug verification still requires the separate optional workflow above.
