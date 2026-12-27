"""H04.3b host-only Bifrost transport and approval fixture, not a deployment."""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import time

import httpx

from dashboard.backend.bifrost_model_route import bifrost_synthetic_route
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_gateway_contract import GatewayConfig
from dashboard.backend.model_http_ingress import (
    GATEWAY_CHAT_PATH, LocalModelIngress, ModelTransportError, _FixedTransport, _unique,
)
from dashboard.backend.model_provider import FixtureError

# The pinned vendor docs show sk-bf- plus 24 random bytes in hex.
# This deliberately does not accept the LiteLLM or workload key formats.
_BIFROST_KEY = re.compile(rb"sk-bf-[a-f0-9]{48}")
HEALTH_PATH = "/health"
HEALTH_BYTES = 1024
HEALTH_SECONDS = 2


def _valid_bifrost_config(config: GatewayConfig) -> bool:
    try:
        bifrost_synthetic_route(config)
        return True
    except FixtureError:
        return False


class BifrostApprovalStore(ApprovalStore):
    """Explicit trusted host adapter, same durable schema and full config binding."""

    _accepts_config = staticmethod(_valid_bifrost_config)


@dataclass(frozen=True)
class BifrostReadiness:
    scope_id: str
    generation: str
    checked_at: datetime
    state: str
    reason: str
    duration_ms: int
    http_status: int | None
    service_id: str = "bifrost"
    method: str = "host_http"
    control_effectiveness: str = "not_assessed"


class _BifrostTransport(_FixedTransport):
    """Internal shared Bifrost protocol; concrete adapters fix destinations."""

    _accepts_config = staticmethod(_valid_bifrost_config)
    _key_pattern = _BIFROST_KEY

    def __init__(self, config: GatewayConfig, service_key: bytes, *, base: str):
        super().__init__(config, service_key, url=base + GATEWAY_CHAT_PATH)
        self._mapping = bifrost_synthetic_route(config)
        self._health_url = base + HEALTH_PATH

    def _wire_model(self):
        return self._mapping.gateway_model

    # The local stand-in must translate to the unqualified private model and
    # return that exact name. The real vendor response still needs acceptance.

    async def probe(self) -> BifrostReadiness:
        """Read-only scoped *fixture* availability, never admission or inference."""
        checked = datetime.now(timezone.utc)
        start = time.monotonic()
        status = None
        state, reason = "unknown", "invalid_response"
        try:
            async with asyncio.timeout(HEALTH_SECONDS):
                async with httpx.AsyncClient(
                    transport=httpx.AsyncHTTPTransport(retries=0, trust_env=False),
                    trust_env=False, follow_redirects=False, timeout=HEALTH_SECONDS,
                ) as client:
                    async with client.stream("GET", self._health_url, headers={
                        "accept": "application/json", "accept-encoding": "identity",
                    }) as response:
                        status = response.status_code
                        if status == 503:
                            state, reason = "unavailable", "not_ready"
                        elif status == 200:
                            raw = await self._read_response(response, HEALTH_BYTES)
                            obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
                            # The local no-store candidate admits only no component
                            # reports. A configured store is not a proven baseline.
                            if (type(obj) is dict and obj.get("status") == "ok"
                                    and set(obj) <= {"status", "components"}
                                    and obj.get("components", {}) == {}):
                                state, reason = "available", "expected_response"
        except (TimeoutError, httpx.TimeoutException):
            state, reason = "unavailable", "timeout"
        except (httpx.HTTPError, OSError):
            state, reason = "unavailable", "connection_failed"
        except (ValueError, RecursionError):
            pass
        return BifrostReadiness(self._config.scope_id, self._config.generation,
                                checked, state, reason,
                                max(0, round((time.monotonic() - start) * 1000)), status)


class LocalBifrostTransport(_BifrostTransport):
    """Fixed loopback-only destination; not a private deployed gateway."""

    def __init__(self, config: GatewayConfig, port: int, service_key: bytes):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ModelTransportError("gateway_destination_denied")
        super().__init__(config, service_key, base=f"http://127.0.0.1:{port}")


class LocalBifrostIngress(LocalModelIngress):
    """Explicit host construction; not registered in dashboard/Compose."""

    def __init__(self, config: GatewayConfig, store: BifrostApprovalStore, *,
                 gateway_port: int, gateway_key: bytes):
        if not isinstance(store, BifrostApprovalStore):
            raise ModelTransportError("fixture_config_denied")
        self._configure(config, store, LocalBifrostTransport(config, gateway_port, gateway_key))
