"""H04.2c2a private runtime contract and static Compose candidate.

No Docker, no vendor image, no external model, no real private-IP binding.
"""
from contextlib import closing
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
import yaml

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.model_provider import FIXTURE_TEXT, ProviderRequest, ProviderResponse
from dashboard.backend.model_runtime import (
    GATEWAY_IP, GATEWAY_NET, GATEWAY_PORT, GATEWAY_UPSTREAM_IP,
    INGRESS_GATEWAY_IP, INGRESS_IP, PORT, UPSTREAM_IP, UPSTREAM_NET,
    WORKLOAD_IP, WORKLOAD_NET, PrivateLiteLLMTransport, PrivateModelIngress,
    PrivateSyntheticUpstream, load_role,
)
from dashboard.backend.test_model_gateway_contract import config, parse, GEN
from dashboard.backend.test_model_provider import payload

ROOT = Path(__file__).resolve().parents[2]
KEY = b"sk-"+b"g"*43
UPSTREAM_KEY = b"u"*43
spec = importlib.util.spec_from_file_location("candidate_gateway_entrypoint",
    ROOT/"services/model-gateway/entrypoint.py")
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


def scope(peer, server, path=b"/v1/model/invoke", method="POST", headers=(), body=b""):
    return {"type":"http","method":method,"raw_path":path,"query_string":b"",
            "client":(peer,12345),"server":(server,PORT),
            "headers":[(b"host",f"{server}:{PORT}".encode()),
                       (b"content-type",b"application/json"),
                       (b"content-length",str(len(body)).encode()),*headers]}


async def call(app, request, body=b""):
    events = []
    async def receive():
        return {"type":"http.request","body":body}
    async def send(event):
        events.append(event)
    await app(request,receive,send)
    return events[0]["status"],json.loads(events[-1]["body"])


class PrivateBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.cfg = parse(config())
        self.store = ApprovalStore.initialize(self.directory)
        self.store.approve(self.cfg)
        self.token = self.store.issue(self.cfg,"agent-one")
        self.store.transition(self.cfg,"agent-one","draft","active")
        self.store.policy(self.cfg,"agent-one","chat",True)
        self.app = PrivateModelIngress(self.cfg,self.store,KEY)

    def usage(self):
        with closing(sqlite3.connect(self.directory/"model-approvals.sqlite")) as db:
            return db.execute("SELECT requests,tokens FROM usage").fetchone()

    async def invoke(self, peer=WORKLOAD_IP, server=INGRESS_IP, extra=()):
        body = payload()
        headers = [(b"authorization",b"Bearer "+self.token.encode()),*extra]
        return await call(self.app,scope(peer,server,headers=headers,body=body),body)

    async def test_exact_private_peer_and_no_forwarded_identity(self):
        with patch.object(self.app._transport,"dispatch",return_value=ProviderResponse(FIXTURE_TEXT[:10],5,10)) as dispatch:
            for peer,server in ((GATEWAY_IP,INGRESS_IP),(WORKLOAD_IP,INGRESS_GATEWAY_IP),
                                ("127.0.0.1",INGRESS_IP),(UPSTREAM_IP,INGRESS_IP)):
                self.assertEqual((await self.invoke(peer,server))[0],403)
            for extra in ([(b"x-forwarded-for",WORKLOAD_IP.encode())],[(b"host",b"model-ingress")],
                          [(b"origin",b"http://example.invalid")]):
                self.assertEqual((await self.invoke(extra=extra))[0],403)
            dispatch.assert_not_called()
            self.assertEqual(self.usage(),(0,0))
            self.assertEqual((await self.invoke())[0],200)
            dispatch.assert_called_once()
            self.assertEqual(self.usage(),(1,15))

    async def test_readiness_self_only_and_revocation(self):
        path=b"/health/readiness"
        self.assertEqual(await call(self.app,scope(WORKLOAD_IP,INGRESS_IP,path,"GET")),
                         (404,{"outcome":"not_found"}))
        self.assertEqual(await call(self.app,scope(INGRESS_IP,INGRESS_IP,path,"GET")),
                         (200,{"status":"ready"}))
        self.store.revoke(self.cfg)
        self.assertEqual(await call(self.app,scope(INGRESS_IP,INGRESS_IP,path,"GET")),
                         (503,{"status":"unavailable"}))
        self.assertEqual(self.usage(),(0,0))

    async def test_upstream_peer_and_key_both_required(self):
        app = PrivateSyntheticUpstream(self.cfg,UPSTREAM_KEY)
        body = json.dumps({"model":"fixture-chat","messages":[{"role":"user","content":"hello"}],
                           "max_tokens":10,"stream":False}).encode()
        path=b"/v1/chat/completions"
        auth=[(b"authorization",b"Bearer "+UPSTREAM_KEY)]
        for peer in (WORKLOAD_IP,INGRESS_GATEWAY_IP,GATEWAY_IP):
            self.assertEqual((await call(app,scope(peer,UPSTREAM_IP,path,headers=auth,body=body),body))[0],403)
        self.assertEqual((await call(app,scope(GATEWAY_UPSTREAM_IP,UPSTREAM_IP,path,body=body),body))[0],401)
        self.assertEqual(app.request_count(),0)
        self.assertEqual((await call(app,scope(GATEWAY_UPSTREAM_IP,UPSTREAM_IP,path,headers=auth,body=body),body))[0],200)
        self.assertEqual(app.request_count(),1)
        self.assertEqual((await call(app,scope(UPSTREAM_IP,UPSTREAM_IP,b"/health/readiness","GET")))[0],200)
        self.assertEqual((await call(app,scope(GATEWAY_UPSTREAM_IP,UPSTREAM_IP,b"/health/readiness","GET")))[0],403)
        self.assertEqual(app.request_count(),1)

    async def test_private_transport_exact_literal_no_workload_or_proxy_override(self):
        request=ProviderRequest("lab-one",GEN,"chat","fixture-chat","hello",10,15,"litellm")
        transport=PrivateLiteLLMTransport(self.cfg,KEY)
        seen=[]
        def handler(req):
            seen.append(req)
            obj={"id":"fixture-1","object":"chat.completion","created":1,"model":"fixture-chat",
                 "choices":[{"index":0,"message":{"role":"assistant","content":FIXTURE_TEXT[:10]},
                             "finish_reason":"length"}],
                 "usage":{"prompt_tokens":5,"completion_tokens":10,"total_tokens":15}}
            return httpx.Response(200,headers={"content-type":"application/json"},
                                  stream=httpx.ByteStream(json.dumps(obj).encode()))
        with patch("dashboard.backend.model_http_ingress.httpx.AsyncHTTPTransport",
                   return_value=httpx.MockTransport(handler)) as client:
            result=await transport.dispatch(request)
            client.assert_called_once_with(retries=0,trust_env=False)
        self.assertEqual(result,ProviderResponse(FIXTURE_TEXT[:10],5,10))
        self.assertEqual(len(seen),1)
        self.assertEqual(str(seen[0].url),f"http://{GATEWAY_IP}:{GATEWAY_PORT}/v1/chat/completions")
        self.assertEqual(seen[0].headers["authorization"],"Bearer "+KEY.decode())
        self.assertEqual(json.loads(seen[0].content),{"model":"fixture-chat",
            "messages":[{"role":"user","content":"hello"}],"max_tokens":10,"stream":False})


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0,
                     "non-root POSIX role mount required")
class RuntimeFilesTests(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory())).resolve()/"profile"
        self.profile=ModelProfile.initialize(root,"lab-one")
        self.profile.stage(json.dumps(config()).encode())
        self.bundle=root/"bundles"/"lab-one"/GEN
        self.authority=root/"authority"

    def test_runtime_requires_approval_and_exact_role_files(self):
        with self.assertRaises(ProfileError):
            load_role("ingress",self.bundle/"ingress",self.authority)
        self.profile.approve("lab-one",GEN)
        self.assertIsInstance(load_role("ingress",self.bundle/"ingress",self.authority),PrivateModelIngress)
        self.assertIsInstance(load_role("upstream",self.bundle/"upstream"),PrivateSyntheticUpstream)
        for role,path,authority in (("upstream",self.bundle/"ingress",None),
                                    ("upstream",self.bundle/"upstream",self.authority),
                                    ("ingress",self.bundle,None)):
            with self.assertRaises(ProfileError):
                load_role(role,path,authority)

    def test_gateway_config_fixed_and_secret_free(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"sentinel","HTTPS_PROXY":"sentinel",
                                    "DATABASE_URL":"sentinel","LITELLM_TELEMETRY_ENDPOINT":"sentinel"}):
            cfg,env=gateway.prepare(self.bundle/"gateway")
        params=cfg["model_list"][0]["litellm_params"]
        self.assertEqual(params["api_base"],f"http://{UPSTREAM_IP}:8000/v1")
        self.assertEqual(params["num_retries"],0)
        self.assertEqual(params["model"],"openai/fixture-chat")
        self.assertEqual(env["LITELLM_TELEMETRY_DISABLED"],"true")
        self.assertEqual(env["LITELLM_MASTER_KEY"],(self.bundle/"gateway/gateway.key").read_text())
        self.assertEqual(env["AGENT_RANGE_UPSTREAM_KEY"],(self.bundle/"gateway/upstream.key").read_text())
        for key in ("OPENAI_API_KEY","HTTPS_PROXY","DATABASE_URL","LITELLM_TELEMETRY_ENDPOINT"):
            self.assertNotIn(key,env)
        self.assertNotIn(env["LITELLM_MASTER_KEY"],json.dumps(cfg))
        self.assertNotIn(env["AGENT_RANGE_UPSTREAM_KEY"],json.dumps(cfg))
        self.assertEqual(cfg["router_settings"]["fallbacks"],[])
        with self.assertRaises(ValueError):
            gateway.prepare(self.bundle/"ingress")

    def test_gateway_rejects_tampered_model_and_permissions(self):
        model=self.bundle/"gateway/model.json"
        model.write_text('{"model":"http://external.invalid"}')
        with self.assertRaises(ValueError):
            gateway.prepare(self.bundle/"gateway")
        model.write_text('{"model":"fixture-chat"}')
        model.chmod(0o644)
        with self.assertRaises(ValueError):
            gateway.prepare(self.bundle/"gateway")


