"""Shared fail-closed record handler for Lab 01 and the isolated Sandbox."""
from collections.abc import Callable
import json
import logging
import time
import uuid

from fastapi import HTTPException
import httpx


async def enforce_record(
    record_id: str, method: str, authorization: str | None, *,
    authenticate: Callable[[str], str], client: httpx.AsyncClient,
    registry_url: str, opa_url: str,
):
    trace_id = str(uuid.uuid4())
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    try:
        agent_id = authenticate(authorization[7:])
        if not agent_id:
            raise ValueError("No client identity")
    except Exception as error:
        logging.warning("authentication_failed trace_id=%s reason=%s", trace_id, type(error).__name__)
        raise HTTPException(401, "Invalid token") from None

    action = "records:read" if method == "GET" else "records:delete"
    try:
        registry = await client.get(f"{registry_url}/internal/agents/{agent_id}")
        if registry.status_code != 404:
            registry.raise_for_status()
        registered = registry.status_code == 200
        lifecycle = registry.json()["lifecycle"] if registered else "unknown"
        decision = await client.post(opa_url, json={"input": {
            "identity_valid": True,
            "registered": registered,
            "lifecycle": lifecycle,
            "action": action,
            "resource": "synthetic-customer-records",
        }})
        decision.raise_for_status()
        allowed = decision.json().get("result") is True
    except Exception as error:
        logging.error("policy_dependency_failure trace_id=%s error=%s", trace_id, type(error).__name__)
        raise HTTPException(503, "Authorization unavailable; denied") from None

    logging.info("audit=%s", json.dumps({
        "trace_id": trace_id, "agent_id": agent_id, "action": action,
        "record_id": record_id, "lifecycle": lifecycle, "allowed": allowed, "timestamp": int(time.time()),
    }))
    if not allowed:
        raise HTTPException(403, "Denied by policy")
    return {"record_id": record_id, "customer": "Synthetic Customer", "classification": "DEMO", "trace_id": trace_id}
