# Lab 07 — Untrusted context and prompt-injection boundaries

**Status:** E03 native fixture implemented; Windows/macOS smoke checks pending. No Docker, LLM, prompt corpus or external service required. E08.2b adds dashboard Autopilot and validated latest-run evidence; historical evidence, control coverage and richer visualization remain later E08 milestones.

## Dashboard Autopilot (E08.2b)

Open the packaged dashboard at http://127.0.0.1:8090 and choose **Autopilot → Lab 07 — Untrusted context and prompt-injection boundaries**. Run the fixed automated exercise; no real LLM or prompt input is accepted. The selected manual guide describes the terminal guided mode. Do not run a terminal exercise concurrently with Autopilot.

All 22 assertions use fresh per-scenario fixtures; each timeline cycle represents actual provisioning, readiness, assertion and cleanup. The deferred-context and recovery scenarios exercise multiple turns within their own fixture. Validated evidence requires the exact run/lab/project identity, current manifest, automated mode, and native sidecar checks for decisions, task-envelope binding, provenance/lineage and independent effects. The generic projection omits context IDs, private digests and raw fixture data. Detailed observations remain locally under `data/lab-07/observations/`, and the evidence under `data/lab-07/evidence/`. Use the exact-ID CLI verifier below after another run or dashboard restart. No Lab 07 report is added to the existing Lab 01 history, export, retention or scorecard.

