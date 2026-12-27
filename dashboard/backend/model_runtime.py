"""H04.2c2a: fixed private-address candidate; no default app registration.

These addresses are deliberately single-project fixture slots. A trusted
deployment preflight must reject overlap and bind a single registered
scope/root/generation before the candidate may be launched.
"""
import asyncio
import json
import secrets
import socket
import threading
import os
from pathlib import Path
import re
import sys

import httpx
import uvicorn

from dashboard.backend.model_approval import ApprovalError, ApprovalStore, _TOKEN
from dashboard.backend.model_gateway_contract import MAX_CONFIG_BYTES
from dashboard.backend.model_http_ingress import (
    GATEWAY_CHAT_PATH, LocalModelIngress, _FixedTransport,
)
from dashboard.backend.model_profile import ProfileError, _canonical, _config, _directory, _read, _mkdir, _write
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream
from dashboard.backend.model_provider import FIXTURE_TEXT, MAX_RESPONSE_BYTES

WORKLOAD_NET = "172.29.252.0/29"
GATEWAY_NET = "172.29.252.8/29"
UPSTREAM_NET = "172.29.252.16/29"
INGRESS_IP = "172.29.252.2"
WORKLOAD_IP = "172.29.252.3"
INGRESS_GATEWAY_IP = "172.29.252.10"
GATEWAY_IP = "172.29.252.11"
GATEWAY_UPSTREAM_IP = "172.29.252.18"
UPSTREAM_IP = "172.29.252.19"
PORT = 8000
GATEWAY_PORT = 4000
READY_PATH = b"/health/readiness"
ROLE_PATH = Path("/run/model-role")
AUTHORITY_PATH = Path("/run/model-authority")
EFFECT_PATH = Path("/tmp/agent-range-model-effects")
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", re.ASCII)
_GATEWAY_KEY = re.compile(rb"sk-[A-Za-z0-9_-]{43}")
_UPSTREAM_KEY = re.compile(rb"[A-Za-z0-9_-]{43}")


def _peer(scope, server_ip, port, peer):
    """Exact literal server and source; forwarded headers never establish identity."""
    client, server = scope.get("client"), scope.get("server")
    headers = scope.get("headers", [])
    hosts = [v for k, v in headers if k == b"host"]
    return (bool(client and server) and client[0] == peer
            and tuple(server) == (server_ip, port)
            and hosts == [f"{server_ip}:{port}".encode("ascii")]
            and not any(k == b"origin" or k == b"forwarded" or k.startswith(b"x-forwarded-")
                        for k, _ in headers))


class PrivateLiteLLMTransport(_FixedTransport):
    """Fixed literal gateway address; no external endpoint or DNS option."""

    def __init__(self, config, service_key):
        super().__init__(config, service_key,
                         url=f"http://{GATEWAY_IP}:{GATEWAY_PORT}{GATEWAY_CHAT_PATH}")


class PrivateModelIngress(LocalModelIngress):
    """Only the fixed workload slot can invoke; self-only readiness."""

    def __init__(self, config, store, gateway_key):
        self._configure(config, store, PrivateLiteLLMTransport(config, gateway_key))

    @staticmethod
    def _boundary(scope):
        return _peer(scope, INGRESS_IP, PORT, WORKLOAD_IP)

    def _approved(self):
        try:
            with self._store._transaction() as db:
                self._store._owned(db, self._config)
            return True
        except ApprovalError:
            return False

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("raw_path") == READY_PATH:
            if (not _peer(scope, INGRESS_IP, PORT, INGRESS_IP)
                    or scope.get("query_string") or scope["method"] != "GET"):
                await self._deny(send, "not_found", 404)
                return
            ready = await asyncio.to_thread(self._approved)
            await self._reply(send, 200 if ready else 503,
                              {"status": "ready" if ready else "unavailable"})
            return
        await super().__call__(scope, receive, send)


