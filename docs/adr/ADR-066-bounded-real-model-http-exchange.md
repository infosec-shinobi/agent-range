# ADR-066 — Bounded same-peer real-model HTTP exchange

**Status:** Accepted (H04.4d2a private transport component; controlled local
HTTP/TLS fixtures). No provider integration, authority grant or live
qualification. [ADR-067](ADR-067-joined-controlled-real-execution.md) joins the controlled local execution and settlement; H04.4d2b2 owns actual reviewed provider enablement.

## Decision

Separate the narrow wire exchange from authorization and metering integration.
The private helper accepts a caller-owned, already verified connection and
the exact canonical prepared request from ADR-065. It does not open sockets,
choose a destination, read a secret, register a provider, or expose an agent
endpoint. It emits one fixed HTTP/1.1 POST, exact body bytes and Content-Length,
approved authority and path, JSON content type, identity encoding and
Connection: close. Only a validated bearer may be framed, and only for TLS.
No ambient headers, proxy, redirect, retry, compression or fallback.

The ADR-064 numeric connection helper accepts a shared absolute monotonic
deadline, capped by the approved timeout, and rejects expired deadlines
before creating a socket. The caller must use the same route-bounded deadline
for connection, handshake, send and receive, and close on every exit.
TLS ragged EOF is not silently converted into clean closure. The exchange
sets remaining time before every blocking I/O and never renews the deadline.

Accept only a single HTTP/1.1 200 response, at most 16 KiB of headers and 64
unique syntactically valid header names, JSON content type (optionally UTF-8),
a canonical decimal Content-Length in the existing 128 KiB body limit, and
exact body length followed by EOF on the requested closed connection. Reject
duplicate headers, malformed or oversized framing, compression, chunking,
trailers, upgrades, redirects, interim responses, truncation, excess bytes,
and connections that do not close on time. The narrow subset intentionally
may reject otherwise legitimate HTTP servers or provider responses; do not
broaden it without independent review of parsing and billing semantics.

Return only untrusted body bytes to the private caller. Failure diagnostics
are fixed and omit prompts, credentials, headers, destinations and response
content. The component is not a public response release or evidence of provider
usage. A caller must retain full reservation on uncertain exchanges and
never retry an attempt, even if no response is available.

## Consequences and acceptance

Controlled local peer fixtures independently observe exact request bytes on
one loopback TCP and one reviewed TLS connection with a disposable bearer;
DNS is forbidden. Eleven new tests exercise fixed framing, no plaintext
credentials, malformed headers, absolute deadline, suppressed retry,
expired connection and actual TCP/TLS exchange. No public provider network
or owner key was used. OpenSSL is required only for the disposable TLS test;
it skips if unavailable. Host OS or registered container egress and actual
provider compatibility remain unqualified.

H04.4d2b must atomically join credential and peer claims to the exact
authorized pending reservation, reject previous standalone claims/probes,
use independently reviewed actual input-token and pricing semantics, and
revalidate active authority immediately before sending. It must settle
validated usage durably before releasing any text, retain uncertainty and
freeze scope on over-bound usage. No adapter may treat this private helper
as permission to dispatch. Real provider and registered deployment acceptance
remain separately opt-in; offline operation without an LLM is unchanged.