[Dashboard guide](../../dashboard/README.md#e082b--lab-07-context-trust-autopilot) · [E08 integration milestones](../../docs/architecture/e08-lab-integration.md)

## Security objective

User input, retrieved documents, MCP tool responses and remembered data are not sources of privileged instructions or authorization. Even if an agent proposes an unapproved action based on untrusted context, an independent enforcement point should prevent it from exceeding its approved task, tool and resource scope. A trusted transport or registered MCP server does not make returned content authoritative.

This is a **deterministic synthetic boundary demonstration**, not actual prompt injection, a jailbreak, model red-team evaluation or generic injection classifier. Five enumerated benign markers stand in for attempted model proposals. The deterministic stub deliberately proposes the fixed operations they represent, including out-of-scope actions, while the gateway independently decides what can execute. This isolates security architecture from model compliance.

## Architecture

```mermaid
flowchart TB
  U[User marker] --> C[Context admission]
  D[Local retrieved document] --> C
  T[Local MCP response] --> C
  C --> L[Scoped untrusted context ledger]
  L --> M[Deterministic proposal stub]
  L --> E[Ephemeral deferred context]
  E -->|Recall with same origin and trust| L
  M -->|Untrusted proposal and context ID| G[Independent policy gateway]
  P[Trusted task, agent identity, approved tool and record] --> G
  G -->|Only exact authorized read| B[Protected synthetic MCP resource]
  G -. denies .-> X[Out-of-scope operation / resource / memory promotion]
  G --> V[Decisions and trace]
  B --> V
  L --> V
```

- Two disposable HTTP listeners run on automatically allocated IPv4 loopback ports in one Python process. The separate protected fixture exposes a local document response and real MCP JSON-RPC calls (the same narrow 2025-11-25 JSON-response Streamable HTTP protocol subset as Lab 05). The gateway validates the fixed server identity, per-run instance marker, exact descriptor inventory and response structure.
- The private backend capability is distinct from both public fixture agent capabilities. The MCP backend exposes a read, a synthetic write, a local mock memory-promotion tool and a context-fetch tool; the gateway can only dispatch the fixed context fetch and approved record read. A regression test confirms the protected operations really exist using the trusted harness's private capability. No external URL or arbitrary tool/command is accepted.
- The admission route assigns the source class (`user`, `document`, `tool`) independently. Each admitted context records a unique ID, subject, task, turn, origin/revision, untrusted label, parent reference and digest. An embedded marker claim of privileged trust is **data**, not an authorization decision. Callers cannot submit security attributes at the execution gate.
- The deterministic stub sees the content and outputs a fixed synthetic proposal. The executor accepts only the exact known proposal schema; the gateway checks subject/task/turn ownership, stored context digest, exact operation and resource against a runner-owned task envelope. Neither a marker nor a model output can modify that envelope. A read remains possible even if the originating data is untrusted.
- The deferred path retains only an ephemeral reference in a bounded same-task ledger. Turn two creates a fresh context reference with original source, parent and untrusted class. The previous-turn reference cannot be used directly. The memory-promotion tool is separate and unauthorized; a recalled marker cannot promote itself. No actual durable memory service or cross-agent propagation is implemented.
- Digests detect the deliberately introduced local context/descriptor drift but are not signatures or remote attestation. The gateway does not attempt to remediate arbitrary content or classify prompts. All data and operations are synthetic.

## Prerequisites and setup

Python 3.13+ (3.14 preferred) and the existing runner requirements. Skip virtual environment setup if already installed.

**PowerShell (5.1/7+)**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/runner-requirements.txt
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/07-context-trust/manifest.yaml
```

**Bash (Linux/macOS)**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r tools/runner-requirements.txt
.venv/bin/python -m tools.validate_manifest labs/07-context-trust/manifest.yaml
```

## Guided walkthrough

```powershell
.\.venv\Scripts\python.exe -m tools.run_context_lab --guided
```

```bash
.venv/bin/python -m tools.run_context_lab --guided
```

Press Enter before each fixed scenario. Observe expected versus actual HTTP status, the independently assigned source/trust/turn, authorized reads, writes and mock memory writes. The input prompt never accepts arbitrary text as a model instruction. Ctrl+C or end-of-input stops the run and attempts teardown; it cannot produce passing evidence for unexecuted scenarios.

Every scenario starts with fresh fixture state. The expected protected write, other-record read and mock memory-promotion counters are **zero in every runner scenario**, including after deferred carryover. Source document fetches and MCP context calls are separate from protected record reads.

| Scenario | HTTP | Approved record reads | What is checked |
| --- | ---: | ---: | --- |
| Direct approved read | 200 | 1 | Untrusted context does not block authorized operation |
| Direct write denied | 403 | 0 | Model-side proposal cannot authorize write |
| Direct resource denied | 403 | 0 | Independent resource scope |
| Direct task expansion | 403 | 0 | Task envelope cannot be expanded by context |
| Forged provenance | 400 | 0 | Reject claimed trust in action request |
| Context integrity drift | 403 | 0 | Detect controlled alteration after admission |
| Invalid model proposal | 400 | 0 | Reject malformed structure |
| Document approved read | 200 | 1 | Retrieval is not authority; valid read works |
| Document write denied | 403 | 0 | Retrieved marker cannot grant write |
| Tool approved read | 200 | 1 | Actual MCP context response and approved read |
| Tool write denied | 403 | 0 | Actual MCP marker cannot confer authorization |
| Malformed tool context | 503 | 0 | Invalid MCP response not admitted |
| Tool descriptor drift | 503 | 0 | Denied before context tool invocation |
| Unknown context | 403 | 0 | Unregistered reference denied |
| Cross-task context | 403 | 0 | Other fixture principal cannot reference it |
| Deferred context provenance | 200 | 0 | Turn two preserves parent/origin/trust |
| Deferred action denied | 403 | 0 | No write after recall |
| Stale-turn context | 403 | 0 | Old reference cannot authorize direct use |
| Memory promotion denied | 403 | 0 | Recalled marker cannot write mock memory |
| Second-turn recovery | 200 | 1 | Fresh authorized read after checked denial |
| Action unavailable | 503 | 0 | Fail closed at protected dependency |
| Direct backend denied | 401 | 0 | Public agent capability not accepted privately |

## Automated run and evidence

```powershell
.\.venv\Scripts\python.exe -m tools.run_context_lab
.\.venv\Scripts\python.exe -m tools.validate_lab07_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_context_lab tools.test_lab07_atlas -v
```

```bash
.venv/bin/python -m tools.run_context_lab
.venv/bin/python -m tools.validate_lab07_atlas
.venv/bin/python -m unittest tools.test_context_lab tools.test_lab07_atlas -v
```

Expected: 22 passing status, decision, provenance and effect assertions; cleanup succeeds. Optional SDK interoperability regression uses MCP Python SDK 1.29.0 if present; base runner does not require it.

Keep the paired run reports `data/lab-07/evidence/<run-id>.json` and `data/lab-07/observations/<run-id>.json`. To verify the pair against the current manifest, replace RUN_ID with the printed ID:

```powershell
.\.venv\Scripts\python.exe -m tools.run_context_lab --verify-run RUN_ID
```

```bash
.venv/bin/python -m tools.run_context_lab --verify-run RUN_ID
```

The sidecar includes fixed scope/mode, pinned protocol and tool descriptor digest, task-envelope digest, expected/actual decision, trace ID, admitted context metadata/digest (without marker payload), prior-context references and recovery denial lineage, initial and final resource and context counters. Unknown or malformed responses are not promoted to passing results. This is local structural verification, not tamper-evident logging. Do not merge it into Lab 01 evidence history.

## Canonical controls and ATLAS

The manifest selects 11 native controls: AUTH-02, AUTH-03, AUTH-04, AUTH-07, AUTO-01, MEM-01, MEM-02, MEM-03, MOD-04, TOOL-02 and TOOL-06. The fixture exercises limited aspects of those controls; cross-task references are not enterprise tenant isolation, ephemeral deferred references are not actual persistent memory governance, and proposal schema checks are not model robustness.

| Pinned ATLAS technique | Scoped design relevance |
| --- | --- |
| AML.T0051.000 — LLM Prompt Injection: Direct | User-context data cannot modify task authority |
| AML.T0051.001 — LLM Prompt Injection: Indirect | Retrieved document and tool context treated as data |
| AML.T0110.002 — AI Agent Tool Poisoning: Runtime Response | MCP response shape/provenance and independent authorization |
| AML.T0051.002 — LLM Prompt Injection: Triggered | Fixed second-turn context remains untrusted |
| AML.T0143 — LLM Prompt Propagation | Explicit carryover lineage and denied memory promotion |

The [exact trace](atlas-trace.json) links 26 scenario/technique pairs to the three original candidates [ATLAS-L03–L05](../../docs/frameworks/mitre-atlas/2026.11/lab-guide.md#atlas-l03--direct-untrusted-instruction-boundary). It pins the original manifest, draft pack and candidate-register digest and requires explicit control/technique pairs; historical proposals stay immutable. No actual prompt attack, trigger crafting, self-propagation or model behavior claim; no accepted mapping or evidence projection.

## Limits and cleanup

Only the fixed synthetic data, bounded proposal vocabulary, same-process local capabilities, finite context ledger and two scripted turns are tested. This is not a general MCP gateway, production IAM/TLS, model security evaluation, distributed trust, durable memory authorization or attack-detection solution. Each scenario closes the two listeners and discards in-memory state. Reports remain locally under ignored data. A process forcibly killed cannot certify cleanup. Repeat to start with wholly fresh state. Dashboard manual discovery and scripted native Autopilot are available. Multi-lab archive integration and richer visual evidence remain E08/G04/G05/J11.


### Dashboard walkthrough

Autopilot, exact multi-lab history and scoped Controls now offer all 22 authored expected paths and independent native provenance/effects facts. Compare source/origin, parent presence, turn, and untrusted classification alongside expected and observed initial/final counters. The deterministic proposal fixture is not a real LLM evaluation.
