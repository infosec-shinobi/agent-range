# I05 — Free Lab experiment container

Use the experiment container to write Python scripts against selected Lab 01 services. Its named volume at `/workspace` survives Free Lab Stop, a dashboard restart, and Resume.

## Start an experiment environment

Use the packaged dashboard and local Docker Engine 28 or newer with Compose and Linux containers. In **Free Lab**, create a new environment, choose **Registry only**, then select **Experiment container**. Preview the deployment. The plan should show the registry, the experiment container, its API relay, two named volumes, and zero host bindings. Save the plan, then apply it. The starter uses the relay, so leave optional host publication off.

The runtime uses a digest-pinned Python image and has a read-only root filesystem. The unprivileged experiment and relay containers have no host mounts or published ports. The experiment joins only its isolated project bridge. The relay joins that bridge and the project’s control network, with IP forwarding disabled. The relay exposes fixed read-only routes for the selected services. [Free Lab isolation design](../adr/ADR-010-free-lab-environments.md#network-and-workload-boundary) · [Docker bridge gateway modes](https://docs.docker.com/engine/network/port-publishing/#gateway-modes)

An existing saved environment keeps its reviewed service set. Create a new environment to add experimentation alongside it.

## Try the starter from your terminal

After the observed state becomes **Running**, copy the container name from the **Experiment terminal** card. Use the same local Docker context as the dashboard. Replace the placeholder in your shell.

Bash on macOS or Linux

```bash
experiment='eas-free-<environment-id>-experiment-1'
docker exec "$experiment" python /opt/agent-range/starter.py registry
```

Windows PowerShell

```powershell
$experiment = 'eas-free-<environment-id>-experiment-1'
docker exec $experiment python /opt/agent-range/starter.py registry
```

Expect `HTTP 200` and a small JSON object identifying the registry. The bundled Python example uses the following routes at `http://experiment-access:8080`.

| Starter argument | Route | Expected result |
| --- | --- | --- |
| `registry` | `GET /registry/health` | HTTP 200 when the registry is ready |
| `opa` | `GET /opa/health` | HTTP 200 when OPA is ready |
| `keycloak` | `GET /keycloak/discovery` | HTTP 200 with the Lab 01 issuer and JWKS URI |
| `gateway` | `GET /gateway/health` | HTTP 200 when the tool gateway is ready |
| `record` | `GET /gateway/record` | HTTP 401 without a token, HTTP 403 for an authenticated agent denied by policy, or HTTP 200 for an authorized read of the synthetic record |

HTTP 404 means the route is unavailable in this deployment. HTTP 503 means the service or authorization dependency is unavailable. Try again after the selected service is ready. These checks observe API responses without creating assertion evidence. The unauthenticated record request can demonstrate HTTP 401 in a fresh gateway environment. For `starter.py record --authenticate`, use a token issued by that Free Lab environment’s realm for an active agent. Agent registration and credential setup require separate access to the selected environment. The experiment relay accepts only the approved read request.

## Work in the container

Bash on macOS or Linux

```bash
docker exec -it "$experiment" sh
```

Windows PowerShell

```powershell
docker exec -it $experiment sh
```

The container opens in `/workspace`. The following commands run inside its shell from either host.

```sh
python /opt/agent-range/starter.py --help
python -c "from pathlib import Path; Path('i05-check.txt').write_text('saved in Free Lab', encoding='utf-8')"
exit
```

Stop the environment in Free Lab, restart the dashboard, choose the same saved environment, then resume it. Check that the same file is still present.

Bash on macOS or Linux

```bash
docker exec "$experiment" python -c "from pathlib import Path; print(Path('/workspace/i05-check.txt').read_text(encoding='utf-8'))"
```

Windows PowerShell

```powershell
docker exec $experiment python -c "from pathlib import Path; print(Path('/workspace/i05-check.txt').read_text(encoding='utf-8'))"
```

Expect `saved in Free Lab`. Stop from the dashboard when finished to keep the experiment files and its reservation for your next session.

## Run the isolated Docker check

The opt-in tests create and verify disposable projects. They check relay access, isolation from the direct registry listener, unprivileged workspace writes, and persistence across Stop and Resume. A successful run removes the test projects and their volumes.

Bash on macOS or Linux

```bash
EAS_RUN_FREE_LAB_INTEGRATION=1 .venv/bin/python -m unittest dashboard.backend.test_free_lab_integration -v
```

Windows PowerShell

```powershell
$env:EAS_RUN_FREE_LAB_INTEGRATION = '1'
try {
    .\.venv\Scripts\python.exe -m unittest dashboard.backend.test_free_lab_integration -v
} finally {
    Remove-Item Env:EAS_RUN_FREE_LAB_INTEGRATION
}
```
