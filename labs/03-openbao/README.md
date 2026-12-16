# Lab 03 — OpenBao scoped access and revocation

D04 demonstrates a short-lived read token against a synthetic KV v2 record in a disposable OpenBao 2.2.2 project. The runner creates a token with one policy, no default policy, and a ten-minute lease. It revokes that token by accessor and tests the same token again. [OpenBao token API](https://github.com/openbao/openbao/blob/v2.2.2/website/content/api-docs/auth/token.mdx)

## Run the lab

Start a verified local Docker Engine 28 or newer with Compose and Linux containers. Use the repository's dashboard Python environment. If you need to set it up, see the [dashboard launcher guide](../../dashboard/README.md).

From the repository root on macOS or Linux

```bash
.venv/bin/python -m tools.run_openbao_lab
```

From the repository root in Windows PowerShell

```powershell
.\.venv\Scripts\python.exe -m tools.run_openbao_lab
```

| Check | Expected response |
| --- | --- |
| Scoped token reads the approved record | HTTP 200 with the synthetic record |
| Same token reads the restricted record | HTTP 403 |
| Revoked token repeats the approved read | HTTP 403 |

The runner also verifies the restricted fixture exists and the admin can still read the approved record after revocation. Exit code `0` means all three checks and scoped cleanup passed. Exit code `1` means an assertion failed. Exit code `2` means setup, verification, or cleanup could not be confirmed.

Each run uses a fresh Compose project, a randomly generated development root token, and a Docker-assigned IPv4 loopback port. The runner prints outcomes and the project name. OpenBao dev logs can contain the root token, so report the runner output when sharing a result.

## Recover a disposable project

The runner attempts cleanup even when provisioning or a check fails. If cleanup could not be confirmed, use the context and exact `ar-openbao-…` project printed by the runner. Check that they identify your test before removing its resources.

Bash on macOS or Linux

```bash
context='your-local-context'
project='the-exact-ar-openbao-project-from-the-run'
docker --context "$context" compose -p "$project" -f compose.secrets.yaml ps -a
docker --context "$context" compose -p "$project" -f compose.secrets.yaml down --volumes
```

Windows PowerShell

```powershell
$context = 'your-local-context'
$project = 'the-exact-ar-openbao-project-from-the-run'
docker --context $context compose -p $project -f compose.secrets.yaml ps -a
docker --context $context compose -p $project -f compose.secrets.yaml down --volumes
```

## Run the fixed dashboard health fixture

Use the default loopback port `8200` for the dashboard’s OpenBao service observation. This fixture is separate from the disposable lab runner.

Bash on macOS or Linux

```bash
docker compose -p ar-openbao-observation -f compose.secrets.yaml up -d openbao
```

Windows PowerShell

```powershell
docker compose -p ar-openbao-observation -f compose.secrets.yaml up -d openbao
```

When finished, stop the observation fixture.

Bash on macOS or Linux

```bash
docker compose -p ar-openbao-observation -f compose.secrets.yaml down
```

Windows PowerShell

```powershell
docker compose -p ar-openbao-observation -f compose.secrets.yaml down
```

D05 covers SPIFFE-bound OpenBao authentication. [Validation to-do](../../docs/validation-todo.md)