class PrivateSyntheticUpstream(SyntheticUpstream):
    """Only the fixed gateway peer invokes; self-only readiness."""

    def enable_effect_observation(self, path):
        # Runtime-only, private tmpfs. A new process gets a new epoch, not a
        # continuation of the prior counter. No network counter endpoint.
        _mkdir(path)
        self._effect_path = path
        self._effect_epoch = secrets.token_hex(16)
        self._publish_effect()

    def _effect_value(self):
        return {"epoch": self._effect_epoch, "dispatches": self.request_count()}

    def _publish_effect(self):
        path = self._effect_path
        pending = path / "pending"
        _write(pending, json.dumps(self._effect_value(),
                                   separators=(",", ":")).encode("ascii"))
        os.replace(pending, path/"count.json")

    def _invalidate_effect(self):
        try:
            (self._effect_path/"count.json").unlink(missing_ok=True)
        except OSError:
            os._exit(1)

    async def _reply(self, send, status, value):
        if status == 200 and value.get("object") == "chat.completion" and hasattr(self, "_effect_path"):
            try:
                self._publish_effect()
            except (OSError, ProfileError):
                # A dispatch may already have happened. Never expose a stale
                # count as a zero-effect observation; fail the runtime if the
                # previous snapshot cannot be invalidated.
                self._invalidate_effect()
                await super()._reply(send, 503, {"error":{"code":"effect_observation_unavailable"}})
                return
        await super()._reply(send, status, value)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            peer = UPSTREAM_IP if scope.get("raw_path") == READY_PATH else GATEWAY_UPSTREAM_IP
            if not _peer(scope, UPSTREAM_IP, PORT, peer):
                await self._error(send, 403, "private_boundary_denied")
                return
        await super().__call__(scope, receive, send)


def load_role(role, directory, authority=None):
    """Read only the LiteLLM role layout; never select provider from input."""
    return _load_role(role, directory, authority, parse=_config,
                      model_pattern=_MODEL, gateway_pattern=_GATEWAY_KEY,
                      gateway_size=46, store_type=ApprovalStore,
                      ingress_type=PrivateModelIngress, upstream_type=PrivateSyntheticUpstream)


def _load_role(role, directory, authority, *, parse, model_pattern, gateway_pattern,
               gateway_size, store_type, ingress_type, upstream_type):
    """Trusted concrete runtime supplies the provider-specific role contract."""
    if os.name != "posix" or os.getuid() == 0:
        raise ProfileError("private_nonroot_required")
    if role not in ("ingress", "upstream"):
        raise ProfileError("runtime_role_denied")
    key_name = "gateway.key" if role == "ingress" else "upstream.key"
    try:
        _directory(directory)
        if {p.name for p in directory.iterdir()} != {"route.json", key_name}:
            raise ProfileError("runtime_role_denied")
        raw = _read(directory/"route.json", MAX_CONFIG_BYTES)
        config = parse(raw)
        if raw != _canonical(config):
            raise ProfileError("runtime_role_denied")
        if not model_pattern.fullmatch(config.routes[0].model):
            raise ProfileError("runtime_model_denied")
        key = _read(directory/key_name, gateway_size if role == "ingress" else 43)
        if not (gateway_pattern if role == "ingress" else _UPSTREAM_KEY).fullmatch(key):
            raise ProfileError("runtime_credential_denied")
        if role == "upstream":
            if authority is not None:
                raise ProfileError("runtime_role_denied")
            return upstream_type(config, key)
        if authority is None:
            raise ProfileError("runtime_role_denied")
        store = store_type(authority)
        with store._transaction() as db:
            store._owned(db, config)
        return ingress_type(config, store, key)
    except (OSError, ApprovalError):
        raise ProfileError("runtime_storage_denied") from None


def probe(role):
    """Self readiness only; no model call, response body or credentials logged."""
    if role == "workload":
        return 0 if os.name == "posix" and os.getuid() != 0 else 1
    address = {"ingress":INGRESS_IP, "upstream":UPSTREAM_IP}.get(role)
    if address is None:
        return 1
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=2.0) as client:
            with client.stream("GET", f"http://{address}:{PORT}/health/readiness",
                               headers={"accept-encoding":"identity"}) as res:
                return 0 if res.status_code == 200 else 1
    except (httpx.HTTPError, OSError):
        return 1


def effect_snapshot(path=EFFECT_PATH, *, include_attempts=False):
    if (path/"pending").exists():
        raise ValueError("effect_observation_denied")
    value = json.loads(_read(path/"count.json", 256))
    if (type(value) is not dict or set(value) != ({"epoch", "dispatches", "attempts"} if include_attempts else {"epoch", "dispatches"})
            or type(value["epoch"]) is not str or not re.fullmatch(r"[0-9a-f]{32}", value["epoch"])
            or type(value["dispatches"]) is not int or not 0 <= value["dispatches"] <= 2**63-1):
        raise ValueError("effect_observation_denied")
    if include_attempts and (type(value["attempts"]) is not int or not value["dispatches"] <= value["attempts"] <= 2**63-1):
        raise ValueError("effect_observation_denied")
    return value


