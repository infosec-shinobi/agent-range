"""H04.4e2 controlled-only native responses and bounded loopback TLS fixture.

No external URL, owner data, production credential, actual model, or native
tokenizer artifact is accepted. Use only in the dedicated acceptance process.
"""
from contextlib import contextmanager
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import threading
import time
from unittest.mock import Mock, patch

from dashboard.backend import real_model_cohere as cohere, real_model_vllm as vllm
from dashboard.backend import real_model_preflight as pf
from dashboard.backend.real_model_commercial import CommercialAccountReview
from dashboard.backend.real_model_contract import Pricing, parse_real_approval
from dashboard.backend.real_model_destination import DestinationReview, _connect
from dashboard.backend.real_model_egress import GeneralDeploymentReview, GeneralEgressReview, native_preflight_binding
from dashboard.backend.real_model_protocol import prepare_request

COMMERCIAL = "cohere_account"
DIY = "vllm_general"
PROFILES = (COMMERCIAL, DIY)
PROMPT_IDS = (23, 42, 71)
TOKENIZER = b'{"controlled_acceptance":"not a real tokenizer"}'
CONFIG = b'{"chat_template":"controlled fixture","bos_token":"<s>","eos_token":"</s>","unk_token":"<unk>"}'
TARIFF = Pricing(45000,180000,100,10)
MAX_REQUEST_WIRE = 16384
_SOCKET_CONNECT = socket.socket.connect


class AcceptanceError(ValueError):
    """Sanitized fixture error, not provider/host details."""


def require(condition):
    if not condition:
        raise AcceptanceError("controlled_check_failed")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def new_intent(profile, scope, generation, port):
    require(profile in PROFILES)
    commercial = profile == COMMERCIAL
    pricing = TARIFF if commercial else vllm.VLLM_PRICING
    input_tokens, output_tokens = (128000,512) if commercial else (2048,7)
    route = {"route_id":"chat","agent_ids":["agent-one"],
             "upstream":"commercial" if commercial else "self_hosted",
             "model":cohere.COHERE_MODEL if commercial else vllm.VLLM_MODEL,
             "endpoint":cohere.COHERE_ENDPOINT if commercial else f"https://127.0.0.1:{port}/v1",
             "credential_ref":"secret:acceptance-key","allow_real_calls":True,
             "limits":{"timeout_seconds":5,"max_input_tokens":input_tokens,"max_output_tokens":output_tokens,
                       "max_requests":1,"max_total_tokens":input_tokens+output_tokens,
                       "max_cost_cents":2 if commercial else 0}}
    review = {"route_id":"chat","protocol":cohere.COHERE_PROTOCOL if commercial else "openai_chat_completions_v1",
              "authentication":"bearer","pricing":asdict(pricing),
              "meter_review_sha256":cohere.ACCOUNT_METER_REVIEW if commercial else vllm.GENERAL_METER_REVIEW,
              "pricing_review_sha256":cohere.account_pricing_review(pricing) if commercial else vllm.GENERAL_PRICING_REVIEW}
    return parse_real_approval(json.dumps({"schema_version":1,"config":{"schema_version":1,
        "scope_id":scope,"generation":generation,"gateway":"litellm","routes":[route]},
        "reviews":[review]}).encode())


def raw_request(profile):
    return json.dumps({"route_id":"chat","prompt":"Hello" if profile==COMMERCIAL else "Synthetic acceptance only",
                       "max_output_tokens":512 if profile==COMMERCIAL else 7}).encode()


def _fixture_digest():
    return digest(secrets.token_bytes(32))


def owner_review(profile,intent,raw,ca,leaf):
    """Deliberately synthetic owner review; never returned as live evidence."""
    prepared = prepare_request(intent,raw)
    dest = DestinationReview(intent.binding,"chat","8.8.8.8" if profile==COMMERCIAL else "127.0.0.1",digest(ca))
    now = int(time.time())
    if profile==COMMERCIAL:
        review = CommercialAccountReview(intent.binding,"chat","agent-one",dest.binding,leaf,
            prepared.request_sha256,prepared.body_sha256,*(_fixture_digest() for _ in range(6)),
            6000,now,now+1800,True,True,True,True)
        return dest,review,None
    fit = pf.preflight(intent,raw,tokenizer_json=TOKENIZER,tokenizer_config=CONFIG)
    require(fit.outcome=="preflight_fit")
    deployment = GeneralDeploymentReview(intent.binding,"chat",dest.binding,leaf,
        vllm.VLLM_REVISION,vllm.TINYLLAMA_REVISION,vllm.SOURCE_ARTIFACTS,vllm.MODEL_ARTIFACTS,
        vllm.GENERAL_DEPLOYMENT_CONFIG_REVIEW,*(_fixture_digest() for _ in range(7)),
        now,now+7200,True,True,True,True)
    consent = GeneralEgressReview(intent.binding,"chat","agent-one",deployment.binding,dest.binding,
        prepared.request_sha256,prepared.body_sha256,native_preflight_binding(fit.report),
        "synthetic",*(_fixture_digest() for _ in range(3)),MAX_REQUEST_WIRE,now,now+1800,True,True)
    return dest,consent,deployment


