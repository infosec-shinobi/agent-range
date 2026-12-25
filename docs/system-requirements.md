# Agent Range system requirements

Choose the sizing tier for the labs you want to run. **No LLM, API key or GPU
is required for the core range.** The dashboard and native Labs 05–10 use
deterministic local security fixtures. Docker is required for Lab 01 and
container-based Free Lab experiments, not for those native fixtures.

The hardware figures below are **initial engineering estimates**, not measured
minimums or performance guarantees. RAM is total host/VM RAM (not per
container), CPU refers to available logical CPUs/vCPUs, and storage is free
SSD space. On Windows/macOS include operating system and Docker VM overhead.
Do not interpret these as provider/vendor-certified minimums.

| Deployment | Minimum planning target | Recommended / optimal for interactive use |
| --- | --- | --- |
| Native CLI labs 05–10 only | 2 CPU, 4 GB RAM, 5 GB SSD | 4 CPU, 8 GB RAM, 15 GB SSD |
| Dashboard + native labs (including building UI) | 2 CPU, 4 GB RAM, 10 GB SSD | 4 CPU, 8 GB RAM, 20 GB SSD |
| Dashboard + Lab 01 Docker (Keycloak, registry, OPA, tool gateway) | 4 CPU, 8 GB RAM, 20 GB SSD | 4–8 CPU, 16 GB RAM, 40 GB SSD |
| Extended isolated Free Lab, identity/secrets/telemetry experiments | 4 CPU, 16 GB RAM, 40 GB SSD | 8 CPU, 32 GB RAM, 80–100 GB SSD |
| Future optional model gateway + synthetic or remote model API | Start from Docker/Free Lab tier, reserve 2 CPU and 2–4 GB RAM extra | 8 CPU, 32 GB RAM, 80+ GB SSD; size again for provider dependencies |
| Future self-hosted model inference on same machine | Model-dependent; no universal minimum | Separate inference host or add enough RAM/VRAM for selected model and context |

For a single general-purpose Agent Range workstation, **4–8 CPU, 16 GB RAM
and 40 GB free SSD** is the recommended starting point. Choose **8 CPU, 32 GB
RAM and 80+ GB SSD** for multiple persistent Free Lab projects and optional
service experiments. Hardware estimates for future gateways are provisional
and exclude local inference. A remote commercial or self-hosted HTTPS model
does not require a GPU on the Agent Range machine. Local inference performance
depends on parameter count, quantization, context length, concurrency and
backend; weights and KV cache compete for RAM/VRAM and checkpoints consume
additional disk. A GPU is optional for CPU-capable inference but may be
necessary for acceptable speed with larger models. Follow the chosen model
server's own compatibility and resource requirements.

The optional H02.2 internal observation collector is configured with a 128 MiB memory ceiling, 0.5 CPU and 32 PIDs per collector; actual image disk use, startup and resource consumption remain unmeasured. Budget for one per registered environment when qualified; it does not add an LLM, GPU or external connectivity requirement. See the [collector acceptance guide](architecture/h02-internal-monitoring-delivery.md#reproducible-acceptance).

## Software and platform

**Runtime policy:** Python 3.12 and older are no longer supported. Use Python 3.13 minimum or 3.14 (preferred). The four Python-based container builds (including the opt-in H02.2 collector) target an immutable Python 3.14 base; actual Docker and cross-platform acceptance remain scoped separately. See [ADR-040](adr/ADR-040-python313-floor-python314-preferred.md).

| Component | Requirement / baseline |
| --- | --- |
| Operating system | Linux, Windows or macOS; see [platform validation](platform-validation.md) for actually tested combinations. Linux x86-64 and Windows host lanes have hosted results; check backlog for macOS and live Docker acceptance. ARM64 and other combinations need explicit image/runtime qualification. |
| Python | 3.13 minimum and 3.14 preferred; 3.13 cross-platform CI target, dedicated Linux 3.14 lane. Create a fresh virtual environment; use pinned dependencies, not system-wide installs. |
| Node.js / npm | Node 22 LTS or newer supported LTS for UI setup/build/testing (CI uses Node 24); npm and committed lockfile. Node is not needed to serve an already-built packaged UI. |
| Git | Required for checkout and updates. |
| Shell | Bash (Linux/macOS), Windows PowerShell 5.1 or PowerShell 7+. |
| Browser | Modern desktop browser for dashboard; CLI-only use needs no browser. |
| Docker (container profiles only) | Local Docker Engine or Docker Desktop with Compose v2 plugin and Linux containers. Engine 28+ is the documented initial baseline for published Free Lab adapters and required for the I05 experiment isolation contract. Do not use a remote Docker context for managed operations. Verify image architecture and actual Compose behavior. |
| Network | Initial source checkout, dependency install and image pulls require access to approved registries/mirrors; after setup, native labs work offline. Docker workflows need pre-existing images/build dependencies to run offline. Real model providers remain optional, with explicit consent, authorized route and restricted egress. |

See [dashboard setup](../dashboard/README.md#b07--packaged-host-startup) for
the full launcher prerequisites (including Docker CLI/Compose checks for
packaged setup). Native CLI runners and Python fixtures themselves do not
need Docker. Keep UI/API bindings local; do not expose the dashboard as a
multi-user public service or mount a Docker socket in an experiment.

### Preflight

From the repository root, check `python --version` and `git --version`.
For UI build check `node --version` and `npm --version`. With the pinned
host environment active, run `python -m pip check`, then follow the
[validation baseline](platform-validation.md) (`python -m tools.validate_workspace`).
For Docker profiles additionally check `docker info`, `docker compose version`
and the local context and available disk before deployment. Keep default
Lab 01 host ports 8000, 8001 and 8081 free; packaged UI 8090 and Vite 5173
are local bindings. Do not evict another project to make a port available.

Use the local Engine or Docker Desktop resource allocation controls to
leave headroom for the host OS and browser. Stop unused owned projects rather
than overcommitting memory; protect persistent volumes and evidence. Review
disk usage before retaining multiple runs and images.

### Measurement backlog

Qualify these planning targets on fresh pinned environments; record OS,
architecture, CPU, RAM, Docker VM settings, service profile, cold/warm startup
time, peak host/VM memory and CPU, free disk before/after image pulls/build and
run/storage growth. Confirm scenario outcomes and cleanup as well as successful
startup. Benchmark one profile at a time, then explicitly test concurrent
owned environments. See [validation to-do](validation-todo.md).
