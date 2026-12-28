"""Actual private loopback HTTP/TLS fixtures and bounded framing checks."""
from dataclasses import replace
import hashlib
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from dashboard.backend.real_model_destination import _connect, _peer, _tls_context, DestinationError
from dashboard.backend.real_model_http import (
    ExchangeError, MAX_HEADER_BYTES, _exchange, _frame, _read_response,
)
from dashboard.backend.real_model_protocol import prepare_request
from dashboard.backend.test_real_model_contract import payload
from dashboard.backend.test_real_model_destination import intent_for, review_for


def response(body=b'{"fixture":true}', extra=b"", status=b"HTTP/1.1 200 OK"):
    return (status + b"\r\nContent-Type: application/json\r\nContent-Length: "
            + str(len(body)).encode() + b"\r\n" + extra + b"\r\n" + body)


class _ScriptedSocket:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.sent = []
        self.timeouts = []

    def settimeout(self, value):
        self.timeouts.append(value)

    def sendall(self, data):
        self.sent.append(data)

    def recv(self, limit):
        if not self.chunks:
            return b""
        current = self.chunks.pop(0)
        if len(current) > limit:
            self.chunks.insert(0, current[limit:])
        return current[:limit]


class RealModelHttpTests(unittest.TestCase):
    def setUp(self):
        self.intent = intent_for("http://127.0.0.1:8080/v1")
        self.peer = _peer(self.intent, review_for(self.intent, "127.0.0.1"))
        self.prepared = prepare_request(self.intent, payload())

    def exchange(self, chunks, **kwargs):
        sock = _ScriptedSocket(chunks)
        result = _exchange(sock, self.peer, self.prepared, None,
                           deadline=kwargs.get("deadline", time.monotonic()+3))
        self.assertEqual(len(sock.sent),1)
        return result, sock

    def test_fixed_frame_and_exact_body(self):
        frame = _frame(self.peer,self.prepared,None)
        header, body = frame.split(b"\r\n\r\n",1)
        self.assertEqual(header.split(b"\r\n"),[
            b"POST /v1/chat/completions HTTP/1.1",b"Host: 127.0.0.1:8080",
            b"Content-Type: application/json",b"Accept: application/json",
            b"Accept-Encoding: identity",f"Content-Length: {len(body)}".encode(),
            b"Connection: close"])
        self.assertEqual(body,self.prepared.body)

    def test_bearer_only_tls_and_fixed_authority(self):
        peer=replace(self.peer,scheme="https",host="::1",port=443)
        frame=_frame(peer,self.prepared,b"Bearer private-test-key")
        self.assertIn(b"Host: [::1]\r\n",frame)
        self.assertIn(b"Authorization: Bearer private-test-key\r\n",frame)
        for value in (b"Bearer x\r\nOther: x",b"Basic abc",b"Bearer ",b"Bearer x"*1000):
            with self.assertRaisesRegex(ExchangeError,"^exchange_denied$"):
                _frame(peer,self.prepared,value)
        with self.assertRaises(ExchangeError):
            _frame(self.peer,self.prepared,b"Bearer private-test-key")

    def test_tampered_body_and_path_never_written(self):
        for peer, prepared in ((self.peer,replace(self.prepared,body=b"{}")),
            (replace(self.peer,path="/x/../y"),self.prepared),
            (replace(self.peer,host="host\r\nX: y"),self.prepared)):
            sock=_ScriptedSocket([])
            with self.assertRaises(ExchangeError):
                _exchange(sock,peer,prepared,None,deadline=time.monotonic()+1)
            self.assertEqual(sock.sent,[])

    def test_fragmented_framing_and_case_insensitive_headers(self):
        wire=response().replace(b"Content-Type: application/json",b"cOnTeNt-TyPe: Application/JSON; charset=UTF-8")
        content,sock=self.exchange([wire[i:i+1] for i in range(len(wire))])
        self.assertEqual(content,b'{"fixture":true}')
        self.assertTrue(all(0 < t <= 3 for t in sock.timeouts))

    def test_no_redirect_interim_status_or_upgrade(self):
        for status in (b"HTTP/1.1 302 Found",b"HTTP/1.1 100 Continue",b"HTTP/1.1 101 Switching Protocols",
                       b"HTTP/1.0 200 OK",b"HTTP/1.1 2000 OK",b"HTTP/1.1 429 Too Many Requests"):
            with self.subTest(status=status),self.assertRaisesRegex(ExchangeError,"^exchange_uncertain$"):
                self.exchange([response(status=status,extra=b"Location: https://other.invalid\r\n")])

    def test_ambiguous_or_unsupported_headers(self):
        for extra in (b"Content-Length: 16\r\n",b"content-type: application/json\r\n",
                      b"Transfer-Encoding: chunked\r\n",b"Content-Encoding: gzip\r\n",
                      b"Trailer: X\r\n",b"Upgrade: websocket\r\n",b"Connection: keep-alive\r\n",
                      b" X: y\r\n",b"X: private\x00value\r\n",b"X : y\r\n",
                      b"".join(f"X-{n}: a\r\n".encode() for n in range(65))):
            with self.subTest(extra=extra[:30]),self.assertRaises(ExchangeError):
                self.exchange([response(extra=extra)])

    def test_invalid_length_or_body(self):
        good=response()
        for wire in (good.replace(b"Content-Length: 16",b"Content-Length: 016"),
                     good.replace(b"Content-Length: 16",b"Content-Length: +16"),
                     good.replace(b"Content-Length: 16",b"Content-Length: 999999"),
                     good.replace(b"Content-Type: application/json",b"Content-Type: text/html"),
                     good[:-1],good+b"x",good.split(b"\r\n\r\n")[0],
                     b"HTTP/1.1 200 OK\r\nX: "+b"a"*MAX_HEADER_BYTES,
                     response(b"")):
            with self.assertRaises(ExchangeError):
                self.exchange([wire])
        with self.assertRaises(ExchangeError):
            self.exchange([good,b"extra"])

    def test_absolute_deadline_and_no_retry_on_send_failure(self):
        sock=_ScriptedSocket([response()])
        with self.assertRaises(ExchangeError):
            _exchange(sock,self.peer,self.prepared,None,deadline=time.monotonic()-1)
        self.assertEqual(sock.sent,[])
        with patch.object(sock,"sendall",side_effect=OSError("private sentinel")) as send:
            with self.assertRaisesRegex(ExchangeError,"^exchange_uncertain$"):
                _exchange(sock,self.peer,self.prepared,None,deadline=time.monotonic()+1)
            self.assertEqual(send.call_count,1)
        with patch("dashboard.backend.real_model_http.time.monotonic",side_effect=[0,0.4,1.1]):
            with self.assertRaises(ExchangeError):
                _read_response(_ScriptedSocket([b"H",b"T"]),1.0)

    def test_expired_connect_has_no_socket_effect(self):
        with patch("socket.socket",side_effect=AssertionError("unexpected socket")):
            with self.assertRaises(DestinationError):
                _connect(self.peer,None,deadline=time.monotonic()-1)

    def local_exchange(self, tls=False):
        with TemporaryDirectory() as tmp,socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            scheme="https" if tls else "http"
            intent=intent_for(f"{scheme}://127.0.0.1:{listener.getsockname()[1]}/v1")
            ca=None
            server_context=None
            if tls:
                key=Path(tmp)/"test.key"
                cert=Path(tmp)/"test.pem"
                subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
                    "-subj","/CN=fixture.invalid","-addext","subjectAltName=IP:127.0.0.1",
                    "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True,timeout=20)
                ca=cert.read_bytes()
                server_context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                server_context.load_cert_chain(cert,key)
            review=review_for(intent,"127.0.0.1",ca)
            peer=_peer(intent,review)
            context=_tls_context(peer,review,ca)
            prepared=prepare_request(intent,payload())
            # TLS fixture carries a reviewed DIY bearer route, not a commercial key.
            if tls:
                from dashboard.backend.test_real_model_contract import envelope, parse
                value=envelope(upstream="self_hosted")
                value["config"]["routes"][0].update(endpoint=intent.config.routes[0].endpoint,
                                                    credential_ref="secret:fixture")
                value["reviews"][0]["authentication"]="bearer"
                intent=parse(value)
                review=review_for(intent,"127.0.0.1",ca)
                peer=_peer(intent,review)
                context=_tls_context(peer,review,ca)
                prepared=prepare_request(intent,payload())
            auth=b"Bearer disposable-fixture-key" if tls else None
            expected=_frame(peer,prepared,auth)
            received=[]
            errors=[]
            def serve():
                try:
                    with listener.accept()[0] as conn:
                        conn.settimeout(5)
                        secure=server_context.wrap_socket(conn,server_side=True) if tls else conn
                        with secure:
                            data=bytearray()
                            while len(data)<len(expected):
                                chunk=secure.recv(4096)
                                if not chunk:
                                    break
                                data.extend(chunk)
                            received.append(bytes(data))
                            secure.sendall(response())
                            if tls:
                                try:
                                    with secure.unwrap():
                                        pass
                                except OSError:
                                    # Client closes after authenticated close_notify.
                                    pass
                except OSError as exc:
                    errors.append(type(exc).__name__)
            thread=threading.Thread(target=serve,daemon=True)
            thread.start()
            deadline=time.monotonic()+5
            with patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
                with _connect(peer,context,deadline=deadline) as conn:
                    observed=_exchange(conn,peer,prepared,auth,deadline=deadline)
            thread.join(6)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors,[])
            self.assertEqual(received,[expected])
            self.assertEqual(observed,b'{"fixture":true}')

    def test_actual_same_connection_loopback_http(self):
        self.local_exchange()

    @unittest.skipUnless(shutil.which("openssl"),"OpenSSL needed for disposable TLS fixture")
    def test_actual_same_connection_tls(self):
        self.local_exchange(tls=True)
