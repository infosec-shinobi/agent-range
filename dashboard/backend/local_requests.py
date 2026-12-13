"""Browser origin checks for local dashboard mutations."""
from fastapi import Request

ORIGINS = frozenset({
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8090",
    "http://localhost:8090",
})


def is_local_json_action(request: Request, action: str) -> bool:
    return (
        request.headers.get("origin") in ORIGINS
        and request.headers.get("x-eas-action") == action
        and request.headers.get("content-type", "").split(";")[0].strip().lower() == "application/json"
    )
