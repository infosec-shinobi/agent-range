# ADR-044 — Local bounded model ingress and fixed gateway transport

Status: Implemented as a local synthetic fixture (H04.2b2), deployed qualification pending.

## Decision

Keep the default no-model path untouched. Trusted host construction alone
selects the exact approved synthetic LiteLLM configuration, approval store,
literal IPv4 loopback gateway port and separate service credential. The ASGI
callable is not mounted on the dashboard, started by default, or a production
deployment entry point. Its only agent operation is POST /v1/model/invoke;
a workload bearer credential authenticates through ADR-043. No admin,
prepared-request, model selection, provider credential, routing or budget
override API is exposed. The loopback listener must disable proxy headers,
access logging and WebSocket upgrades; local peer/server and exact Host
are checked, and Origin and forwarded identity headers are rejected.

A request with exactly one credential and bounded JSON body is admitted
through the existing transactional authority before any dispatch. The
authority independently checks workload identity, scope/generation, active
lifecycle, route policy and conservative request/byte-unit reservation.
The ingress uses a three-second total body deadline, explicit Content-Length,
no compression/chunked input, and eight concurrent admitted/body-reading
requests per worker, without a waiting queue. A cancelled admission holds
its slot until the SQLite worker completes; a consumed reservation is not
refunded and the cancelled admission cannot dispatch.

The fixed HTTP adapter uses only 127.0.0.1 and the trusted port at
/v1/chat/completions, no environment proxies, redirects, retries or provider
fallback. It transmits only the fixed model, user prompt, output limit,
non-streaming flag and a distinct service bearer (never the workload
credential). The configured deadline covers the entire exchange, with
bounded raw response bytes, no response compression, strict JSON fields,
fixed synthetic content and independently calculated UTF-8 byte units.
No tools or arbitrary provider response metadata is returned. Ambiguous
failure consumes the reservation; the agent sees only normalized text and
usage or a bounded diagnostic, never raw provider errors, credentials,
headers or endpoints.

## Evidence and limitations

Actual loopback Uvicorn tests exercise a separate gateway-shaped ASGI
stand-in and the existing private synthetic upstream. They demonstrate
positive and negative HTTP effects, credential distinction, durable ledger
effects, no retries/redirect/proxy use, malformed/oversized responses,
total deadlines, and cancellation/concurrency boundaries. They are not
evidence of actual LiteLLM protocol compatibility, image execution,
platform ACLs, deployment isolation, OIDC/OPA integration or real metering.
No new dependency, Compose service, external model or paid call is added.

H04.2c must establish a digest-pinned opt-in profile with protected
credential provisioning and separately qualified fixed internal service
addressing (do not repurpose the loopback adapter for arbitrary endpoints),
separate networks and restricted reachability, readiness observations,
and protected generation lifecycle/storage. H04.2d must qualify the exact
image, real gateway translation, adversaries and outages, independent
dispatch effects, advisory review, telemetry and cleanup. The actual
deployment must not rely on loopback Host checks as its isolation mechanism.