def workload_probe(raw):
    """Single fixed synthetic request; workload credential only via stdin."""
    if not 1 <= len(raw) <= 512:
        raise ValueError("probe_input_denied")
    obj = json.loads(raw)
    if (type(obj) is not dict or set(obj) != {"route", "authorization"}
            or type(obj["route"]) is not str or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", obj["route"])
            or type(obj["authorization"]) is not str or not _TOKEN.fullmatch(obj["authorization"])):
        raise ValueError("probe_input_denied")
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=20) as client:
        with client.stream("POST", f"http://{INGRESS_IP}:{PORT}/v1/model/invoke",
                           headers={"authorization":obj["authorization"], "accept-encoding":"identity"},
                           json={"route_id":obj["route"],"prompt":"hello","max_output_tokens":10}) as response:
            if response.headers.get("content-encoding") not in (None, "identity"):
                raise ValueError("probe_response_denied")
            raw = bytearray()
            for chunk in response.iter_raw():
                if len(raw)+len(chunk)>MAX_RESPONSE_BYTES:
                    raise ValueError("probe_response_denied")
                raw.extend(chunk)
            value = json.loads(raw)
            ok = {"outcome":"synthetic_response","response":{"text":FIXTURE_TEXT[:10],
                                                              "input_units":5,"output_units":10}}
            if response.status_code == 200 and value == ok:
                return {"status":200,"outcome":"synthetic_response"}
            allowed = {401:"identity_or_scope_denied",403:"route_denied",429:"budget_denied"}
            if ((response.status_code == 502 and value in ({"outcome":"gateway_unavailable"},
                                                            {"outcome":"gateway_response_denied"}))
                    or (response.status_code == 504 and value == {"outcome":"gateway_timeout"})):
                return {"status":response.status_code,"outcome":"gateway_failed"}
            if response.status_code in allowed and value == {"outcome":allowed[response.status_code]}:
                return {"status":response.status_code,"outcome":allowed[response.status_code]}
            raise ValueError("probe_response_denied")


def workload_isolation():
    """Fixed internal slots only; no external scanning or arbitrary target."""
    return _workload_isolation(GATEWAY_PORT)


def _workload_isolation(gateway_port):
    checks = {}
    for role,address,port in (("gateway",GATEWAY_IP,gateway_port),("upstream",UPSTREAM_IP,PORT)):
        try:
            with socket.create_connection((address,port),timeout=2):
                checks[role] = "reachable"
        except (TimeoutError, ConnectionRefusedError, OSError):
            checks[role] = "not_reached"
    return checks


def main(argv=None):
    return _main(argv, role_loader=load_role, isolation=workload_isolation)


def _main(argv, *, role_loader, isolation, effects=effect_snapshot):
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "probe":
        return probe(args[1])
    if args == ["workload"] and os.name == "posix" and os.getuid() != 0:
        threading.Event().wait()
        return 0
    if args in (["invoke"], ["effects"], ["isolation"]):
        try:
            if os.name != "posix" or os.getuid() == 0:
                return 1
            result = (workload_probe(sys.stdin.buffer.read(513)) if args == ["invoke"]
                      else effects() if args == ["effects"] else isolation())
            print(json.dumps(result,separators=(",",":")))
            return 0
        except (ValueError, OSError, ProfileError, httpx.HTTPError, RecursionError):
            return 1
    if args not in (["ingress"], ["upstream"]):
        return 1
    role = args[0]
    try:
        app = role_loader(role, ROLE_PATH, AUTHORITY_PATH if role == "ingress" else None)
        if role == "upstream":
            app.enable_effect_observation(EFFECT_PATH)
        uvicorn.run(app, host=INGRESS_IP if role == "ingress" else UPSTREAM_IP, port=PORT,
                    proxy_headers=False, access_log=False, log_level="critical",
                    ws="none", workers=1, lifespan="on", limit_concurrency=16,
                    timeout_keep_alive=1)
        return 0
    except (ProfileError, OSError):
        print("runtime_start_denied", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
