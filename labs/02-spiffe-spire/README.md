# Lab 02 — SPIFFE/SPIRE workload identity

D01 establishes trust and enrolls a node with the pinned SPIRE 1.11.2 server and agent. D02 covers workload registration and SVID retrieval.

## Start the lab

Use Docker Compose with Linux containers from the repository root. These commands use a fresh project for validation and can run alongside Lab 01.

Bash on macOS or Linux

```bash
project="ar-spire-$(date +%s)"
docker compose -p "$project" -f compose.identity.yaml config --quiet
docker compose -p "$project" -f compose.identity.yaml up --build --wait --wait-timeout 120
docker compose -p "$project" -f compose.identity.yaml ps -a
```

Windows PowerShell

```powershell
$project = "ar-spire-$([guid]::NewGuid().ToString('N').Substring(0, 12))"
docker compose -p $project -f compose.identity.yaml config --quiet
docker compose -p $project -f compose.identity.yaml up --build --wait --wait-timeout 120
docker compose -p $project -f compose.identity.yaml ps -a
```

Expect a healthy server and agent, plus a bootstrap service that exited with code 0. The bootstrap waits for a healthy server, reads its trust bundle through the project-owned Server API socket, and writes the agent configuration to a separate named volume. For a fresh lab it requests a one-use join token with a 120-second lifetime. The token travels through the generated configuration file, so your shell and the Compose model need no token value.

The server and agent share an internal project network with zero published ports. The bootstrap has no network connection and the agent has its own PID namespace. The server socket is shared only with the bootstrap service.

## Verify node enrollment

Bash on macOS or Linux

```bash
docker compose -p "$project" -f compose.identity.yaml exec -T spire-agent /opt/spire/bin/spire-agent healthcheck -socketPath /run/spire/agent/public/api.sock
docker compose -p "$project" -f compose.identity.yaml exec -T spire-server /opt/spire/bin/spire-server agent list -socketPath /run/spire/server/private/api.sock
```

Windows PowerShell

```powershell
docker compose -p $project -f compose.identity.yaml exec -T spire-agent /opt/spire/bin/spire-agent healthcheck -socketPath /run/spire/agent/public/api.sock
docker compose -p $project -f compose.identity.yaml exec -T spire-server /opt/spire/bin/spire-server agent list -socketPath /run/spire/server/private/api.sock
```

Expect `Agent is healthy.` and one attested agent with type `join_token` in `lab.local`. Record the count and type when sharing results. The node ID includes a consumed token segment. Node enrollment is the D01 result.

## Verify restart

Restart the agent in the same project and repeat the health and list commands. The existing node should remain the only registered agent.

Bash on macOS or Linux

```bash
docker compose -p "$project" -f compose.identity.yaml restart spire-agent
```

Windows PowerShell

```powershell
docker compose -p $project -f compose.identity.yaml restart spire-agent
```

## Diagnose or remove the test project

If a service fails to become healthy, inspect the project status and its recent logs.

Bash on macOS or Linux

```bash
docker compose -p "$project" -f compose.identity.yaml ps -a
docker compose -p "$project" -f compose.identity.yaml logs --tail=50 spire-server spire-bootstrap spire-agent
```

Windows PowerShell

```powershell
docker compose -p $project -f compose.identity.yaml ps -a
docker compose -p $project -f compose.identity.yaml logs --tail=50 spire-server spire-bootstrap spire-agent
```

For an agent with expired or missing local identity state, start a fresh test project. If you used the disposable project from this guide, the following command removes its containers and identity volumes.

Bash on macOS or Linux

```bash
docker compose -p "$project" -f compose.identity.yaml down --volumes
```

Windows PowerShell

```powershell
docker compose -p $project -f compose.identity.yaml down --volumes
```

Docker Compose configuration checks and SPIRE configuration validation are recorded in the [session log](../../docs/roadmap-session-log.md). Report live results in the [validation to-do](../../docs/validation-todo.md).
