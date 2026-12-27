"""H04.2b2 local-only model ingress and fixed LiteLLM-shaped transport.

This callable is deliberately not registered in the dashboard or deployed
by default. Only trusted host construction chooses config, store, port and
gateway credential. Actual pinned LiteLLM/container qualification is later.
"""
import asyncio
import json
import re

import httpx

from dashboard.backend.model_approval import ApprovalStore, _TOKEN, _valid_config
from dashboard.backend.model_gateway_contract import GatewayConfig
from dashboard.backend.model_provider import (
    FIXTURE_TEXT, MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES, ProviderRequest, ProviderResponse,
)

INVOKE_PATH = b"/v1/model/invoke"
GATEWAY_CHAT_PATH = "/v1/chat/completions"
BODY_TIMEOUT_SECONDS = 3
MAX_INFLIGHT = 8
_GATEWAY_KEY = re.compile(rb"sk-[A-Za-z0-9_-]{43}")
_JSON_TYPES = (b"application/json", b"application/json; charset=utf-8")


class ModelTransportError(ValueError):
    """Fixed diagnostic only; never retain provider exception or body."""


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ModelTransportError("gateway_response_denied")
        obj[key] = value
    return obj


class _FixedTransport:
    """Internal shared bounded protocol; concrete adapters fix the destination."""

    _accepts_config = staticmethod(_valid_config)
    _key_pattern = _GATEWAY_KEY

    def __init__(self, config: GatewayConfig, service_key: bytes, *, url: str):
        if not self._accepts_config(config):
            raise ModelTransportError("fixture_config_denied")
        if type(service_key) is not bytes or not self._key_pattern.fullmatch(service_key):
            raise ModelTransportError("gateway_credential_denied")
        self._config = config
        self._route = config.routes[0]
        self._url = url
        self._key = service_key

    def _wire_model(self):
        return self._route.model

    def _encode(self, request: ProviderRequest):
        if (not isinstance(request, ProviderRequest)
                or (request.scope_id, request.generation, request.route_id, request.model, request.gateway)
                != (self._config.scope_id, self._config.generation, self._route.route_id, self._route.model, self._config.gateway)
                or type(request.prompt) is not str or len(request.prompt) > MAX_REQUEST_BYTES
                or type(request.max_output_tokens) is not int
                or not 1 <= request.max_output_tokens <= self._route.limits.max_output_tokens
                or request.timeout_seconds != self._route.limits.timeout_seconds):
            raise ModelTransportError("fixture_dispatch_denied")
        try:
            size = len(request.prompt.encode("utf-8"))
            body = json.dumps({
                "model": self._wire_model(),
                "messages": [{"role": "user", "content": request.prompt}],
                "max_tokens": request.max_output_tokens,
                "stream": False,
            }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except UnicodeError:
            raise ModelTransportError("fixture_dispatch_denied") from None
        if not 1 <= size <= self._route.limits.max_input_tokens or len(body) > MAX_REQUEST_BYTES:
            raise ModelTransportError("fixture_dispatch_denied")
        return body, size

    @staticmethod
    def _decode(raw, request, input_units):
        """Validate deterministic synthetic response, not actual LLM output."""
        expected = FIXTURE_TEXT[:request.max_output_tokens]
        output_units = len(expected)
        try:
            obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
            required = {"id", "object", "created", "model", "choices", "usage"}
            if (type(obj) is not dict or not required <= obj.keys()
                    or set(obj) - (required | {"system_fingerprint", "service_tier"})
                    or any(obj.get(k) is not None for k in ("system_fingerprint", "service_tier"))
                    or type(obj["id"]) is not str
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", obj["id"])
                    or obj["object"] != "chat.completion"
                    or type(obj["created"]) is not int or obj["created"] < 0
                    or obj["model"] != request.model
                    or type(obj["choices"]) is not list or len(obj["choices"]) != 1):
                raise ModelTransportError("gateway_response_denied")
            choice = obj["choices"][0]
            fields = {"index", "message", "finish_reason"}
            if (type(choice) is not dict or not fields <= choice.keys()
                    or set(choice) - (fields | {"logprobs"})
                    or choice.get("logprobs") is not None
                    or type(choice["index"]) is not int or choice["index"] != 0
                    or choice["finish_reason"] != ("stop" if output_units < request.max_output_tokens else "length")):
                raise ModelTransportError("gateway_response_denied")
            message = choice["message"]
            optional = {"tool_calls", "function_call", "refusal", "audio"}
            if (type(message) is not dict or not {"role", "content"} <= message.keys()
                    or set(message) - ({"role", "content"} | optional)
                    or any(message.get(k) is not None for k in optional)
                    or message["role"] != "assistant" or message["content"] != expected):
                raise ModelTransportError("gateway_response_denied")
            usage = obj["usage"]
            expected_usage = {"prompt_tokens": input_units, "completion_tokens": output_units,
                              "total_tokens": input_units + output_units}
            if (type(usage) is not dict or usage.keys() != expected_usage.keys()
                    or any(type(usage[k]) is not int or usage[k] != v for k, v in expected_usage.items())):
                raise ModelTransportError("gateway_response_denied")
            return ProviderResponse(expected, input_units, output_units)
        except (ValueError, RecursionError):
            raise ModelTransportError("gateway_response_denied") from None

    @staticmethod
    async def _read_response(response, limit=MAX_RESPONSE_BYTES):
        if (response.headers.get_list("content-type") not in
                [["application/json"], ["application/json; charset=utf-8"]]
                or response.headers.get_list("content-encoding") not in ([], ["identity"])):
            raise ModelTransportError("gateway_response_denied")
        lengths = response.headers.get_list("content-length")
        if lengths and (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,6}", lengths[0])
                        or not 1 <= int(lengths[0]) <= limit):
            raise ModelTransportError("gateway_response_denied")
        raw = bytearray()
        async for chunk in response.aiter_raw():
            if len(raw) + len(chunk) > limit:
                raise ModelTransportError("gateway_response_denied")
            raw.extend(chunk)
        if lengths and len(raw) != int(lengths[0]):
            raise ModelTransportError("gateway_response_denied")
        return bytes(raw)

    async def dispatch(self, request: ProviderRequest) -> ProviderResponse:
        body, input_units = self._encode(request)
        try:
            # asyncio deadline covers connection, response headers and the
            # entire streamed raw response, not just idle socket timeouts.
            async with asyncio.timeout(request.timeout_seconds):
                async with httpx.AsyncClient(
                    transport=httpx.AsyncHTTPTransport(retries=0, trust_env=False),
                    trust_env=False, follow_redirects=False, timeout=request.timeout_seconds,
                ) as client:
                    async with client.stream("POST", self._url, content=body, headers={
                        "authorization": b"Bearer " + self._key,
                        "content-type": "application/json",
                        "accept": "application/json", "accept-encoding": "identity",
                    }) as response:
                        if response.status_code != 200:
                            raise ModelTransportError("gateway_response_denied")
                        raw = await self._read_response(response)
                        return self._decode(raw, request, input_units)
        except ModelTransportError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            raise ModelTransportError("gateway_timeout") from None
        except (httpx.HTTPError, OSError, ValueError):
            raise ModelTransportError("gateway_unavailable") from None


