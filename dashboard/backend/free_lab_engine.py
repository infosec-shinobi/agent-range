"""Host-only Docker adapter for the reviewed Free Lab service set."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from typing import Any

from dashboard.backend.free_lab import PORTS, LOOPBACK, Preview, PlanningError
from dashboard.backend.results import linked
from dashboard.backend.runs import DockerEngine, docker_engine, local_environment
from tools.validate_manifest import ROOT

OWNER = "io.agentrange.owner"
ENVIRONMENT = "io.agentrange.environment"
PROJECT = "com.docker.compose.project"
COMPOSE_SERVICE = "com.docker.compose.service"
IO_ERRORS = (OSError, ValueError, KeyError, TypeError, RecursionError, StopIteration,
             subprocess.SubprocessError)
HOST_VARS = {
    "PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR",
    "APPDATA", "LOCALAPPDATA", "DOCKER_CONFIG", "XDG_RUNTIME_DIR",
    # Docker CLI uses these Windows directories to discover system plugins.
    "PROGRAMFILES", "PROGRAMDATA",
}


@dataclass(frozen=True)
class Inventory:
    state: str
    resources: dict[str, str]


def _atomic_json(directory: Path, filename: str, content: dict, *, mode: int = 0o600):
    payload = json.dumps(content, sort_keys=True).encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            temp.chmod(mode)
            temp.replace(directory / filename)
        finally:
            temp.unlink(missing_ok=True)


def configuration_digest(directory: Path) -> str:
    if linked(directory) or linked(directory.parent):
        raise ValueError("Linked configuration directory")
    digest = hashlib.sha256()
    for name in ("compose.json", "realm.json"):
        path = directory / name
        if linked(path):
            raise ValueError("Linked configuration file")
        if name == "realm.json" and not path.exists():
            continue
        with path.open("rb") as file:
            content = file.read(65537)
        if len(content) > 65536:
            raise ValueError("Free Lab configuration exceeds size limit")
        digest.update(name.encode("ascii"))
        digest.update(hashlib.sha256(content).digest())
    return digest.hexdigest()


def write_configuration(directory: Path, plan: Preview, labels: dict[str, str]) -> str:
    if linked(directory) or linked(directory.parent):
        raise ValueError("Linked configuration directory")
    directory.mkdir(mode=0o700, exist_ok=True)
    expected = {
        "keycloak": "lab01-keycloak", "opa": "lab01-opa",
        "registry": "lab01-registry", "gateway": "lab01-gateway",
    }
    if any(expected.get(service.id) != service.adapter_id for service in plan.services):
        raise PlanningError("adapter_unavailable", "Select an implemented Free Lab adapter.")
    issuer_host = "http://keycloak:8080"
    build = {"context": str(ROOT), "dockerfile": "services/control-api/Dockerfile"}
    assets = {
        "keycloak": {
            "image": "quay.io/keycloak/keycloak:26.0",
            "command": ["start-dev", "--import-realm"],
            "environment": {
                "KC_HOSTNAME": issuer_host, "KC_BOOTSTRAP_ADMIN_USERNAME": "admin",
                "KC_BOOTSTRAP_ADMIN_PASSWORD": secrets.token_urlsafe(32),
            },
            "volumes": ["keycloak-data:/opt/keycloak/data"],
        },
        "opa": {
            "image": "openpolicyagent/opa:0.70.0",
            "command": ["run", "--server", "--addr=0.0.0.0:8181", "/policy"],
            "volumes": [{"type": "bind", "source": str(ROOT / "policies"),
                         "target": "/policy", "read_only": True, "bind": {"create_host_path": False}}],
        },
        "registry": {
            "build": build, "volumes": ["registry-data:/data"],
            "environment": {"MODE": "registry", "ADMIN_KEY": secrets.token_urlsafe(32)},
        },
        "gateway": {
            "build": build, "environment": {
                "MODE": "gateway", "REGISTRY_URL": "http://registry:8000",
                "OPA_URL": "http://opa:8181/v1/data/agent/authz/allow",
                "JWKS_URL": issuer_host + "/realms/agent-lab/protocol/openid-connect/certs",
                "EXPECTED_ISSUER": issuer_host + "/realms/agent-lab",
                "EXPECTED_AUDIENCE": "agent-tool-gateway",
            },
        },
    }
    services = {}
    for service in plan.services:
        definition = {**assets[service.id], "labels": labels, "networks": list(service.networks)}
        if service.requires:
            definition["depends_on"] = service.requires
        services[service.id] = definition
    if "keycloak" in services:
        realm = json.loads((ROOT / "infrastructure/keycloak/realm.json").read_bytes())
        for client in realm["clients"]:
            if "secret" in client:
                client["secret"] = secrets.token_urlsafe(32)
        # Keycloak reads this through a dedicated read-only file mount.
        # The host environment directory limits access to its contents.
        _atomic_json(directory, "realm.json", realm, mode=0o644)
        services["keycloak"]["volumes"].append({
            "type": "bind", "source": str(directory / "realm.json"), "read_only": True,
            "target": "/opt/keycloak/data/import/realm.json", "bind": {"create_host_path": False},
        })
    networks = {net: {"internal": True, "labels": labels}
                for service in plan.services for net in service.networks}
    for binding in plan.bindings:
        if (binding.service_id, binding.endpoint_id, binding.container_port) != ("gateway", "gateway-tool-api", 8000):
            raise PlanningError("binding_unavailable", "Select an implemented Free Lab endpoint.")
        if binding.host_port not in PORTS:
            raise ValueError("Invalid saved port")
        gateway = services["gateway"]
        gateway["networks"].append("ingress")
        networks["ingress"] = {"labels": labels}
        gateway["ports"] = [{"published": str(binding.host_port), "target": 8000,
                             "host_ip": LOOPBACK, "protocol": "tcp"}]
    volumes = {volume: {"labels": labels} for service in plan.services for volume in service.volumes}
    _atomic_json(directory, "compose.json", {"services": services, "networks": networks, "volumes": volumes})
    return configuration_digest(directory)


class Engine:
    def __init__(self):
        inspected = local_environment(timeout=5)
        self.env = {key: value for key, value in inspected.items() if key.upper() in HOST_VARS}
        self.env["DOCKER_CONTEXT"] = inspected["DOCKER_CONTEXT"]
        self.env["COMPOSE_DISABLE_ENV_FILE"] = "1"
        self.identity = docker_engine(self.env)

    def check_identity(self):
        if docker_engine(self.env) != self.identity:
            raise ValueError("Docker Engine changed")

    def check_publication(self, plan: Preview):
        if plan.bindings:
            version = self._run("info", "--format", "{{.ServerVersion}}").strip()
            match = re.match(r"^(\d+)\.", version)
            if not match or int(match[1]) < 28:
                raise PlanningError("engine_version", "Free Lab loopback publishing requires Docker Engine 28 or newer.",
                                    status=409)

    def _run(self, *args: str, timeout=10, capture=True) -> str:
        # Put CLI limits on time and memory. Mutation output is discarded.
        program = ["docker", "--context", self.identity.context, *args]
        if not capture:
            subprocess.run(program, cwd=ROOT, env=self.env, timeout=timeout, check=True,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return ""
        with tempfile.TemporaryFile() as output:
            subprocess.run(program, cwd=ROOT, env=self.env, timeout=timeout, check=True,
                           stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL)
            output.seek(0)
            value = output.read(262145)
        if len(value) > 262144:
            raise ValueError("Docker inventory size")
        return value.decode("utf-8")

    def compose(self, project: str, directory: Path, action: str, config_digest: str):
        config = directory / "compose.json"
        if configuration_digest(directory) != config_digest:
            raise ValueError("Free Lab configuration changed")
        commands = {
            "check": ("config", "--quiet"),
            "apply": ("up", "--detach", "--build", "--no-recreate"),
            "stop": ("stop",),
            "resume": ("start",),
        }
        self.check_identity()
        self._run("compose", "--project-name", project, "--project-directory", str(directory),
                  "--file", str(config), *commands[action], capture=False, timeout=600 if action == "apply" else 60)

    def inventory(self, project: str, labels: dict[str, str], plan: Preview) -> Inventory:
        self.check_identity()
        expected: dict[str, set[str]] = {
            "container": {f"{project}-{service.id}-1" for service in plan.services},
            "volume": {f"{project}_{volume}" for service in plan.services for volume in service.volumes},
            "network": {f"{project}_{network}" for service in plan.services for network in service.networks},
        }
        if plan.bindings:
            expected["network"].add(f"{project}_ingress")
        resources: dict[str, str] = {}
        network_members: set[str] = set()
        states = set()
        for kind, ls in (("container", ("container", "ls", "--all")),
                         ("network", ("network", "ls")), ("volume", ("volume", "ls"))):
            field = "{{.Name}}" if kind == "volume" else "{{.ID}}"
            queries = [f"label={PROJECT}={project}", f"name={project}"]
            matches = set()
            for query in queries:
                matches.update(self._run(*ls, "--filter", query, "--format", field).splitlines())
            if len(matches) > 64 or any(not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", item) for item in matches):
                raise ValueError("Unexpected Docker inventory")
            if not matches:
                continue
            objects = json.loads(self._run(kind, "inspect", *sorted(matches)))
            for obj in objects:
                name = obj["Name"].lstrip("/")
                # A prefix search can also match a different installation's independent project.
                metadata = (obj["Config"]["Labels"] if kind == "container" else obj["Labels"]) or {}
                if metadata.get(PROJECT) != project and name not in expected[kind]:
                    continue
                if name not in expected[kind] or any(metadata.get(key) != value for key, value in
                                                     {**labels, PROJECT: project}.items()):
                    raise ValueError("Unexpected Free Lab resource ownership")
                resource_key = f"{kind}/{name}"
                if resource_key in resources:
                    raise ValueError("Duplicate Free Lab resource identity")
                identity = obj["CreatedAt"] if kind == "volume" else obj["Id"]
                if not isinstance(identity, str) or not identity:
                    raise ValueError("Docker resource identity unavailable")
                resources[resource_key] = identity
                if kind == "network":
                    if obj["Driver"] != "bridge" or obj["Internal"] != (name != f"{project}_ingress"):
                        raise ValueError("Unexpected network configuration")
                    network_members.update((obj["Containers"] or {}).keys())
                if kind == "container":
                    service = metadata[COMPOSE_SERVICE]
                    config = next(row for row in plan.services if row.id == service)
                    if name != f"{project}-{service}-1":
                        raise ValueError("Unexpected service instance")
                    self._check_bindings(obj, plan, service)
                    self._check_attachments(obj, plan, config, project)
                    states.add(obj["State"]["Status"])
        self.check_identity()
        containers = {identity for key, identity in resources.items() if key.startswith("container/")}
        if network_members - containers:
            raise ValueError("Unowned container on Free Lab network")
        if not resources:
            return Inventory("absent", resources)
        expected_keys = {f"{kind}/{name}" for kind, names in expected.items() for name in names}
        if resources.keys() != expected_keys:
            return Inventory("partial", resources)
        state = "running" if states == {"running"} else "stopped" if states == {"exited"} else "partial"
        return Inventory(state, resources)

    @staticmethod
    def _check_bindings(obj: dict[str, Any], plan: Preview, service: str):
        expected = {(f"{binding.container_port}/tcp", LOOPBACK, str(binding.host_port))
                    for binding in plan.bindings if binding.service_id == service}
        bindings = obj["HostConfig"]["PortBindings"] or {}
        actual = {(port, target["HostIp"], target["HostPort"])
                  for port, targets in bindings.items() for target in targets or []}
        if obj["HostConfig"]["PublishAllPorts"] or actual != expected:
            raise ValueError("Unexpected port bindings")
        if obj["State"]["Running"]:
            ports = obj["NetworkSettings"]["Ports"] or {}
            active = {(port, target["HostIp"], target["HostPort"])
                      for port, targets in ports.items() for target in targets or []}
            if active != expected:
                raise ValueError("Unexpected active port bindings")

    @staticmethod
    def _check_attachments(obj, plan, service, project):
        if obj["HostConfig"]["Privileged"] or obj["HostConfig"]["PidMode"] == "host":
            raise ValueError("Unexpected host privileges")
        networks = {f"{project}_{name}" for name in service.networks}
        if any(binding.service_id == service.id for binding in plan.bindings):
            networks.add(f"{project}_ingress")
        attached = set(obj["NetworkSettings"]["Networks"])
        if attached != networks:
            raise ValueError("Unexpected network attachment")
        expected_binds = {
            "keycloak": {"/opt/keycloak/data/import/realm.json"}, "opa": {"/policy"},
        }.get(service.id, set())
        binds = {mount["Destination"] for mount in obj["Mounts"] if mount["Type"] == "bind" and not mount["RW"]}
        if binds != expected_binds or any(mount["Type"] != "volume" and
                                          (mount["Type"] != "bind" or mount["RW"]) for mount in obj["Mounts"]):
            raise ValueError("Unexpected host mount")
        volumes = {mount["Name"] for mount in obj["Mounts"] if mount["Type"] == "volume"}
        if volumes != {f"{project}_{name}" for name in service.volumes}:
            raise ValueError("Unexpected volume attachment")
