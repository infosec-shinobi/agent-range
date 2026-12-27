"""Private Bifrost candidate contract; controlled ASGI/HTTP, not Docker/vendor."""
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from dashboard.backend import bifrost_model_runtime as runtime
from dashboard.backend.bifrost_model_http import BifrostApprovalStore
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_http_ingress import ModelTransportError
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.model_provider import FixtureError, FIXTURE_TEXT, ProviderRequest, ProviderResponse
from dashboard.backend.model_runtime import (
    GATEWAY_IP, GATEWAY_UPSTREAM_IP, INGRESS_GATEWAY_IP, INGRESS_IP, UPSTREAM_IP,
    WORKLOAD_IP, load_role as lite_load,
)
from dashboard.backend.test_model_gateway_contract import GEN, config, parse
from dashboard.backend.test_model_provider import payload
from dashboard.backend.test_model_runtime import ROOT, call, scope

KEY = b"sk-bf-" + b"a" * 48
UPSTREAM_KEY = b"u" * 43


class PrivateBifrostBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.cfg = parse(config("bifrost"))
        self.store = BifrostApprovalStore.initialize(self.directory)
        self.store.approve(self.cfg)
        self.token = self.store.issue(self.cfg, "agent-one")
        self.store.transition(self.cfg, "agent-one", "draft", "active")
        self.store.policy(self.cfg, "agent-one", "chat", True)
        self.app = runtime.PrivateBifrostIngress(self.cfg, self.store, KEY)
        self.upstream = runtime.PrivateBifrostUpstream(self.cfg, UPSTREAM_KEY)
        self.gateway_calls = 0

    def usage(self):
        with closing(sqlite3.connect(self.directory/"model-approvals.sqlite")) as db:
            return db.execute("SELECT requests,tokens FROM usage").fetchone()

    async def invoke(self, peer=WORKLOAD_IP, server=INGRESS_IP, *, token=None, extra=(), raw=None):
        body = payload() if raw is None else raw
        headers = [(b"authorization", b"Bearer " + (self.token if token is None else token).encode()), *extra]
        return await call(self.app, scope(peer, server, headers=headers, body=body), body)

    async def gateway(self, req):
        self.gateway_calls += 1
        self.assertEqual(str(req.url), f"http://{GATEWAY_IP}:8080/v1/chat/completions")
        self.assertEqual(req.headers["authorization"], "Bearer " + KEY.decode())
        obj = json.loads(req.content)
        self.assertEqual(obj, {"model":"openai/fixture-chat",
                              "messages":[{"role":"user","content":"hello"}],
                              "max_tokens":10,"stream":False})
        obj["model"] = "fixture-chat"
        body = json.dumps(obj).encode()
        status, value = await call(self.upstream,
            scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP, b"/v1/chat/completions",
                  headers=[(b"authorization", b"Bearer " + UPSTREAM_KEY)], body=body), body)
        return httpx.Response(status, headers={"content-type":"application/json"},
                              stream=httpx.ByteStream(json.dumps(value).encode()))

    async def test_fixed_peer_provider_dispatch_and_independent_effect(self):
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(self.gateway)) as transport:
            for peer, server in ((GATEWAY_IP, INGRESS_IP), (WORKLOAD_IP, INGRESS_GATEWAY_IP),
                                 ("127.0.0.1", INGRESS_IP), (UPSTREAM_IP, INGRESS_IP)):
                self.assertEqual((await self.invoke(peer, server))[0], 403)
            for extra in ([(b"x-forwarded-for", WORKLOAD_IP.encode())],
                          [(b"host", b"model-ingress")], [(b"origin", b"http://example.invalid")]):
                self.assertEqual((await self.invoke(extra=extra))[0], 403)
            for key in (KEY, UPSTREAM_KEY):
                self.assertEqual((await self.invoke(token=key.decode()))[0], 401)
            self.assertEqual((await self.invoke(raw=payload(provider="litellm")))[0], 400)
            self.assertEqual((self.usage(), self.gateway_calls, self.upstream.request_count()), ((0,0),0,0))
            self.assertEqual(await self.invoke(), (200, {"outcome":"synthetic_response",
                "response":{"text":FIXTURE_TEXT[:10],"input_units":5,"output_units":10}}))
            transport.assert_called_once_with(retries=0, trust_env=False)
            self.assertEqual((self.usage(), self.gateway_calls, self.upstream.request_count()), ((1,15),1,1))

    async def test_policy_budget_outage_and_revocation_no_retry(self):
        self.store.policy(self.cfg, "agent-one", "chat", False)
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(self.gateway)) as transport:
            self.assertEqual((await self.invoke())[0], 403)
            transport.assert_not_called()
        self.store.policy(self.cfg, "agent-one", "chat", True)
        async def down(req):
            self.gateway_calls += 1
            return httpx.Response(503, content=b"private-sentinel")
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(down)):
            self.assertEqual(await self.invoke(), (502, {"outcome":"gateway_response_denied"}))
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(self.gateway)):
            self.assertEqual((await self.invoke())[0], 200)
            self.assertEqual((await self.invoke())[0], 200)
            self.assertEqual((await self.invoke())[0], 429)
        self.assertEqual((self.usage(), self.gateway_calls, self.upstream.request_count()), ((3,45),3,2))
        self.store.revoke(self.cfg)
        self.assertEqual((await self.invoke())[0], 403)
        self.assertEqual((self.usage(), self.gateway_calls, self.upstream.request_count()), ((3,45),3,2))

    async def test_ingress_readiness_self_only_separate_from_vendor(self):
        path = b"/health/readiness"
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport") as network:
            self.assertEqual(await call(self.app, scope(WORKLOAD_IP, INGRESS_IP, path, "GET")),
                             (404, {"outcome":"not_found"}))
            self.assertEqual(await call(self.app, scope(INGRESS_IP, INGRESS_IP, path, "GET")),
                             (200, {"status":"ready"}))
            self.store.revoke(self.cfg)
            self.assertEqual(await call(self.app, scope(INGRESS_IP, INGRESS_IP, path, "GET")),
                             (503, {"status":"unavailable"}))
            network.assert_not_called()
        self.assertEqual((self.usage(), self.upstream.request_count()), ((0,0),0))

    async def test_upstream_requires_exact_peer_key_and_plain_model(self):
        path = b"/v1/chat/completions"
        obj = {"model":"fixture-chat","messages":[{"role":"user","content":"hello"}],
               "max_tokens":10,"stream":False}
        body = json.dumps(obj).encode()
        auth = [(b"authorization",b"Bearer "+UPSTREAM_KEY)]
        for peer in (WORKLOAD_IP, INGRESS_GATEWAY_IP, GATEWAY_IP):
            self.assertEqual((await call(self.upstream, scope(peer, UPSTREAM_IP, path,
                                     headers=auth, body=body), body))[0],403)
        self.assertEqual((await call(self.upstream, scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP, path,
                                headers=[(b"authorization",b"Bearer "+KEY)], body=body), body))[0],401)
        qualified = json.dumps(obj | {"model":"openai/fixture-chat"}).encode()
        self.assertEqual((await call(self.upstream, scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP, path,
                                    headers=auth, body=qualified), qualified))[0],400)
        self.assertEqual(self.upstream.request_count(),0)
        self.assertEqual((await call(self.upstream, scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP, path,
                                    headers=auth, body=body), body))[0],200)
        self.assertEqual((await call(self.upstream, scope(UPSTREAM_IP, UPSTREAM_IP,
                                    b"/health/readiness","GET")))[0],200)
        self.assertEqual((await call(self.upstream, scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP,
                                    b"/health/readiness","GET")))[0],403)
        self.assertEqual(self.upstream.request_count(),1)

    async def test_private_transport_health_and_provider_mismatch(self):
        transport = runtime.PrivateBifrostTransport(self.cfg, KEY)
        async def health(req):
            self.assertEqual(str(req.url), f"http://{GATEWAY_IP}:8080/health")
            self.assertNotIn("authorization", req.headers)
            return httpx.Response(200, headers={"content-type":"application/json"},
                                  stream=httpx.ByteStream(b'{"status":"ok","components":{"db_pings":"ok"}}'))
        with patch("dashboard.backend.bifrost_model_http.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(health)):
            observed = await transport.probe()
            self.assertEqual((observed.state, observed.control_effectiveness), ("available","not_assessed"))
        request = ProviderRequest("lab-one",GEN,"chat","fixture-chat","hello",10,15,"bifrost")
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport") as network:
            with self.assertRaises(ModelTransportError):
                await transport.dispatch(replace(request,gateway="litellm"))
            network.assert_not_called()
        with self.assertRaises(ModelTransportError):
            runtime.PrivateBifrostIngress(self.cfg, ApprovalStore(self.directory), KEY)
        with self.assertRaises(FixtureError):
            runtime.PrivateBifrostUpstream(self.cfg, KEY)
        with self.assertRaises(ModelTransportError):
            runtime.PrivateBifrostTransport(parse(config()), KEY)

    @unittest.skipUnless(os.name=="posix", "private POSIX effect file required")
    async def test_independent_effect_snapshot_no_network_endpoint(self):
        effects = self.directory/"effects"
        self.upstream.enable_effect_observation(effects)
        initial = runtime.bifrost_effect_snapshot(effects)
        self.assertEqual(initial["dispatches"],0)
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(self.gateway)):
            self.assertEqual((await self.invoke())[0],200)
        self.assertEqual(runtime.bifrost_effect_snapshot(effects), initial | {"dispatches":1,"attempts":1})
        self.assertEqual((await call(self.upstream, scope(GATEWAY_UPSTREAM_IP, UPSTREAM_IP,
                                    b"/effects","GET")))[0],404)
        self.assertEqual(runtime.bifrost_effect_snapshot(effects), initial | {"dispatches":1,"attempts":2})


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0,
                     "non-root POSIX role mount required")
class BifrostRuntimeFilesTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()/"profile"
        self.profile = BifrostModelProfile.initialize(root,"lab-one")
        self.cfg = self.profile.stage(json.dumps(config("bifrost")).encode())
        self.bundle = root/"bundles"/"lab-one"/GEN
        self.authority = root/"authority"

    def test_exact_staged_role_and_approved_authority(self):
        with self.assertRaises(ProfileError):
            runtime.load_role("ingress", self.bundle/"ingress", self.authority)
        self.profile.approve("lab-one", GEN)
        self.assertIsInstance(runtime.load_role("ingress",self.bundle/"ingress",self.authority),
                              runtime.PrivateBifrostIngress)
        self.assertIsInstance(runtime.load_role("upstream",self.bundle/"upstream"),
                              runtime.PrivateBifrostUpstream)
        for role,path,auth in (("ingress",self.bundle,None),("upstream",self.bundle/"ingress",None),
                               ("upstream",self.bundle/"upstream",self.authority),
                               ("ingress",self.bundle/"ingress",None),("gateway",self.bundle/"gateway",None)):
            with self.assertRaises(ProfileError):
                runtime.load_role(role,path,auth)
        self.profile.revoke_config(self.cfg)
        with self.assertRaises(ProfileError):
            runtime.load_role("ingress",self.bundle/"ingress",self.authority)

    def test_wrong_provider_and_noncanonical_or_insecure_material_denied(self):
        self.profile.approve("lab-one", GEN)
        with self.assertRaises(ProfileError):
            lite_load("ingress",self.bundle/"ingress",self.authority)
        newer = "b"*32
        lite = ModelProfile(self.bundle.parents[2])
        lite.stage(json.dumps(config() | {"generation":newer}).encode())
        with self.assertRaises(ProfileError):
            runtime.load_role("upstream",self.bundle.parent/newer/"upstream")
        role = self.bundle/"ingress"
        route = role/"route.json"
        original = route.read_bytes()
        route.write_bytes(original+b" ")
        with self.assertRaises(ProfileError):
            runtime.load_role("ingress",role,self.authority)
        route.write_bytes(original)
        key = role/"gateway.key"
        key.write_bytes(b"sk-"+b"a"*43)
        with self.assertRaises(ProfileError):
            runtime.load_role("ingress",role,self.authority)
        (self.bundle/"upstream/upstream.key").chmod(0o644)
        with self.assertRaises(ProfileError):
            runtime.load_role("upstream",self.bundle/"upstream")


