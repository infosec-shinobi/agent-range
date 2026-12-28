# ADR-064 — Fixed real-model destination and TLS peer boundary

**Status:** Accepted (H04.4c2 local peer implementation). H04.4c complete
locally. The pure protocol contract is implemented in [ADR-065](ADR-065-reviewed-real-model-protocol.md); the private transport component is implemented in [ADR-066](ADR-066-bounded-real-model-http-exchange.md); durable dispatch correlation and independent
registered/live qualification remain H04.4d2b/e. No provider request or
paid inference is enabled.

## Decision

Extend the private authority and resolver in
[ADR-063](ADR-063-scoped-real-model-credentials.md) with an explicitly
registered host-reviewed numerical destination per scope, generation
and route. The private DestinationReview binds the exact real approval
digest, route ID, canonical numeric address and SHA-256 of explicit
reviewed CA PEM bytes (null only for permitted plaintext loopback).
Review selection is trusted operator work, not an agent-supplied IP,
DNS answer, URL, proxy or transport setting. No automatic address
discovery: an operator must independently review the actual address
and trust anchors. Changing the address or CA requires a fresh reviewed
generation; registration is idempotent only for the exact digest.
The approved endpoint independently fixes the scheme, hostname, port,
base path and protocol; the derived path is base + /chat/completions.
No HTTP request is constructed or sent in this increment.

Explicit v5 -> v6 migration adds protected real_destinations and
real_peer_attempts tables, preserving all existing authority and
budget state. Persist only review digests and scope/generation/route
or reservation ID. No raw endpoint, IP, CA, key, payload or response.
Older binaries deny v6; new synthetic consumers support v1–v6.
Missing/incompatible tables or downgrade with tables present denies.
No implicit migration, reset or approval. Actual registered deployment
migration is unqualified.

### Address and transport boundary

Commercial TLS destinations must be global unicast; reject non-global,
multicast, reserved, unspecified, loopback, link-local, IPv4-mapped
IPv6 and restricted IPv6 transition/special ranges. Explicitly deny
known cloud metadata/platform addresses including IPv6 ULA metadata.
This is a conservative initial policy, not an exhaustive cloud-specific
metadata inventory or substitute for OS/network egress enforcement.
DIY HTTPS may additionally use an exact literal matching RFC1918,
ULA or loopback IP. A DNS hostname cannot select a private address;
an IP-literal endpoint must match its reviewed destination exactly.
Link-local/metadata and ambiguous numeric host spellings deny.
Plaintext HTTP is restricted to exact literal loopback DIY with no
credential reference. No credential-bearing HTTP; no private DNS
fallback. Named public endpoints require an explicitly reviewed
public numeric address. No runtime DNS or second resolution, no
implicit proxy or alternate IP, no redirect handling or automatic
retry. Dynamic provider addresses require explicit review/rotation.

Use a single AF_INET/AF_INET6 TCP socket connected directly to the
reviewed numeric IP and fixed port; verify actual getpeername address
and port before/after TLS. No socket.create_connection or URL client
that may resolve or redirect. TLS uses explicit SSLContext,
CERT_REQUIRED, hostname verification (SAN, not common name fallback),
TLS 1.2 minimum and exactly the reviewed CA PEM bytes by digest;
no ambient system/SSL_CERT_FILE fallback, no TLS keylog setting, no
insecure certificate bypass. The original endpoint hostname is the
TLS server_hostname (IP SAN for literal endpoints). Bounded connect/
handshake timeout shares the approved timeout budget. SNI/handshake
traffic is the only TLS traffic in the controlled probe. No application
bytes, Authorization header or model prompt are sent.

### One-time peer observation

Host-only RealDestinationStore.probe requires exact committed pending
reservation, raw request digest, registered review, current active
approval, workload credential, live identity, exact independent policy,
H03 limits and no scope incident or settlement. Verify every reservation
field against durable row. A unique peer attempt commits under the
authority write lock before opening any socket. It is consumed even
if connection or TLS fails; no retry, refund or fallback. Prior
credential claim denies a peer-only probe; a prior peer-only attempt
denies credential resolution. This deliberately prevents a closed
probe from being reused as a dispatch grant. The actual peer is closed
immediately; no application bytes are sent. A positive probe result
is an observation of this peer on this connection, not proof of
provider availability, authorization, billing or future TLS identity.
A committed attempt cannot be recalled after revocation; protocol
integration must revalidate and use one actual connection for the
approved request, not probe then reconnect. H04.4d must implement an
atomic one-attempt orchestration of destination, credential claim,
same verified socket, and usage correlation, rather than treating
either c1 or c2 result as a transferable capability.

### Evidence and validation

Fixed real_peer_probe event reports only outcome, peer state
(tls_verified / plaintext_loopback / not_confirmed), dispatch_state
not_executed and qualification not_assessed. No addresses, hostnames,
certificates, secret references, paths, IDs, prompts or raw diagnostics.
Actual local loopback TCP and disposable TLS fixtures exercise a
trusted IP SAN, wrong SAN and wrong CA, zero application bytes,
no DNS/proxy fallback, exact immutable review, special/private
address denial, no credential claim after probe, per-reservation
concurrency, fail-closed auth/revoke/incident/settlement and downgrade.
OpenSSL is used only for disposable test certificates; that test skips
where unavailable. Actual named public provider TLS, public address
inventory and DNS/egress observation, certificate rotation, Windows
private credentials, OS-level network policy, Docker/Desktop runtime
and actual provider protocol/billing qualification remain open.
No external provider access or paid calls were used.

H04.4c1 exact hosted 52218346348 passed all six required jobs including
both Windows shells. Prior intermittent Windows fixture errors remain
open, no root-cause claim; macOS advisory nonblocking until review.
