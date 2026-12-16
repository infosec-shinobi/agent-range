"""D04: demonstrate scoped access and revocation in a disposable local OpenBao."""
import argparse
import re
import secrets
import subprocess
import time
from uuid import uuid4

import httpx

from dashboard.backend.free_lab_engine import Engine
from tools.validate_manifest import ROOT

POLICY = 'path "lab/data/allowed" { capabilities = ["read"] }'
ALLOWED = "/v1/lab/data/allowed"
RESTRICTED = "/v1/lab/data/restricted"
FIXTURE = {"demo_key": "synthetic-only"}
OPS_ERRORS = (OSError, ValueError, subprocess.SubprocessError)


class LabError(Exception):
    pass


def expect(response: httpx.Response, status: int, step: str) -> httpx.Response:
    if response.status_code != status:
        raise LabError(f"{step} returned HTTP {response.status_code}, expected {status}.")
    return response


def wait_ready(client: httpx.Client) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            response = client.get("/v1/sys/health")
        except httpx.TransportError:
            time.sleep(.25)
            continue
        if response.status_code == 200:
            health = response.json()
            if (isinstance(health, dict) and health.get("initialized") is True and health.get("sealed") is False and
                health.get("standby") is False and health.get("version") == "2.2.2"):
                return
            raise LabError("The loopback service did not identify itself as active OpenBao 2.2.2.")
        time.sleep(.25)
    raise LabError("OpenBao did not become ready within 30 seconds.")


def read_data(response: httpx.Response) -> dict:
    try:
        return response.json()["data"]["data"]
    except (KeyError, TypeError, ValueError):
        raise LabError("OpenBao returned an invalid KV response.") from None


def exercise(client: httpx.Client, root_token: str) -> list[tuple[str, int, int]]:
    admin = {"X-Vault-Token": root_token}
    expect(client.post("/v1/sys/mounts/lab", headers=admin, json={
        "type": "kv", "options": {"version": "2"},
    }), 204, "KV mount")
    expect(client.put("/v1/sys/policies/acl/agent-read", headers=admin, json={"policy": POLICY}), 204, "Policy setup")
    for path in (ALLOWED, RESTRICTED):
        expect(client.post(path, headers=admin, json={"data": FIXTURE}), 200, "Fixture write")
    seeded = expect(client.get(RESTRICTED, headers=admin), 200, "Restricted fixture verification")
    if read_data(seeded) != FIXTURE:
        raise LabError("The restricted fixture did not contain the expected synthetic record.")

    issued = expect(client.post("/v1/auth/token/create", headers=admin, json={
        "policies": ["agent-read"], "ttl": "10m", "renewable": False, "no_default_policy": True,
    }), 200, "Scoped token issuance")
    try:
        auth = issued.json()["auth"]
        token, accessor, ttl = auth["client_token"], auth["accessor"], auth["lease_duration"]
        if (not isinstance(token, str) or not token or not isinstance(accessor, str) or not accessor or
            auth["policies"] != ["agent-read"] or auth["renewable"] is not False or
            type(ttl) is not int or not 0 < ttl <= 600):
            raise ValueError("Unexpected scoped token attributes")
    except (KeyError, TypeError, ValueError):
        raise LabError("OpenBao did not issue the expected nonrenewable, scoped token.") from None

    scoped = {"X-Vault-Token": token}
    allowed = client.get(ALLOWED, headers=scoped)
    restricted = client.get(RESTRICTED, headers=scoped)
    expect(client.post("/v1/auth/token/revoke-accessor", headers=admin, json={"accessor": accessor}), 204, "Revocation")
    revoked = client.get(ALLOWED, headers=scoped)
    control = expect(client.get(ALLOWED, headers=admin), 200, "Post-revocation control read")
    if read_data(control) != FIXTURE or (allowed.status_code == 200 and read_data(allowed) != FIXTURE):
        raise LabError("A successful read did not contain the expected synthetic record.")
    return [
        ("Allowed read", 200, allowed.status_code),
        ("Restricted read", 403, restricted.status_code),
        ("Revoked token", 403, revoked.status_code),
    ]


def loopback_url(binding: str) -> str:
    match = re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})", binding.strip())
    if not match or not 1 <= int(match[1]) <= 65535:
        raise LabError("Compose did not report a single IPv4 loopback binding.")
    return f"http://127.0.0.1:{int(match[1])}"


def project_empty(engine: Engine, project: str) -> bool:
    engine.check_identity()
    selector = "label=com.docker.compose.project=" + project
    return not any(engine._run(*args, "--filter", selector, "--format", field) for args, field in (
        (("container", "ls", "--all"), "{{.ID}}"),
        (("network", "ls"), "{{.ID}}"),
        (("volume", "ls"), "{{.Name}}"),
    ))


def run() -> int:
    project = f"ar-openbao-{uuid4().hex}"
    root_token = secrets.token_urlsafe(32)
    try:
        engine = Engine()
        version = engine._run("info", "--format", "{{.ServerVersion}}")
        major = re.match(r"^(\d+)\.", version)
        if not major or int(major[1]) < 28:
            raise LabError("Docker Engine 28 or newer is required for the loopback binding.")
        if not project_empty(engine, project):
            raise LabError("The disposable project already has Docker resources.")
    except OPS_ERRORS:
        raise LabError("Start Docker and select a verified local context.") from None

    engine.env.update(EAS_OPENBAO_DEV_ROOT_TOKEN=root_token, EAS_OPENBAO_HOST_PORT="0")

    def compose(*args: str, timeout=20, capture=True) -> str:
        engine.check_identity()
        return engine._run("compose", "--project-name", project, "--file", str(ROOT / "compose.secrets.yaml"),
                           *args, timeout=timeout, capture=capture)

    try:
        compose("config", "--quiet", capture=False)
    except OPS_ERRORS:
        raise LabError("The OpenBao Compose configuration could not be verified.") from None

    print(f"Disposable Compose project {project} on context {engine.identity.context}")
    try:
        try:
            compose("up", "-d", "openbao", timeout=180, capture=False)
            address = loopback_url(compose("port", "openbao", "8200"))
        except OPS_ERRORS:
            raise LabError("OpenBao failed to start or report its loopback port.") from None
        with httpx.Client(base_url=address, timeout=3, trust_env=False, follow_redirects=False) as client:
            wait_ready(client)
            results = exercise(client, root_token)
    finally:
        try:
            compose("down", "--volumes", timeout=60, capture=False)
            if not project_empty(engine, project):
                raise LabError("Docker resources remain in the disposable project.")
        except (*OPS_ERRORS, LabError):
            raise LabError(f"Cleanup could not be confirmed for project {project} on context "
                           f"{engine.identity.context}. Inspect that project before removing anything.") from None

    for label, expected, actual in results:
        result = "PASS" if expected == actual else "FAIL"
        print(f"{result} {label} · HTTP {actual} (expected {expected})")
    print("Disposable resources removed.")
    return 0 if all(expected == actual for _, expected, actual in results) else 1


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        return run()
    except LabError as error:
        print(f"ERROR {error}")
    except (ValueError, TypeError, httpx.HTTPError):
        print("ERROR OpenBao API response could not be verified.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
