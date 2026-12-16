"""Expose only reviewed Free Lab requests to the experiment network."""
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re

MAX_RESPONSE_BYTES = 65536


@dataclass(frozen=True)
class Route:
    service: str
    port: int
    path: str
    fields: tuple[str, ...] = ()
    bearer: bool = False


ROUTES = {
    "/registry/health": Route("registry", 8000, "/health"),
    "/opa/health": Route("opa", 8181, "/health"),
    "/keycloak/discovery": Route(
        "keycloak", 8080, "/realms/agent-lab/.well-known/openid-configuration", ("issuer", "jwks_uri")
    ),
    "/gateway/health": Route("gateway", 8000, "/health"),
    "/gateway/record": Route(
        "gateway", 8000, "/tools/records/001", ("record_id", "customer", "classification", "trace_id"), bearer=True
    ),
}


def relay(route: Route, bearer: str | None) -> tuple[int, dict]:
    # This client uses a fixed service name and path. It never follows redirects.
    client = HTTPConnection(route.service, route.port, timeout=4)
    try:
        headers = {"Accept": "application/json"}
        if bearer is not None:
            headers["Authorization"] = bearer
        client.request("GET", route.path, headers=headers)
        response = client.getresponse()
        if route.bearer and response.status in (401, 403):
            return response.status, {"service": route.service, "status": response.status}
        if response.status != 200:
            return 503, {"service": route.service, "error": "Service unavailable"}
        body = {"service": route.service, "status": 200}
        if route.fields:
            payload = response.read(MAX_RESPONSE_BYTES + 1)
            if len(payload) > MAX_RESPONSE_BYTES:
                raise ValueError("Response too large")
            value = json.loads(payload)
            if not isinstance(value, dict) or any(not isinstance(value.get(field), str) for field in route.fields):
                raise ValueError("Invalid service response")
            body.update((field, value[field]) for field in route.fields)
        return 200, body
    except (OSError, HTTPException, ValueError, RecursionError):
        return 503, {"service": route.service, "error": "Service unavailable"}
    finally:
        client.close()


class ExperimentAccess(HTTPServer):
    def __init__(self, address: tuple[str, int], enabled: set[str]):
        self.enabled = frozenset(enabled)
        super().__init__(address, RequestHandler)


class RequestHandler(BaseHTTPRequestHandler):
    server: ExperimentAccess

    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, format, *args):
        # Keep user input and credentials out of the relay logs.
        pass

    def respond(self, status: int, content: dict):
        body = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        route = ROUTES.get(self.path)
        if not route or route.service not in self.server.enabled:
            self.respond(404, {"error": "Route is unavailable in this environment"})
            return
        if self.headers.get_all("Transfer-Encoding") or self.headers.get_all("Content-Length", []) not in ([], ["0"]):
            self.respond(400, {"error": "Request bodies are unsupported"})
            return
        bearer = None
        if route.bearer:
            values = self.headers.get_all("Authorization", [])
            if len(values) > 1 or (values and not re.fullmatch(r"Bearer [A-Za-z0-9_.-]{1,8192}", values[0])):
                self.respond(400, {"error": "Invalid bearer header"})
                return
            bearer = values[0] if values else None
        self.respond(*relay(route, bearer))

    def reject_method(self):
        self.respond(405, {"error": "Use GET"})

    do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_CONNECT = do_TRACE = reject_method


if __name__ == "__main__":
    with ExperimentAccess(("0.0.0.0", 8080), set(os.getenv("ENABLED_SERVICES", "").split(","))) as server:
        server.serve_forever()