class StaticCandidateTests(unittest.TestCase):
    def setUp(self):
        self.compose=yaml.safe_load((ROOT/"compose.model-gateway.candidate.yaml").read_text())
        self.services=self.compose["services"]

    def test_three_internal_networks_and_fixed_role_membership(self):
        nets=self.compose["networks"]
        self.assertEqual({k:v["ipam"]["config"][0]["subnet"] for k,v in nets.items()},
                         {"model-workload":WORKLOAD_NET,"model-gateway-front":GATEWAY_NET,"model-gateway-back":UPSTREAM_NET})
        self.assertTrue(all(v["internal"] is True for v in nets.values()))
        self.assertEqual({k:{net:v["ipv4_address"] for net,v in s["networks"].items()}
                          for k,s in self.services.items()},{
            "model-workload":{"model-workload":WORKLOAD_IP},
            "model-ingress":{"model-workload":INGRESS_IP,"model-gateway-front":INGRESS_GATEWAY_IP},
            "model-gateway":{"model-gateway-front":GATEWAY_IP,"model-gateway-back":GATEWAY_UPSTREAM_IP},
            "model-upstream":{"model-gateway-back":UPSTREAM_IP}})
        self.assertEqual(gateway.GATEWAY_IP,GATEWAY_IP)
        self.assertEqual(gateway.UPSTREAM_IP,UPSTREAM_IP)

    def test_no_ports_no_default_network_no_broad_mount_and_opt_in(self):
        for name,svc in self.services.items():
            self.assertEqual(svc["profiles"],["synthetic-model-candidate"])
            self.assertNotIn("ports",svc)
            self.assertNotIn("network_mode",svc)
            self.assertNotIn("privileged",svc)
            self.assertEqual(svc["cap_drop"],["ALL"])
            self.assertTrue(svc["read_only"])
            self.assertEqual(svc["logging"],{"driver":"none"})
            if name != "model-workload":
                self.assertEqual(svc["volumes"][0]["target"],"/run/model-role")
                self.assertTrue(svc["volumes"][0]["read_only"])
                self.assertFalse(svc["volumes"][0]["bind"]["create_host_path"])
            mounts={v["target"] for v in svc["volumes"]}
            self.assertEqual(mounts,{"/run/model-role","/run/model-authority"} if name=="model-ingress"
                             else set() if name=="model-workload" else {"/run/model-role"})
        default=yaml.safe_load((ROOT/"compose.yaml").read_text())
        self.assertFalse(set(default["services"]) & self.services.keys())

    def test_image_pin_and_runtime_lock_subset(self):
        release=json.loads((ROOT/"infrastructure/model-gateway/litellm.release.json").read_text())
        self.assertIn("FROM "+release["image"]+"\n",(ROOT/"services/model-gateway/Dockerfile").read_text())
        lines=lambda path:{s for s in path.read_text().splitlines() if s and not s.startswith("#")}
        self.assertLessEqual(lines(ROOT/"services/model-runtime/requirements-lock.txt"),
                             lines(ROOT/"dashboard/backend/requirements-lock.txt"))
        self.assertIn("sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85",
                      (ROOT/"services/model-runtime/Dockerfile").read_text())
