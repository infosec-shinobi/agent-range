"""H04.4d2a: private bounded HTTP/1.1 exchange on an already verified peer.

Not an adapter or dispatch grant. Only the future joined durable authority may
call this with real data; there is no socket creation, ingress or provider
registration here. All uncertain exchanges must retain the reservation.
"""
import hashlib
import ipaddress
import re
import time

from dashboard.backend.real_model_credentials import _valid_bearer
from dashboard.backend.real_model_destination import _Peer
from dashboard.backend.real_model_protocol import (
    MAX_WIRE_REQUEST_BYTES, MAX_WIRE_RESPONSE_BYTES, PreparedRequest,
)

MAX_HEADER_BYTES = 16_384
MAX_HEADER_COUNT = 64
_HEADER_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_HEADER_VALUE = re.compile(rb"[\x20-\x7e]*")
_STATUS = re.compile(rb"HTTP/1\.1 200(?: [\x20-\x7e]*)?")
_CONTENT_TYPE = re.compile(rb'application/json(?:; *charset=(?:utf-8|"utf-8"))?', re.I)
_LENGTH = re.compile(rb"(?:0|[1-9][0-9]{0,5})")
_PATH = re.compile(r"(?:/[A-Za-z0-9._~-]+)+", re.ASCII)


class ExchangeError(ValueError):
    """Always a fixed diagnostic, never peer, payload or credential data."""


def _frame(peer, prepared, authorization_value):
    # Defense-in-depth only; canonical preparation, active authority, peer
    # and credential provenance must be revalidated by the calling adapter.
    if (type(peer) is not _Peer or type(prepared) is not PreparedRequest
            or type(prepared.body) is not bytes
            or not 1 <= len(prepared.body) <= MAX_WIRE_REQUEST_BYTES
            or hashlib.sha256(prepared.body).hexdigest() != prepared.body_sha256
            or type(peer.path) is not str or not _PATH.fullmatch(peer.path)
            or any(part in (".", "..") for part in peer.path.split("/"))
            or type(peer.host) is not str or type(peer.port) is not int
            or not 1 <= peer.port <= 65535 or peer.scheme not in ("http", "https")):
        raise ExchangeError("exchange_denied")
    try:
        literal = ipaddress.ip_address(peer.host)
    except ValueError:
        if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", peer.host, re.ASCII):
            raise ExchangeError("exchange_denied") from None
        literal = None
    host = f"[{peer.host}]" if literal is not None and literal.version == 6 else peer.host
    if peer.port != (443 if peer.scheme == "https" else 80):
        host += f":{peer.port}"
    if authorization_value is not None and (
            peer.scheme != "https" or type(authorization_value) is not bytes
            or not authorization_value.startswith(b"Bearer ")
            or not _valid_bearer(authorization_value[7:])):
        raise ExchangeError("exchange_denied")
    headers = [
        f"POST {peer.path} HTTP/1.1".encode("ascii"),
        f"Host: {host}".encode("ascii"),
        b"Content-Type: application/json",
        b"Accept: application/json",
        b"Accept-Encoding: identity",
        f"Content-Length: {len(prepared.body)}".encode("ascii"),
        b"Connection: close",
    ]
    if authorization_value is not None:
        headers.append(b"Authorization: " + authorization_value)
    return b"\r\n".join(headers) + b"\r\n\r\n" + prepared.body


def _remaining(connection, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ExchangeError("exchange_uncertain")
    connection.settimeout(remaining)


def _recv(connection, deadline, size):
    _remaining(connection, deadline)
    return connection.recv(size)


def _read_response(connection, deadline, *, max_body_bytes=MAX_WIRE_RESPONSE_BYTES):
    if type(max_body_bytes) is not int or not 1 <= max_body_bytes <= MAX_WIRE_RESPONSE_BYTES:
        raise ExchangeError("exchange_denied")
    buffered = bytearray()
    while True:
        boundary = buffered.find(b"\r\n\r\n")
        if boundary >= 0:
            if boundary + 4 > MAX_HEADER_BYTES:
                raise ExchangeError("exchange_uncertain")
            break
        if len(buffered) >= MAX_HEADER_BYTES:
            raise ExchangeError("exchange_uncertain")
        data = _recv(connection, deadline, min(4096, MAX_HEADER_BYTES - len(buffered)))
        if not data:
            raise ExchangeError("exchange_uncertain")
        buffered.extend(data)
    lines = bytes(buffered[:boundary]).split(b"\r\n")
    if not _STATUS.fullmatch(lines[0]) or not 1 <= len(lines)-1 <= MAX_HEADER_COUNT:
        raise ExchangeError("exchange_uncertain")
    headers = {}
    for line in lines[1:]:
        name, separator, value = line.partition(b":")
        name = name.lower()
        value = value.strip(b" ")
        if (not separator or not _HEADER_NAME.fullmatch(name) or name in headers
                or not _HEADER_VALUE.fullmatch(value)):
            raise ExchangeError("exchange_uncertain")
        headers[name] = value
    # Deliberately narrow subset: no compression, chunking, trailers,
    # informational responses, upgrades, redirects, ambiguous lengths or
    # close-delimited bodies. Never follow Location or honor cookies.
    length = headers.get(b"content-length", b"")
    if (not _LENGTH.fullmatch(length)
            or not _CONTENT_TYPE.fullmatch(headers.get(b"content-type", b""))
            or any(name in headers for name in
                   (b"transfer-encoding", b"content-encoding", b"trailer", b"upgrade"))
            or headers.get(b"connection", b"close").lower() != b"close"):
        raise ExchangeError("exchange_uncertain")
    size = int(length)
    if not 1 <= size <= max_body_bytes:
        raise ExchangeError("exchange_uncertain")
    body = bytearray(buffered[boundary+4:])
    if len(body) > size:
        raise ExchangeError("exchange_uncertain")
    while len(body) < size:
        data = _recv(connection, deadline, min(4096, size-len(body)))
        if not data:
            raise ExchangeError("exchange_uncertain")
        body.extend(data)
    # The request explicitly closes the connection. Require EOF under the
    # same deadline, reject extra bytes, and never reuse the socket.
    if _recv(connection, deadline, 1) or time.monotonic() >= deadline:
        raise ExchangeError("exchange_uncertain")
    return bytes(body)


def _exchange(connection, peer, prepared, authorization_value, *, deadline):
    """One POST over caller-owned verified socket with absolute deadline.

    Caller owns committing the attempt before connection, checking current
    authority before send, closing on every exit and reconciling uncertainty.
    A valid returned body is still untrusted and cannot be released directly.
    """
    wire = _frame(peer, prepared, authorization_value)
    try:
        _remaining(connection, deadline)
        connection.sendall(wire)
        return _read_response(connection, deadline)
    except (OSError, ValueError):
        raise ExchangeError("exchange_uncertain") from None
