"""Real loopback HTTP + durable authority, controlled Docker inventory only."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_http_ingress import LocalModelIngress
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import config, GEN
from dashboard.backend.test_model_http_ingress import GatewayFixture, KEY, running
from dashboard.backend.test_model_runtime import call, scope, UPSTREAM_KEY, GATEWAY_UPSTREAM_IP, UPSTREAM_IP
from dashboard.backend.model_runtime import PrivateSyntheticUpstream, effect_snapshot, workload_probe
from tools.test_inspect_model_acceptance import AcceptanceEngine
from tools import model_security_comparison as comparison
from tools import manage_model_deployment as d
from tools import run_model_workload_acceptance as a


class TrialEngine(AcceptanceEngine):
    def _run(self,*args,**kwargs):
        if args[:2]==("container","start"):
            self.calls.append((args,kwargs))
            self.containers[args[2]]["State"].update(Running=True,Status="running")
            self.gateway.mode="normal"
            return ""
        if args[:2]==("container","stop"):
            if self.containers[args[2]]["Config"]["Labels"][d.SERVICE]=="model-gateway":
                self.gateway.mode="error"
        return super()._run(*args,**kwargs)


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0,"private POSIX fixture required")
class TrialTests(unittest.TestCase):
    def setUp(self):
        tmp=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root=tmp/"profile"
        p=ModelProfile.initialize(self.root,"lab-one")
        self.cfg=p.stage(json.dumps(config()).encode())
        p.approve("lab-one",GEN)
        self.store=ApprovalStore(self.root/"authority")
        self.engine=TrialEngine()
        self.registry=d.Registry(tmp/"registry")
        self.registry.initialize()
        self.registry.register(self.engine,self.root,"lab-one",GEN)
        self.registry.start(self.engine,"lab-one",GEN)
        self.gateway=GatewayFixture(self.cfg)
        self.engine.gateway=self.gateway
        port=self.enterContext(running(self.gateway))
        self.port=self.enterContext(running(LocalModelIngress(self.cfg,self.store,gateway_port=port,gateway_key=KEY)))
        self.calls=[]
        self.epoch="a"*32

    def execute(self,engine,cid,operation,data=None):
        role=engine.containers[cid]["Config"]["Labels"][d.SERVICE]
        self.calls.append((role,operation))
        if operation=="effects":
            self.assertEqual(role,"model-upstream")
            return {"epoch":self.epoch,"dispatches":self.gateway.upstream.request_count()}
        self.assertEqual(role,"model-workload")
        if operation=="isolation":
            return {"gateway":"not_reached","upstream":"not_reached"}
        # Execute the production bounded probe against the real loopback
        # fixture, substituting only its fixed in-container destination.
        with patch("dashboard.backend.model_runtime.INGRESS_IP","127.0.0.1"), \
             patch("dashboard.backend.model_runtime.PORT",self.port):
            return workload_probe(data)

    def run_trial(self,execute=None):
        return a.run(self.registry,lambda:self.engine,"lab-one",GEN,execute=execute or self.execute,wait=lambda _:None)

    def test_full_trial_real_authority_and_http_effects(self):
        report=self.run_trial()
        self.assertTrue(report["passed"],report)
        self.assertTrue(report["identity_retired"])
        self.assertFalse(report["gateway_recovery_required"])
        self.assertEqual(report["observations"]["gateway_outage"]["upstream_dispatches"],1)
        self.assertEqual(report["observations"]["budget_exhausted"]["reserved_requests"],3)
        # The controlled HTTP/ledger trial provides cumulative independent
        # observations. Compare per-operation deltas, never provider totals.
        profile = comparison.Profile.LITELLM
        mapping = (("bad_credential_denied", "identity_denied"),
                   ("draft_denied", "identity_denied"),
                   ("policy_denied", "policy_denied"),
                   ("authorized_inference", "authorized"),
                   ("policy_removed_denied", "policy_denied"),
                   ("gateway_outage", "outage"),
                   ("gateway_recovery", "recovery"),
                   ("budget_exhausted", "budget_denied"),
                   ("retired_denied", "identity_denied"))
        outcomes = {"synthetic_response": "released", "identity_or_scope_denied": "denied",
                    "route_denied": "denied", "gateway_failed": "withheld", "budget_denied": "denied"}
        previous = (0, 0)  # independently verified pristine trial
        for step, case in mapping:
            self.assertEqual(report["checks"][step], "pass")
            row = report["observations"][step]
            outcome = outcomes[row["outcome"]]
            current = (row["reserved_requests"], row["upstream_dispatches"])
            observed = comparison.EffectObservation(profile, case, outcome,
                current[0]-previous[0], current[1]-previous[1], "upstream_successful_dispatch_counter")
            self.assertEqual(comparison.evaluate(profile, case, observed)["status"], "controlled_match")
            previous = current

        self.assertEqual(self.gateway.upstream.request_count(),2)
        self.assertEqual(len(self.gateway.calls),3)
        self.assertNotIn("Bearer",json.dumps(report))
        self.assertFalse(self.run_trial()["passed"])
        self.assertTrue(a.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])
        self.registry.stop(self.engine,"lab-one",GEN)
        self.registry.start(self.engine,"lab-one",GEN)
        self.assertTrue(a.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])
        with self.store._transaction() as db:
            self.assertEqual(db.execute("SELECT lifecycle FROM identities").fetchone(),("retired",))
            self.assertEqual(db.execute("SELECT requests,tokens FROM usage").fetchone(),(3,45))

    def test_counter_epoch_change_fails_and_retires(self):
        def execute(*args):
            if args[2]=="invoke":
                self.epoch="b"*32
            return self.execute(*args)
        report=self.run_trial(execute)
        self.assertFalse(report["passed"])
        self.assertTrue(report["identity_retired"])
        self.assertEqual(report["checks"]["bad_credential_denied"],"failed_or_unavailable")
        self.assertEqual(self.gateway.upstream.request_count(),0)

    def test_reachable_direct_slot_blocks_before_identity(self):
        def execute(*args):
            if args[2]=="isolation":
                return {"gateway":"reachable","upstream":"not_reached"}
            return self.execute(*args)
        report=self.run_trial(execute)
        self.assertFalse(report["passed"])
        self.assertFalse(report["identity_retired"])
        with self.store._transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM identities").fetchone(),(0,))

    def test_failed_outage_preserves_lease_and_retirement(self):
        def execute(*args):
            if args[2]=="invoke" and self.gateway.mode=="error":
                raise OSError("credential sentinel")
            return self.execute(*args)
        report=self.run_trial(execute)
        self.assertFalse(report["passed"])
        self.assertTrue(report["identity_retired"])
        self.assertTrue(report["gateway_recovery_required"])
        self.assertNotIn("sentinel",json.dumps(report))
        self.assertEqual(self.gateway.upstream.request_count(),1)


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0,"private POSIX required")
class EffectTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_effect_file_and_no_network_counter(self):
        path=Path(self.enterContext(TemporaryDirectory())).resolve()/"effect"
        from dashboard.backend.test_model_gateway_contract import parse
        app=PrivateSyntheticUpstream(parse(config()),UPSTREAM_KEY)
        app.enable_effect_observation(path)
        first=effect_snapshot(path)
        self.assertEqual(first["dispatches"],0)
        body=json.dumps({"model":"fixture-chat","messages":[{"role":"user","content":"hello"}],
                         "max_tokens":10}).encode()
        req=scope(GATEWAY_UPSTREAM_IP,UPSTREAM_IP,b"/v1/chat/completions",
                  headers=[(b"authorization",b"Bearer "+UPSTREAM_KEY)],body=body)
        self.assertEqual((await call(app,req,body))[0],200)
        self.assertEqual(effect_snapshot(path),first|{"dispatches":1})
        self.assertEqual((await call(app,scope(UPSTREAM_IP,UPSTREAM_IP,b"/effects","GET")))[0],403)
        self.assertEqual(effect_snapshot(path)["dispatches"],1)
        self.assertEqual((path/"count.json").stat().st_mode & 0o077,0)

    async def test_counter_publish_failure_does_not_claim_success(self):
        path=Path(self.enterContext(TemporaryDirectory())).resolve()/"effect"
        from dashboard.backend.test_model_gateway_contract import parse
        app=PrivateSyntheticUpstream(parse(config()),UPSTREAM_KEY)
        app.enable_effect_observation(path)
        body=json.dumps({"model":"fixture-chat","messages":[{"role":"user","content":"hello"}],
                         "max_tokens":10}).encode()
        req=scope(GATEWAY_UPSTREAM_IP,UPSTREAM_IP,b"/v1/chat/completions",
                  headers=[(b"authorization",b"Bearer "+UPSTREAM_KEY)],body=body)
        with patch.object(app,"_publish_effect",side_effect=OSError("private")):
            self.assertEqual((await call(app,req,body))[0],503)
        self.assertEqual(app.request_count(),1)
        with self.assertRaises((OSError,ValueError)):
            effect_snapshot(path)


class ProbeInputTests(unittest.TestCase):
    def test_invalid_input_no_network(self):
        with patch("dashboard.backend.model_runtime.httpx.Client",side_effect=AssertionError("network")):
            for body in (b"{}", b'x'*513, b'{"route":"chat","authorization":"secret"}'):
                with self.assertRaises(ValueError):
                    workload_probe(body)


if __name__=="__main__":
    unittest.main()