class LocalLiteLLMTransport(_FixedTransport):
    """Host-only synthetic protocol; never used for container destinations."""

    def __init__(self, config: GatewayConfig, port: int, service_key: bytes):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ModelTransportError("gateway_destination_denied")
        super().__init__(config, service_key, url=f"http://127.0.0.1:{port}{GATEWAY_CHAT_PATH}")


_STATUS = {
    "model_disabled": 404, "fixture_config_denied": 403, "identity_or_scope_denied": 401,
    "generation_denied": 403, "route_denied": 403, "call_limits_denied": 400,
    "invalid_request": 400, "budget_denied": 429, "authority_unavailable": 503,
    "fixture_dispatch_denied": 502, "gateway_response_denied": 502,
    "gateway_unavailable": 502, "gateway_timeout": 504,
}


class LocalModelIngress:
    """Bounded local ASGI ingress, constructed only by the trusted owner."""

    def __init__(self, config: GatewayConfig, store: ApprovalStore, *, gateway_port: int, gateway_key: bytes):
        self._configure(config, store, LocalLiteLLMTransport(config, gateway_port, gateway_key))

    def _configure(self, config, store, transport):
        self._config = config
        self._store = store
        self._transport = transport
        self._inflight = 0

    @staticmethod
    async def _reply(send, status, body):
        raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode("ascii")),
            (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
        ]})
        await send({"type": "http.response.body", "body": raw})

    @staticmethod
    async def _read(receive, length):
        body = bytearray()
        async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
            while True:
                message = await receive()
                if message["type"] != "http.request":
                    raise ModelTransportError("invalid_request")
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > length:
                    raise ModelTransportError("invalid_request")
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
        if len(body) != length:
            raise ModelTransportError("invalid_request")
        return bytes(body)

    async def _deny(self, send, reason, status=None):
        await self._reply(send, status or _STATUS.get(reason, 503), {"outcome": reason})

    def _release_after_admission(self, task):
        self._inflight -= 1
        if not task.cancelled():
            task.exception()

    @staticmethod
    def _boundary(scope):
        headers = scope.get("headers", [])
        client, server = scope.get("client"), scope.get("server")
        hosts = [v for k, v in headers if k == b"host"]
        return (bool(client and server) and client[0] == "127.0.0.1" and server[0] == "127.0.0.1"
                and hosts == [f"127.0.0.1:{server[1]}".encode("ascii")]
                and not any(k in (b"origin", b"forwarded", b"x-forwarded-for", b"x-forwarded-host",
                                  b"x-forwarded-proto") for k, _ in headers))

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
        headers = scope.get("headers", [])
        if not self._boundary(scope):
            await self._deny(send, "local_boundary_denied", 403)
            return
        if scope.get("raw_path") != INVOKE_PATH or scope["method"] != "POST" or scope.get("query_string"):
            await self._deny(send, "not_found", 404)
            return
        auth = [v for k, v in headers if k == b"authorization"]
        if len(auth) != 1 or len(auth[0]) != 50:
            await self._deny(send, "identity_or_scope_denied")
            return
        try:
            authorization = auth[0].decode("ascii")
        except UnicodeError:
            await self._deny(send, "identity_or_scope_denied")
            return
        if not _TOKEN.fullmatch(authorization):
            await self._deny(send, "identity_or_scope_denied")
            return
        lengths = [v for k, v in headers if k == b"content-length"]
        content_types = [v for k, v in headers if k == b"content-type"]
        if (len(lengths) != 1 or not re.fullmatch(rb"[0-9]{1,6}", lengths[0])
                or len(content_types) != 1 or content_types[0].lower() not in _JSON_TYPES
                or any(k in (b"transfer-encoding", b"content-encoding") for k, _ in headers)):
            await self._deny(send, "invalid_request")
            return
        length = int(lengths[0])
        if not 1 <= length <= MAX_REQUEST_BYTES:
            await self._deny(send, "invalid_request", 413)
            return
        # No unbounded waiting queue; per event-loop/worker concurrency cap.
        if self._inflight >= MAX_INFLIGHT:
            await self._deny(send, "ingress_busy", 503)
            return
        self._inflight += 1
        release = True
        try:
            try:
                body = await self._read(receive, length)
            except TimeoutError:
                await self._deny(send, "request_timeout", 408)
                return
            except ModelTransportError:
                await self._deny(send, "invalid_request")
                return
            # SQLite authority has a bounded lock timeout. Keep the transaction
            # off the network event loop; cancellation may conservatively consume
            # a reservation, never cause a second dispatch.
            task = asyncio.create_task(asyncio.to_thread(self._store._prepare, self._config, body, authorization))
            try:
                prepared = await asyncio.shield(task)
            except asyncio.CancelledError:
                # Keep capacity reserved until the authority thread actually exits.
                release = False
                task.add_done_callback(self._release_after_admission)
                raise
            if prepared.request is None:
                await self._deny(send, prepared.outcome if prepared.outcome in _STATUS else "authority_unavailable")
                return
            try:
                response = await self._transport.dispatch(prepared.request)
            except ModelTransportError as error:
                await self._deny(send, str(error) if str(error) in _STATUS else "gateway_unavailable")
                return
            await self._reply(send, 200, {"outcome": "synthetic_response", "response": {
                "text": response.text, "input_units": response.input_tokens,
                "output_units": response.output_tokens,
            }})
        finally:
            if release:
                self._inflight -= 1
