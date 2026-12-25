"""H02.2: fixed OPA health adapter and single-writer sampler.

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
    return Registration(scope, generation, frozenset(("opa",)), frozenset(), frozenset(("opa",)))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


async def probe_opa(*, transport=None):
    """Bound total request time, body size and output to a normalized sample."""
    start = time.monotonic()
    code = None

    def result(state, reason, status):
        return Sample("opa", utc_now(), state, reason,
                      min(3000, max(0, int((time.monotonic() - start) * 1000))), status)

    try:
        async with asyncio.timeout(DEADLINE):
            # A fresh client avoids retaining cookies or other server state.
            async with httpx.AsyncClient(
                timeout=DEADLINE, trust_env=False, follow_redirects=False,
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
                transport=transport,
            ) as client:
                async with client.stream("GET", OPA_URL, headers={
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
                        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
                    except (ValueError, RecursionError):
                        return result("unknown", "invalid_response", code)
                    if code == 200 and data == {}:
                        return result("available", "expected_response", code)
                    if (code == 500 and isinstance(data, dict) and data.keys() == {"error"}
                        and isinstance(data["error"], str) and data["error"] in OPA_FAILURES):
                        return result("unavailable", "not_ready", code)
                    return result("unknown", "invalid_response", code)
    except (TimeoutError, httpx.TimeoutException):
        # v1 timeout observations deliberately omit HTTP status.
        return result("unavailable", "timeout", None)
    except (httpx.ConnectError, httpx.NetworkError):
        if code is None:
            return result("unavailable", "connection_failed", None)
        return result("unknown", "invalid_response", code)
    except httpx.RequestError:
        return result("unknown", "invalid_response", code)


async def collect(writer, *, probe=probe_opa, sleep=asyncio.sleep, monotonic=time.monotonic):
    """One sequential probe per 10-second start interval, never overlapping.

    Writer errors terminate the process; a damaged prior generation is not reset.
    A long iteration skips the missed interval rather than starting a catch-up burst.
    """
    if writer.registration.adapters != frozenset(("opa",)):
        raise ObservationError("invalid_observation")
    while True:
        started = monotonic()
        sample = await probe()
        writer.publish([sample], utc_now())
        await sleep(max(0.0, INTERVAL - (monotonic() - started)) or INTERVAL)


def configured_writer(env, directory=OUTPUT):
    """Only scope, generation and explicit new/resume mode enter the process."""
    mode = env.get("EAS_OBSERVATION_MODE")
    if mode not in ("new", "resume"):
        raise ObservationError("invalid_observation")
    reg = opa_registration(env.get("EAS_OBSERVATION_SCOPE"), env.get("EAS_OBSERVATION_GENERATION"))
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
