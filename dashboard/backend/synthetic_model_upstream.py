"""Private synthetic OpenAI-style upstream, not agent ingress.

No app registration or deployment by default. The host constructs the
ASGI callable with an approved synthetic route and a separate service key.
Actual agent identity, lifecycle, policy, budget and routing enforcement
must happen *before* the selected gateway; the service key establishes none of them.
"""
import asyncio
import hmac
import json
import re
import time
from uuid import uuid4

from dashboard.backend.model_gateway_contract import GatewayConfig
from dashboard.backend.model_provider import (
    FixtureError, MAX_REQUEST_BYTES, ProviderRequest, SyntheticModelBackend,
)

BODY_TIMEOUT_SECONDS = 3
CHAT_PATH = b"/v1/chat/completions"
READY_PATH = b"/health/readiness"
_KEY = re.compile(rb"[A-Za-z0-9_-]{32,128}")


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise FixtureError("invalid_request")
        value[key] = item
    return value


class SyntheticUpstream:
    """Single scoped synthetic route; a narrow provider-side service interface."""

    @staticmethod
    def _validate_config(config: GatewayConfig):
        if (config.gateway != "litellm" or len(config.routes) != 1
                or config.routes[0].upstream != "synthetic"
                or config.routes[0].endpoint is not None
                or config.routes[0].credential_ref is not None
                or config.routes[0].allow_real_calls is not False
                or config.routes[0].limits.max_cost_cents != 0):
            raise FixtureError("fixture_config_denied")

    def __init__(self, config: GatewayConfig, service_key: bytes):
        self._validate_config(config)
        if type(service_key) is not bytes or not _KEY.fullmatch(service_key):
            raise FixtureError("invalid_service_credential")
        self._config = config
        self._route = config.routes[0]
        self._authorization = b"Bearer " + service_key
        self._backend = SyntheticModelBackend(config)

    def request_count(self) -> int:
        """Trusted local inspection only; no network counter/admin endpoint."""
        return self._backend.request_count(self._route.route_id)

    @staticmethod
    async def _reply(send, status, value):
        body = json.dumps(value, separators=(",", ":")).encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"),
            (b"x-content-type-options", b"nosniff"),
        ]})
        await send({"type": "http.response.body", "body": body})

    async def _error(self, send, status, code):
        await self._reply(send, status, {"error": {"message": code, "type": code, "code": code}})

    @staticmethod
    async def _read(receive, length):
        body = bytearray()
        async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
            while True:
                message = await receive()
                if message["type"] != "http.request":
                    raise FixtureError("invalid_request")
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > min(length, MAX_REQUEST_BYTES):
                    raise FixtureError("invalid_request")
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
        if len(body) != length:
            raise FixtureError("invalid_request")
        return bytes(body)

    def _parse(self, body):
        try:
            obj = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
            if type(obj) is not dict or not {"model", "messages"} <= obj.keys():
                raise FixtureError("invalid_request")
            # Accept exactly one of the two common OpenAI output-limit names.
            limits = {"max_tokens", "max_completion_tokens"} & obj.keys()
            if (len(limits) != 1 or set(obj) - {"model", "messages", "stream", *limits}
                    or obj.get("stream", False) is not False
                    or obj["model"] != self._route.model):
                raise FixtureError("invalid_request")
            limit = obj[next(iter(limits))]
            messages = obj["messages"]
            if (type(messages) is not list or len(messages) != 1
                    or type(messages[0]) is not dict
                    or set(messages[0]) != {"role", "content"}
                    or messages[0]["role"] != "user"
                    or type(messages[0]["content"]) is not str
                    or type(limit) is not int):
                raise FixtureError("invalid_request")
            return ProviderRequest(self._config.scope_id, self._config.generation,
                                   self._route.route_id, self._route.model,
                                   messages[0]["content"], limit,
                                   self._route.limits.timeout_seconds, self._config.gateway)
        except (ValueError, RecursionError):
            raise FixtureError("invalid_request") from None

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return
        raw_path = scope.get("raw_path", b"")
        if scope.get("query_string"):
            await self._error(send, 404, "not_found")
            return
        if raw_path == READY_PATH and scope["method"] == "GET":
            # Readiness is not a model request or control assertion.
            await self._reply(send, 200, {"status": "ready"})
            return
        if raw_path != CHAT_PATH or scope["method"] != "POST":
            await self._error(send, 404, "not_found")
            return
        headers = scope.get("headers", [])
        auth = [v for k, v in headers if k == b"authorization"]
        if len(auth) != 1 or len(auth[0]) > 135 or not hmac.compare_digest(auth[0], self._authorization):
            await self._error(send, 401, "service_unauthorized")
            return
        content_type = [v for k, v in headers if k == b"content-type"]
        lengths = [v for k, v in headers if k == b"content-length"]
        if (len(content_type) != 1 or content_type[0].lower() not in
                (b"application/json", b"application/json; charset=utf-8")
                or len(lengths) != 1 or not re.fullmatch(rb"[0-9]{1,6}", lengths[0])
                or any(k in (b"transfer-encoding", b"content-encoding") for k, _ in headers)):
            await self._error(send, 400, "invalid_request")
            return
        length = int(lengths[0])
        if not 1 <= length <= MAX_REQUEST_BYTES:
            await self._error(send, 413, "invalid_request")
            return
        try:
            request = self._parse(await self._read(receive, length))
            result = self._backend.dispatch(request)
        except TimeoutError:
            await self._error(send, 408, "request_timeout")
            return
        except FixtureError:
            await self._error(send, 400, "invalid_request")
            return
        # OpenAI-shaped synthetic output; usage represents fixture byte units,
        # not measured real-provider token counts or billing.
        await self._reply(send, 200, {
            "id": "chatcmpl-fixture-" + uuid4().hex,
            "object": "chat.completion", "created": int(time.time()),
            "model": self._route.model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": result.text},
                         "finish_reason": "stop" if result.output_tokens < request.max_output_tokens
                         else "length"}],
            "usage": {"prompt_tokens": result.input_tokens,
                      "completion_tokens": result.output_tokens,
                      "total_tokens": result.input_tokens + result.output_tokens},
        })