@contextmanager
def native_double():
    """Only synthetic artifacts and observed fixture IDs; no native runtime claim."""
    tokenizer = Mock(truncation=None,padding=None)
    tokenizer.get_vocab_size.return_value = vllm.VOCAB_SIZE
    tokenizer.encode.side_effect = lambda text, *, add_special_tokens: Mock(
        ids=list(vllm.PRIVATE_CANARY_IDS if text=="Hello" else PROMPT_IDS))
    loader = Mock()
    loader.from_str.return_value = tokenizer
    env = Mock()
    env.return_value.from_string.return_value.render.side_effect = (
        lambda *, messages, add_generation_prompt, **kw: messages[0]["content"])
    artifacts = (("tokenizer.json",digest(TOKENIZER)),("tokenizer_config.json",digest(CONFIG)))
    with (patch.object(pf,"_runtime",return_value=(loader,object(),env)),
          patch.object(vllm,"MODEL_ARTIFACTS",artifacts)):
        yield


def tls_fixture(root: Path, openssl):
    cert,key = root/"fixture.pem",root/"fixture.key"
    subprocess.run([openssl,"req","-x509","-newkey","rsa:2048","-nodes","-days","2",
        "-subj","/CN=Agent Range controlled fixture","-addext",
        "subjectAltName=DNS:api.cohere.ai,IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],
        stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=20)
    ca = cert.read_bytes()
    leaf = digest(ssl.PEM_cert_to_DER_cert(ca.decode("ascii")))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert,key)
    context.num_tickets = 0
    return ca,leaf,context


def expected_body(profile):
    """Independent fixed request oracle, not prepare_request output."""
    if profile==COMMERCIAL:
        return {"model":"command-r7b-12-2024","messages":[{"role":"user","content":"Hello"}],
                "max_tokens":512,"stream":False,"safety_mode":"STRICT","tool_choice":"NONE"}
    return {"model":"agent-range-vllm-tinyllama-v1","messages":[{"role":"user","content":"Synthetic acceptance only"}],
            "max_completion_tokens":7,"stream":False,"n":1,"add_generation_prompt":True,
            "add_special_tokens":False,"continue_final_message":False,"echo":False,
            "return_token_ids":True,"return_prompt_text":False,"include_reasoning":True}


def _response(profile, overage):
    if profile==COMMERCIAL:
        return {"id":"fixture","finish_reason":"COMPLETE",
            "message":{"role":"assistant","content":[{"type":"text","text":"Controlled response"}]},
            "usage":{"billed_units":{"input_tokens":1,"output_tokens":2},
                     "tokens":{"input_tokens":71,"output_tokens":513 if overage else 3}}}
    ids = [15043]* (8 if overage else 2)
    return {"id":"fixture","object":"chat.completion","created":7,"model":"agent-range-vllm-tinyllama-v1",
        "choices":[{"index":0,"finish_reason":"stop","message":{"role":"assistant","content":"Controlled response"},
                    "token_ids":ids}],"prompt_token_ids":list(PROMPT_IDS),
        "usage":{"prompt_tokens":3,"completion_tokens":len(ids),"total_tokens":3+len(ids)}}


