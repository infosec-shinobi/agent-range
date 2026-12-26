"""H04.2c2a: fixed private-address candidate; no default app registration.

These addresses are deliberately single-project fixture slots. A trusted
deployment preflight must reject overlap and bind a single registered
scope/root/generation before the candidate may be launched.
"""
import asyncio
import os
from pathlib import Path
import re
import sys

import httpx
import uvicorn

from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.model_gateway_contract import MAX_CONFIG_BYTES
from dashboard.backend.model_http_ingress import (
    GATEWAY_CHAT_PATH, LocalModelIngress, _FixedTransport,
)
from dashboard.backend.model_profile import ProfileError, _config, _directory, _read
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream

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

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            peer = UPSTREAM_IP if scope.get("raw_path") == READY_PATH else GATEWAY_UPSTREAM_IP
            if not _peer(scope, UPSTREAM_IP, PORT, peer):
                await self._error(send, 403, "private_boundary_denied")
                return
        await super().__call__(scope, receive, send)


def load_role(role, directory, authority=None):
    """Read only role-specific files; validate ownership and exact file set."""
    if os.name != "posix" or os.getuid() == 0:
        raise ProfileError("private_nonroot_required")
    if role not in ("ingress", "upstream"):
        raise ProfileError("runtime_role_denied")
    key_name = "gateway.key" if role == "ingress" else "upstream.key"
    try:
        _directory(directory)
        if {p.name for p in directory.iterdir()} != {"route.json", key_name}:
            raise ProfileError("runtime_role_denied")
        config = _config(_read(directory/"route.json", MAX_CONFIG_BYTES))
        if not _MODEL.fullmatch(config.routes[0].model):
            raise ProfileError("runtime_model_denied")
        key = _read(directory/key_name, 46 if role == "ingress" else 43)
        if not (_GATEWAY_KEY if role == "ingress" else _UPSTREAM_KEY).fullmatch(key):
            raise ProfileError("runtime_credential_denied")
        if role == "upstream":
            if authority is not None:
                raise ProfileError("runtime_role_denied")
            return PrivateSyntheticUpstream(config, key)
        if authority is None:
            raise ProfileError("runtime_role_denied")
        store = ApprovalStore(authority)
        with store._transaction() as db:
            store._owned(db, config)
        return PrivateModelIngress(config, store, key)
    except (OSError, ApprovalError):
        raise ProfileError("runtime_storage_denied") from None


def probe(role):
    """Self readiness only; no model call, response body or credentials logged."""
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


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "probe":
        return probe(args[1])
    if args not in (["ingress"], ["upstream"]):
        return 1
    role = args[0]
    try:
        app = load_role(role, ROLE_PATH, AUTHORITY_PATH if role == "ingress" else None)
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
