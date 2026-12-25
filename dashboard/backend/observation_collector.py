"""H02.2/H02.3: fixed OPA and SPIRE adapters and single-writer sampler.

Only trusted launcher metadata is accepted. No caller-selected URL, credentials,
policy decisions, inventory, or response payload is written to observation files.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time

import httpx

from dashboard.backend.service_observation import (
    MAX_BYTES, ObservationError, Registration, Sample, SnapshotWriter,
)

OPA_URL = "http://opa:8181/health"
SPIRE_SERVER_URL = "http://spire-server:8082/ready"
SPIRE_AGENT_URL = "http://spire-agent:8082/ready"
OPA_ADAPTERS = frozenset(("opa",))
IDENTITY_ADAPTERS = frozenset(("opa", "spire-server", "spire-agent"))
DEADLINE = 3.0
INTERVAL = 10.0
OUTPUT = Path("/observations")
OPA_FAILURES = frozenset((
    "unable to perform evaluation",
    "not all configured bundles have been activated",
    "not all plugins in OK state",
))


def utc_now():
    return datetime.now(timezone.utc)


def opa_registration(scope, generation):
    # This increment only knows intent for the individually opted-in OPA probe.
    return Registration(scope, generation, OPA_ADAPTERS, frozenset(), OPA_ADAPTERS)


def identity_registration(scope, generation):
    return Registration(scope, generation, IDENTITY_ADAPTERS, frozenset(), IDENTITY_ADAPTERS)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def _opa_result(code, data):
    if code == 200 and data == {}:
        return "available", "expected_response"
    if (code == 500 and isinstance(data, dict) and data.keys() == {"error"}
        and isinstance(data["error"], str) and data["error"] in OPA_FAILURES):
        return "unavailable", "not_ready"
    return "unknown", "invalid_response"


def _spire_result(code, data, role, error_field):
    # The pinned shared health handler uses a subsystem map, including a
    # role-specific top-level check. Startup may report its details as null.
    # Other subsystem details are opaque. They are never copied into samples.
    other = "agent" if role == "server" else "server"
    if not isinstance(data, dict) or role not in data or other in data:
        return "unknown", "invalid_response"
    own = data[role]
    if code == 200 and own == {}:
        return "available", "expected_response"
    if code == 500 and (own is None or own == {} or (
        isinstance(own, dict) and own.keys() == {error_field}
        and isinstance(own[error_field], str) and bool(own[error_field])
    )):
        return "unavailable", "not_ready"
    return "unknown", "invalid_response"


async def probe_opa(*, transport=None):
    return await _probe("opa", OPA_URL, _opa_result, transport=transport)


async def probe_spire_server(*, transport=None):
    return await _probe("spire-server", SPIRE_SERVER_URL,
                        lambda code, data: _spire_result(code, data, "server", "get_bundle_err"),
                        transport=transport)


async def probe_spire_agent(*, transport=None):
    return await _probe("spire-agent", SPIRE_AGENT_URL,
                        lambda code, data: _spire_result(code, data, "agent", "make_new_x509_err"),
                        transport=transport)


async def _probe(service_id, url, classify, *, transport=None):
    """Private transport primitive; only fixed adapter functions dispatch it."""

    start = time.monotonic()
    code = None

    def result(state, reason, status):
        return Sample(service_id, utc_now(), state, reason,
                      min(3000, max(0, int((time.monotonic() - start) * 1000))), status)

    try:
        async with asyncio.timeout(DEADLINE):
            # A fresh client avoids retaining cookies or other server state.
            async with httpx.AsyncClient(
                timeout=DEADLINE, trust_env=False, follow_redirects=False,
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
                transport=transport,
            ) as client:
                async with client.stream("GET", url, headers={
                    "Accept": "application/json", "Accept-Encoding": "identity",
                }) as response:
                    code = response.status_code
                    if not 100 <= code <= 599:
                        return result("unknown", "invalid_response", None)
                    if (code not in (200, 500)
                        or response.headers.get("content-encoding", "identity").lower() != "identity"
                        or response.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json"):
                        return result("unknown", "invalid_response", code)
                    raw = bytearray()
                    async for chunk in response.aiter_raw(chunk_size=4096):
                        if len(raw) + len(chunk) > MAX_BYTES:
                            return result("unknown", "invalid_response", code)
                        raw.extend(chunk)
                    try:
                        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                                          parse_constant=_invalid_constant)
                    except (ValueError, RecursionError):
                        return result("unknown", "invalid_response", code)
                    state, reason = classify(code, data)
                    return result(state, reason, code)
    except (TimeoutError, httpx.TimeoutException):
        # v1 timeout observations deliberately omit HTTP status.
        return result("unavailable", "timeout", None)
    except (httpx.ConnectError, httpx.NetworkError):
        if code is None:
            return result("unavailable", "connection_failed", None)
        return result("unknown", "invalid_response", code)
    except httpx.RequestError:
        return result("unknown", "invalid_response", code)


async def collect(writer, *, probe=probe_opa, server_probe=probe_spire_server,
                  agent_probe=probe_spire_agent, sleep=asyncio.sleep, monotonic=time.monotonic):
    """One sequential batch per 10-second start interval, never overlapping.

    Writer errors terminate the process; a damaged prior generation is not reset.
    A long iteration skips the missed interval rather than starting a catch-up burst.
    """
    adapters = writer.registration.adapters
    if adapters not in (OPA_ADAPTERS, IDENTITY_ADAPTERS):
        raise ObservationError("invalid_observation")
    probes = (probe,) if adapters == OPA_ADAPTERS else (probe, server_probe, agent_probe)
    while True:
        started = monotonic()
        samples = [await fn() for fn in probes]
        writer.publish(samples, utc_now())
        await sleep(max(0.0, INTERVAL - (monotonic() - started)) or INTERVAL)


def configured_writer(env, directory=OUTPUT):
    """Only fixed profile, scope, generation and new/resume mode enter the process."""
    mode = env.get("EAS_OBSERVATION_MODE")
    if mode not in ("new", "resume"):
        raise ObservationError("invalid_observation")
    profile = env.get("EAS_OBSERVATION_PROFILE", "opa")
    if profile not in ("opa", "opa-spire"):
        raise ObservationError("invalid_observation")
    register = opa_registration if profile == "opa" else identity_registration
    reg = register(env.get("EAS_OBSERVATION_SCOPE"), env.get("EAS_OBSERVATION_GENERATION"))
    return SnapshotWriter(directory, reg, resume=mode == "resume", now=utc_now())


def main():
    # Even operator misconfiguration must not run the collector as root.
    if not hasattr(os, "getuid") or os.getuid() == 0 or os.getgid() == 0:
        print("collector_requires_nonroot", flush=True)
        return 1
    try:
        writer = configured_writer(os.environ)
        asyncio.run(collect(writer))
    except (ObservationError, OSError):
        print("collector_observation_failed", flush=True)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
