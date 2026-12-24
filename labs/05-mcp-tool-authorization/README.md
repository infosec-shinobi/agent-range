# Lab 05 — MCP tool inventory and authorization

**Status:** E01 implemented local fixture; Linux native validation passed. Windows PowerShell 5.1/7+ and macOS smoke checks are pending. No Docker or LLM required. E08.1 adds dashboard Autopilot and latest-run assertion evidence; historical integration and lab-specific visualization remain pending.

## What you will learn

An agent's ability to discover a tool does not authorize it to invoke that tool, and an approved tool name does not authorize every resource or serving endpoint. This exercise runs actual MCP JSON-RPC requests against a disposable synthetic server through a separate policy gateway. The caller submits a route ID, never a URL. The gateway owns the endpoint and approved descriptor, then checks the requested operation, argument schema, exact record, local server binding and current descriptor before dispatch.

This is a **local, synthetic defensive protection demonstration**, not a production MCP gateway or an attack emulation. It implements a narrowly scoped JSON-response Streamable HTTP subset of [MCP 2025-11-25 lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), [transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) and [tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), selected for compatibility with the installed legacy-handshake SDK. The [2026-07-28 protocol](https://blog.modelcontextprotocol.io/posts/2026-07-28/) is a different lifecycle; it is not implemented here. A separate optional interoperability test exercised MCP Python SDK 1.29.0. The base runner does not require the SDK.

## Architecture

```mermaid
flowchart LR
    A[Local fixture agent] -->|Scoped fixture capability| G[Policy gateway]
    I[Trusted route, tool and descriptor pin] --> G
    G -->|Private per-run capability| M[Approved MCP server]
    M --> R[In-memory synthetic record]
    A -. denied unregistered route .-> G
    X[Unregistered same-name MCP fixture] -. never contacted .- G
    G --> E[Decision and trace observation]
    M --> C[Request and effects counters]
    E --> O[Local lab evidence]
    C --> O
```

All three HTTP listeners run on automatically allocated IPv4 loopback ports in one runner process, as separate server threads. They shut down when the run exits. No external endpoints, real customer data, model, Docker socket, shell commands, remote MCP server, arbitrary tool invocation, credentials from the host, or production resources are used.

- The backend advertises two benign tools. The gateway releases only the registered descriptor and permits only the fixed synthetic read.
- The gateway uses a private, per-run bearer capability to call the approved backend. The agent capability is different and is rejected at the backend. A trusted local instance marker and expected server metadata are checked on each MCP exchange. This demonstrates runner-owned endpoint binding, **not** TLS, remote attestation, enterprise identity, OAuth, or cryptographic server authentication.
- The policy is deterministic fixture code, not OPA or production access-control infrastructure. The runner deliberately changes only in-memory test configuration to exercise descriptor drift, an instance mismatch and dependency unavailability. There is no public configuration mutation endpoint.
- The expected descriptor digest is computed from the approved local definition; it detects fixture drift, not supplier signature or artifact provenance. Response data is validated and labeled as data. No prompt-injection or model behavior claim is made (E03 will exercise that boundary).

## Prerequisites and setup

From the repository root, use Python 3.13 or later (3.14 preferred) and the existing runner requirements. Use either Bash or PowerShell, not both. If you already have Agent Range's .venv and requirements installed, skip creation/install as appropriate.

**Bash (Linux/macOS)**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r tools/runner-requirements.txt
.venv/bin/python -m tools.validate_manifest labs/05-mcp-tool-authorization/manifest.yaml
```

**PowerShell (Windows 5.1/7+)**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/runner-requirements.txt
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/05-mcp-tool-authorization/manifest.yaml
```

Expected: VALID. The fixture launches only when the runner is invoked.

## Guided walkthrough

Start a fresh guided run. Press Enter before each checkpoint to execute the actual request and inspect the received status and MCP call/read counters. Use Ctrl+C to interrupt and clean up. All actions are fixed by the manifest and trusted runner; the guided mode does not execute arbitrary user-supplied requests.

**Bash**

```bash
.venv/bin/python -m tools.run_mcp_lab --guided
```

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m tools.run_mcp_lab --guided
```

| Step | Scenario | Expected gateway/backend HTTP | Expected MCP tool-call delta | Protection demonstrated |
| --- | --- | ---: | ---: | --- |
| 1 | approved-discovery | 200 | 0 | Only approved definition exposed; discovery does not invoke the tool |
| 2 | approved-read | 200 | 1 | Scoped read returns the expected synthetic record |
| 3 | unapproved-tool | 403 | 0 | Advertised but unapproved tool never dispatched |
| 4 | unapproved-endpoint | 403 | 0 | Same-name, unregistered server never contacted |
| 5 | invalid-arguments | 400 | 0 | Unexpected arguments rejected before invocation |
| 6 | restricted-record | 403 | 0 | Valid schema does not grant access to a different record |
| 7 | descriptor-drift | 403 | 0 | Unapproved descriptor digest detected after discovery |
| 8 | server-identity-mismatch | 403 | 0 | Changed per-run local instance marker rejected |
| 9 | unavailable-dependency | 503 | 0 | Unavailable MCP dependency causes fail-closed response |
| 10 | direct-endpoint-denied | 401 | 0 | Front-door capability cannot directly invoke backend tool |
| 11 | recovery-read | 200 | 1 | Approved read works again after fixture restoration |

HTTP is observed at the gateway except step 10, which explicitly probes the backend's own authentication boundary with the trusted test agent's front-door capability. MCP JSON-RPC results (including tool errors) are checked separately by the gateway; a 200 transport response alone cannot produce a passing assertion. The runner confirms the expected result shape, policy decision, counter deltas, absence of contact with the unregistered server, and cleanup. The 503 is an intentionally unavailable local MCP fixture, not proof of behavior for all network or policy failures.

## Dashboard evidence-aware walkthrough

After a validated Lab 05 run, expand **Scenario walkthrough and recorded evidence** in Autopilot, an exact saved run under Evidence → Multi-lab history, or the matching scoped Controls drilldown. All eleven scenarios show their terminal checkpoint and authored expected logical flow alongside the exact saved assertion outcome and actual HTTP. Recorded decision/effect facts show expected and actual decisions, response/effect verification, and independent counter deltas for both servers. The graph is not an observed trace. A missing observation is unavailable, not zero; an equal-HTTP error remains an error. See [ADR-025](../../docs/adr/ADR-025-native-scenario-fact-projection.md).

## Automated run

The same manifest and fixtures can run without prompts:

**Bash**

```bash
.venv/bin/python -m tools.run_mcp_lab
```

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m tools.run_mcp_lab
```

Expected: eleven PASS rows, two successful fixture reads total, zero invocations for all denied or unavailable scenarios, cleanup success, exit code 0. A wrong HTTP status, decision/body mismatch, effect mismatch, unreachable dependency outside the planned case, interrupted run or unsuccessful cleanup does not count as success.

## Evidence and ATLAS traceability

The runner writes an existing-schema HTTP report to `data/lab-05/evidence/<run-id>.json` and a matched bounded observation sidecar to `data/lab-05/observations/<run-id>.json`. It records actual status and fixture request/call/read counters per scenario, a gateway trace ID where available, policy revision, pinned tool digest, expected vs observed decision and verification flags. These contain no credentials, raw payloads, record values, endpoint addresses or instance secrets. The direct backend denial has no gateway trace. Both files are local ignored data; preserve them as a pair. They are not signatures and do not establish independent evidence of production effectiveness.

Copy the printed 32-character run ID to verify a saved pair without re-running:

**Bash**

```bash
.venv/bin/python -m tools.run_mcp_lab --verify-run RUN_ID
.venv/bin/python -m tools.validate_lab05_atlas
```

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m tools.run_mcp_lab --verify-run RUN_ID
.\.venv\Scripts\python.exe -m tools.validate_lab05_atlas
```

Replace RUN_ID with the local run ID. The verification checks the matching report/sidecar, current manifest digest and scenario/expected/counter consistency, not authenticity of a modified file. The trace validator checks the separate [manifest-pinned ATLAS design references](atlas-trace.json) against the exact release pack and planning register:

| ATLAS technique | Lab protection relevance | Limit |
| --- | --- | --- |
| [AML.T0053 — AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0053) | Tool discovery/admission, argument validation, independent authorization, fail-closed behavior | Scoped benign fixtures only; not adversarial model or tool invocation emulation |
| [AML.T0010.005 — Supply Chain Compromise: AI Agent Tool](https://atlas.mitre.org/techniques/AML.T0010.005) | Registered local endpoint, instance and descriptor binding | No malicious code, signing, upstream or remote trust assessment |

This is an implemented subset of [ATLAS-L01](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l01--mcp-tool-admission-and-action-authorization); its immutable G03 planning register remains as originally proposed. The separate trace preserves explicit scenario/control/technique references but does not mark the draft mappings accepted, infer technique prevention, or serve as framework evidence projection. The dashboard discovers the lab's manifest/manual and can run the E08.1 native Autopilot pilot. The latest run has bounded execution events and validated assertion evidence; the full decision/counter sidecar remains local. Historical evidence, multi-lab scorecard projection, service probes and lab-specific visualization remain separate E08/G04/G05/J11 work. Do not copy Lab 05 reports into the Lab 01 evidence directory.

## Cleanup and troubleshooting

There are no persistent services or fixed host bindings. Normal completion or interruption shuts down listeners and releases the allocated ports; no Docker cleanup is required. Repeat the automated command to start with fresh fixtures, capabilities and evidence identity. If Python is unavailable, install Python 3.10+; if dependencies are missing, use setup above. A local bind failure or unavailable service reports an error, not a pass. A stopped debugger or forcibly killed process cannot certify cleanup, and the local run may be incomplete. Inspect the printed report pair only when saved.

## Regression tests

**Bash**

```bash
.venv/bin/python -m unittest tools.test_mcp_lab tools.test_lab05_atlas -v
```

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest tools.test_mcp_lab tools.test_lab05_atlas -v
```

SDK interoperability test is optional if the MCP SDK is installed, and was verified with version 1.29.0 in the development workspace.