class LoopbackPeer:
    """One actual TLS fixture connection, independently counts complete wire.

    No application payload, key, certificate or address retained for reporting.
    A bound but deliberately non-listening socket provides the outage trial.
    """
    def __init__(self, profile, context, *, outage=False, overage=False):
        self.profile,self.context = profile,context
        self.outage,self.overage = outage,overage
        self.listener = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1",0))
        self.port = self.listener.getsockname()[1]
        self.listener.settimeout(6)
        self.connections = self.requests = self.application_bytes = self.connect_attempts = 0
        self.error = False
        self.unexpected_network = 0
        self.worker = None
        self.key = None
        self.after_receive = None

    def __enter__(self):
        if not self.outage:
            self.listener.listen(1)
        return self

    def __exit__(self,*_):
        self.listener.close()
        if self.worker:
            self.worker.join(7)
            require(not self.worker.is_alive())

    def start(self,key,after_receive=None):
        self.key,self.after_receive = key,after_receive
        if not self.outage:
            self.worker = threading.Thread(target=self._serve,daemon=True)
            self.worker.start()

    def _serve(self):
        try:
            client,_ = self.listener.accept()
            self.connections += 1
            with client,self.context.wrap_socket(client,server_side=True) as conn:
                conn.settimeout(5)
                data = bytearray()
                while b"\r\n\r\n" not in data:
                    try:
                        chunk = conn.recv(min(4096,MAX_REQUEST_WIRE+1-len(data)))
                    except (ssl.SSLEOFError,ConnectionResetError):
                        return
                    if not chunk:
                        return
                    data.extend(chunk)
                    self.application_bytes += len(chunk)
                    require(len(data)<=MAX_REQUEST_WIRE)
                head,body = bytes(data).split(b"\r\n\r\n",1)
                lines = head.split(b"\r\n")
                target = b"/v2/chat" if self.profile==COMMERCIAL else b"/v1/chat/completions"
                host = b"api.cohere.ai" if self.profile==COMMERCIAL else f"127.0.0.1:{self.port}".encode()
                require(lines[0]==b"POST "+target+b" HTTP/1.1")
                headers = {}
                for line in lines[1:]:
                    name,sep,value = line.partition(b": ")
                    require(bool(sep) and name.lower() not in headers)
                    headers[name.lower()] = value
                require(headers.get(b"host")==host and headers.get(b"authorization")==b"Bearer "+self.key
                        and headers.get(b"connection")==b"close" and headers.get(b"content-type")==b"application/json")
                length = int(headers[b"content-length"])
                require(0<length<=MAX_REQUEST_WIRE-len(head)-4 and len(body)<=length)
                while len(body)<length:
                    chunk = conn.recv(length-len(body))
                    require(bool(chunk))
                    body += chunk
                    self.application_bytes += len(chunk)
                require(body==json.dumps(expected_body(self.profile),ensure_ascii=False,allow_nan=False,
                                         separators=(",",":")).encode("utf-8"))
                self.requests += 1
                if self.after_receive:
                    self.after_receive()
                wire = json.dumps(_response(self.profile,self.overage)).encode()
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
                             str(len(wire)).encode()+b"\r\nConnection: close\r\n\r\n"+wire)
                try:
                    with conn.unwrap():
                        pass
                except OSError:
                    pass
        except Exception:
            self.error = True

    def finish(self):
        if self.worker:
            self.worker.join(7)
            require(not self.worker.is_alive())
        require(not self.error)

    @contextmanager
    def connection_guard(self, before_return=None):
        """Fixed commercial peer substitution, actual literal DIY peer.

        Block DNS and all other Python socket.connect targets, including
        unexpected external attempts. Not an OS network sandbox.
        """
        def deny(*_args,**_kwargs):
            self.unexpected_network += 1
            raise AcceptanceError("unexpected_network")
        def checked_connect(sock,address):
            if address!=("127.0.0.1",self.port):
                deny()
            return _SOCKET_CONNECT(sock,address)

        def controlled(peer,context,*,deadline):
            self.connect_attempts += 1
            require(self.connect_attempts==1)
            if self.profile==COMMERCIAL:
                require((peer.address,peer.host,peer.port,peer.path,peer.scheme)==
                        ("8.8.8.8","api.cohere.ai",443,"/v2/chat","https"))
                peer = replace(peer,address="127.0.0.1",port=self.port)
            else:
                require((peer.address,peer.host,peer.port,peer.path,peer.scheme)==
                        ("127.0.0.1","127.0.0.1",self.port,"/v1/chat/completions","https"))
            conn = _connect(peer,context,deadline=deadline)
            try:
                if before_return:
                    before_return()
                return conn
            except BaseException:
                conn.close()
                raise

        with (patch.object(socket.socket,"connect",checked_connect),
              patch.object(socket.socket,"connect_ex",side_effect=deny),
              patch("socket.getaddrinfo",side_effect=deny),
              patch("dashboard.backend.real_model_execution._connect",side_effect=controlled)):
            yield
