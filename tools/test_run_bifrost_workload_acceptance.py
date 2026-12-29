"""Controlled Bifrost HTTP, exact inventory fixture, real durable authority."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_http import BifrostApprovalStore, LocalBifrostIngress
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream
from dashboard.backend.model_runtime import workload_probe
from dashboard.backend.test_bifrost_model_http import BifrostGatewayFixture, KEY, UPSTREAM_KEY
from dashboard.backend.test_model_gateway_contract import config, GEN
from dashboard.backend.test_model_http_ingress import running
from tools import model_security_comparison as comparison
from tools import manage_model_deployment as d
from tools import run_bifrost_workload_acceptance as a
from tools import run_model_workload_acceptance as lite
from tools.test_inspect_bifrost_acceptance import Engine

DENIALS={"unauthenticated_inference":"denied","direct_key_inference":"denied",
         "virtual_key_management":"denied","local_storage":"observed"}


class TrialEngine(Engine):
    def _run(self,*args,**kwargs):
        if args[:2]==("container","start"):
            self.calls.append((args,kwargs))
            self.containers[args[2]]["State"].update(Running=True,Status="running")
            self.gateway.mode="normal"
            return ""
        if args[:2]==("container","stop"):
            if self.containers[args[2]]["Config"]["Labels"][d.SERVICE]=="model-gateway":
                self.gateway.mode="outage"
        return super()._run(*args,**kwargs)


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0,"private POSIX fixture required")
class TrialTests(unittest.TestCase):
    def setUp(self):
        tmp=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root=tmp/"profile"
        p=BifrostModelProfile.initialize(self.root,"lab-one")
        self.cfg=p.stage(json.dumps(config("bifrost")).encode())
        p.approve("lab-one",GEN)
        self.store=BifrostApprovalStore(self.root/"authority")
        self.engine=TrialEngine()
        self.registry=d.Registry(tmp/"registry")
        self.registry.initialize()
        self.registry.register(self.engine,self.root,"lab-one",GEN,provider="bifrost")
        self.registry.start(self.engine,"lab-one",GEN,provider="bifrost")
        self.upstream=BifrostSyntheticUpstream(self.cfg,UPSTREAM_KEY)
        up=self.enterContext(running(self.upstream))
        self.gateway=BifrostGatewayFixture(up)
        self.engine.gateway=self.gateway
        port=self.enterContext(running(self.gateway))
        self.port=self.enterContext(running(LocalBifrostIngress(
            self.cfg,self.store,gateway_port=port,gateway_key=KEY)))
        self.epoch="a"*32
        self.extra_attempts=0
        self.denial_checks=0

    def execute(self,engine,cid,operation,data=None):
        role=engine.containers[cid]["Config"]["Labels"][d.SERVICE]
        if operation=="effects":
            self.assertEqual(role,"model-upstream")
            count=self.upstream.request_count()
            return {"epoch":self.epoch,"dispatches":count,"attempts":count+self.extra_attempts}
        if operation=="vendor_denials":
            self.assertEqual(role,"model-gateway")
            self.assertIsNone(data)
            self.denial_checks+=1
            return DENIALS.copy()
        self.assertEqual(role,"model-workload")
        if operation=="isolation":
            return {"gateway":"not_reached","upstream":"not_reached"}
        with patch("dashboard.backend.model_runtime.INGRESS_IP","127.0.0.1"), \
             patch("dashboard.backend.model_runtime.PORT",self.port):
            return workload_probe(data)

    def trial(self,execute=None):
        return a.run(self.registry,lambda:self.engine,"lab-one",GEN,
                     execute=execute or self.execute,wait=lambda _:None)

    def test_trial_authorization_effects_outage_budget_and_retention(self):
        report=self.trial()
        self.assertTrue(report["passed"],report)
        self.assertEqual(report["profile"],"bifrost_synthetic_candidate")
        self.assertEqual(report["qualification"],"not_assessed")
        self.assertEqual(self.denial_checks,2)
        self.assertEqual(report["observations"]["initial_upstream_attempts"],0)
        self.assertEqual(report["observations"]["gateway_outage"]["upstream_attempts"],1)
        self.assertEqual(report["observations"]["gateway_recovery"]["upstream_dispatches"],2)
        self.assertEqual(report["observations"]["budget_exhausted"]["reserved_requests"],3)
        # The controlled HTTP/ledger trial provides cumulative independent
        # observations. Compare per-operation deltas, never provider totals.
        profile = comparison.Profile.BIFROST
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

        self.assertEqual(self.gateway.calls,3)
        self.assertNotIn("Bearer",json.dumps(report))
        self.assertFalse(self.trial()["passed"])
        self.assertTrue(a.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])
        self.registry.stop(self.engine,"lab-one",GEN,provider="bifrost")
        self.assertTrue(a.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])
        self.registry.start(self.engine,"lab-one",GEN,provider="bifrost")
        self.assertTrue(a.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])
        self.assertFalse(lite.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])

    def test_litellm_trial_denies_bifrost_without_probe(self):
        self.assertFalse(lite.run(self.registry,lambda:self.engine,"lab-one",GEN,
                                   execute=lambda *_:self.fail("probe"))["passed"])

    def test_vendor_denial_failure_before_issuing_identity(self):
        def execute(*args):
            if args[2]=="vendor_denials":
                return DENIALS | {"direct_key_inference":"private-sentinel"}
            return self.execute(*args)
        report=self.trial(execute)
        self.assertFalse(report["passed"])
        self.assertFalse(report["identity_retired"])
        self.assertNotIn("sentinel",json.dumps(report))
        self.assertEqual(self.upstream.request_count(),0)

    def test_unexpected_attempt_without_dispatch_fails_and_retires(self):
        def execute(*args):
            if args[2]=="invoke":
                self.extra_attempts+=1
            return self.execute(*args)
        report=self.trial(execute)
        self.assertFalse(report["passed"])
        self.assertTrue(report["identity_retired"])
        self.assertEqual(report["checks"]["bad_credential_denied"],"failed_or_unavailable")

    def test_image_or_isolation_failure_denies_before_trial(self):
        def execute(*args):
            if args[2]=="isolation":
                return {"gateway":"reachable","upstream":"not_reached"}
            return self.execute(*args)
        self.assertFalse(self.trial(execute)["passed"])
        self.assertEqual(self.denial_checks,0)
        self.engine.images.clear()
        self.assertFalse(self.trial(lambda *_:self.fail("probe"))["passed"])

    def test_outage_failure_preserves_lease_and_retires(self):
        def execute(*args):
            if args[2]=="invoke" and self.gateway.mode=="outage":
                raise OSError("private-sentinel")
            return self.execute(*args)
        report=self.trial(execute)
        self.assertTrue(report["gateway_recovery_required"])
        self.assertTrue(report["identity_retired"])
        self.assertFalse(report["passed"])
        self.assertNotIn("sentinel",json.dumps(report))


class InputTests(unittest.TestCase):
    def test_effect_shape_and_command_restrictions(self):
        for value in ({"epoch":"a"*32,"dispatches":0},
                      {"epoch":"a"*32,"dispatches":1,"attempts":0},
                      {"epoch":"a"*32,"dispatches":0,"attempts":True}):
            with self.assertRaises(d.DeploymentError):
                a._effects(value)
        with self.assertRaises(d.DeploymentError):
            a._exec(None,"a"*64,"vendor_denials",b"secret")
        with self.assertRaises(d.DeploymentError):
            lite._exec(None,"a"*64,"vendor_denials")


if __name__=="__main__":
    unittest.main()