class BifrostRuntimeCandidateTests(unittest.TestCase):
    def test_fixed_entrypoint_and_probe_no_provider_override(self):
        self.assertEqual(runtime.main(["unknown"]),1)
        self.assertEqual(runtime.main(["ingress","--provider","litellm"]),1)
        with patch.object(runtime,"load_role",return_value=object()) as loader, patch(
                "dashboard.backend.model_runtime.uvicorn.run") as run:
            self.assertEqual(runtime.main(["ingress"]),0)
            loader.assert_called_once()
            self.assertEqual(loader.call_args.args[0],"ingress")
            self.assertEqual(run.call_args.kwargs["host"],INGRESS_IP)
            self.assertFalse(run.call_args.kwargs["proxy_headers"])
            self.assertFalse(run.call_args.kwargs["access_log"])
        with patch("dashboard.backend.model_runtime.socket.create_connection",side_effect=OSError) as conn:
            self.assertEqual(runtime.workload_isolation(),{"gateway":"not_reached","upstream":"not_reached"})
            self.assertEqual([c.args[0] for c in conn.call_args_list],
                             [(GATEWAY_IP,8080),(UPSTREAM_IP,8000)])

    def test_candidate_image_subset_and_no_default_registration(self):
        dockerfile=(ROOT/"services/bifrost-model-runtime/Dockerfile").read_text()
        lite=(ROOT/"services/model-runtime/Dockerfile").read_text()
        self.assertEqual(dockerfile.splitlines()[1],lite.splitlines()[0])
        self.assertIn('COPY services/model-runtime/requirements-lock.txt',dockerfile)
        self.assertIn('ENTRYPOINT ["python","-m","dashboard.backend.bifrost_model_runtime"]',dockerfile)
        self.assertIn("USER 65532:65532",dockerfile)
        self.assertNotIn("bifrost",lite)
        allow=(ROOT/".dockerignore").read_text().splitlines()
        for module in ("bifrost_model_route","bifrost_model_http","bifrost_model_profile","bifrost_model_runtime"):
            path=f"dashboard/backend/{module}.py"
            self.assertIn(path,dockerfile)
            self.assertIn("!"+path,allow)
        for path in ("compose.yaml","compose.model-gateway.candidate.yaml"):
            self.assertNotIn("bifrost-model-runtime",(ROOT/path).read_text())
