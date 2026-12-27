"""Registered Bifrost orchestration with real SQLite and controlled Docker fixture."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from dashboard.backend.test_model_provider import payload
from tools import inspect_model_acceptance as inspect
from tools import manage_model_deployment as d
from tools import run_model_workload_acceptance as trial
from tools.test_manage_model_deployment import FakeEngine


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0,"private non-root POSIX deployment required")
class BifrostDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry=d.Registry(self.tmp/"registry")
        self.registry.initialize()
        self.engine=FakeEngine()
        self.root=self.tmp/"bifrost"
        self.profile=BifrostModelProfile.initialize(self.root,"lab-one")
        self.cfg=self.profile.stage(json.dumps(config("bifrost")).encode())
        self.profile.approve("lab-one",GEN)
        self.register()

    def register(self):
        self.registry.register(self.engine,self.root,"lab-one",GEN,provider="bifrost")

    def start(self,generation=GEN):
        return self.registry.start(self.engine,"lab-one",generation,provider="bifrost")

    def stop(self,generation=GEN):
        return self.registry.stop(self.engine,"lab-one",generation,provider="bifrost")

    def row(self,scope="lab-one"):
        with self.registry.locked() as db:
            return self.registry._row(db,scope)

    def gateway(self):
        return next(i for i in self.engine.containers.values() if i["Config"]["Labels"][d.SERVICE]=="model-gateway")

    def test_exact_launch_manifest_scope_and_cleanup(self):
        result=self.start()
        self.assertEqual(result["provider"],"bifrost")
        self.assertEqual(result["control_effectiveness"],"not_assessed")
        self.assertTrue(all(r["readiness"]=="ready" for r in result["services"].values()))
        manifest=self.engine.manifest
        gateway=manifest["services"]["model-gateway"]
        self.assertEqual(gateway["build"]["dockerfile"],"services/bifrost-model-gateway/Dockerfile")
        self.assertEqual(gateway["tmpfs"][1],"/app/data:"+d._data_tmpfs())
        for svc in manifest["services"].values():
            self.assertEqual(svc["profiles"],[d.BIFROST_PROFILE])
            self.assertEqual(svc["labels"][d.PROVIDER],"bifrost")
        for net in manifest["networks"].values():
            self.assertEqual(net["labels"][d.PROVIDER],"bifrost")
        raw=self.engine.manifest_path.read_text()
        self.assertNotIn("$",raw)
        for key in ("gateway.key","upstream.key"):
            self.assertNotIn((self.root/"bundles/lab-one"/GEN/"gateway"/key).read_text(),raw)
        for args,_ in self.engine.calls:
            if args[0]=="compose":
                self.assertEqual(args[args.index("--profile")+1],d.BIFROST_PROFILE)
        self.assertEqual(self.stop()["services"]["model-gateway"]["deployment"],"absent")
        self.assertIsNone(self.row()["lease"])
        self.assertFalse(self.engine.containers or self.engine.networks)
        self.assertTrue((self.root/"authority/model-approvals.sqlite").is_file())

    def test_wrong_provider_and_candidate_digest_fail_before_mutation(self):
        with self.assertRaisesRegex(d.DeploymentError,"deployment_provider_denied"):
            self.registry.start(self.engine,"lab-one",GEN)
        with self.assertRaisesRegex(d.DeploymentError,"candidate_changed"):
            with patch.object(d,"BIFROST_SPEC_SHA","0"*64):
                self.start()
        self.assertIsNone(self.row()["lease"])
        self.assertFalse(self.engine.mutations())

    def test_bifrost_mount_and_provider_identity_refuse_cleanup(self):
        self.start()
        gateway=self.gateway()
        before=len(self.engine.mutations())
        tmp=gateway["HostConfig"]["Tmpfs"]
        correct=tmp["/app/data"]
        for bad in (None, correct.replace("size=128m","size=256m"),correct.replace("noexec,",""),
                    correct.replace("uid="+str(os.getuid()),"uid=0"),correct+",rw"):
            with self.subTest(bad=bad):
                if bad is None:
                    tmp.pop("/app/data",None)
                else:
                    tmp["/app/data"]=bad
                with self.assertRaisesRegex(d.DeploymentError,"runtime_mount_denied"):
                    self.stop()
        tmp["/app/data"]=correct
        gateway["Mounts"].append({"Type":"volume","Destination":"/app/data","Source":"anonymous","RW":True})
        with self.assertRaisesRegex(d.DeploymentError,"runtime_mount_denied"):
            self.stop()
        gateway["Mounts"].pop()
        gateway["Config"]["Entrypoint"]=["python"]
        with self.assertRaisesRegex(d.DeploymentError,"runtime_provider_denied"):
            self.stop()
        gateway["Config"]["Entrypoint"]=["/agent-range-bifrost"]
        gateway["Config"]["Cmd"]={}
        with self.assertRaisesRegex(d.DeploymentError,"runtime_provider_denied"):
            self.stop()
        gateway["Config"]["Cmd"]=[]
        gateway["Config"]["Labels"].pop(d.PROVIDER)
        with self.assertRaisesRegex(d.DeploymentError,"container_ownership_denied"):
            self.stop()
        gateway["Config"]["Labels"][d.PROVIDER]="bifrost"
        net=next(iter(self.engine.networks.values()))
        net["Labels"].pop(d.PROVIDER)
        with self.assertRaisesRegex(d.DeploymentError,"network_ownership_denied"):
            self.stop()
        net["Labels"][d.PROVIDER]="bifrost"
        self.assertEqual(len(self.engine.mutations()),before)
        self.assertIsNotNone(self.row()["lease"])
        self.stop()

    def test_provider_exact_status_stop_and_legacy_acceptance_denial(self):
        self.start()
        for method in (self.registry.status,self.registry.stop):
            with self.assertRaisesRegex(d.DeploymentError,"deployment_identity_conflict"):
                method(self.engine,"lab-one",GEN)
        before=len(self.engine.mutations())
        for phase in ("preflight","running","cleanup"):
            report=inspect.inspect(self.registry,lambda:self.engine,phase,"lab-one",GEN)
            self.assertFalse(report["phase_passed"])
        # Legacy acceptance must never issue an inference or mutate Bifrost.
        result=trial.run(self.registry,lambda:self.engine,"lab-one",GEN)
        self.assertFalse(result["passed"])
        self.assertEqual(len(self.engine.mutations()),before)
        self.stop()
        self.assertFalse(inspect.inspect(self.registry,lambda:self.engine,"cleanup","lab-one",GEN)["phase_passed"])
        self.assertFalse(trial.retained(self.registry,lambda:self.engine,"lab-one",GEN)["passed"])

    def test_failed_lease_blocks_litellm_even_with_empty_daemon(self):
        other=self.tmp/"lite"
        p=ModelProfile.initialize(other,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        self.registry.register(self.engine,other,"lab-two",GEN)
        self.engine.fail_config=True
        with self.assertRaises(OSError):
            self.start()
        self.assertEqual(self.row()["provider"],"bifrost")
        with self.assertRaisesRegex(d.DeploymentError,"deployment_slot_reserved"):
            self.registry.start(self.engine,"lab-two",GEN)
        self.assertFalse(self.engine.mutations())
        self.stop()
        self.engine.fail_config=False
        self.registry.start(self.engine,"lab-two",GEN)

    def test_provider_rotation_same_root_preserves_prior_usage(self):
        self.start()
        new="b"*32
        lite=ModelProfile(self.root)
        cfg=lite.stage(json.dumps(config()|{"generation":new}).encode())
        lite.approve("lab-one",new,previous=GEN)
        with self.assertRaisesRegex(d.DeploymentError,"deployment_already_reserved"):
            self.registry.start(self.engine,"lab-one",new)
        self.stop()
        result=self.registry.start(self.engine,"lab-one",new)
        self.assertEqual(result["provider"],"litellm")
        store=ApprovalStore(self.root/"authority")
        token=store.issue(cfg,"agent-one")
        store.transition(cfg,"agent-one","draft","active")
        store.policy(cfg,"agent-one","chat",True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg,store).invoke(payload(),authorization="Bearer "+token).outcome,"synthetic_response")
        self.registry.stop(self.engine,"lab-one",new)
        third="c"*32
        self.profile.stage(json.dumps(config("bifrost")|{"generation":third}).encode())
        self.profile.approve("lab-one",third,previous=new)
        self.assertEqual(self.start(third)["provider"],"bifrost")
        self.stop(third)
        with closing(sqlite3.connect(self.root/"authority/model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT generation,requests,tokens FROM usage ORDER BY generation").fetchall(),[(GEN,0,0),(new,1,15),(third,0,0)])

    def test_litellm_failed_lease_blocks_bifrost_and_foreign_daemon(self):
        other=self.tmp/"lite"
        p=ModelProfile.initialize(other,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        self.registry.register(self.engine,other,"lab-two",GEN)
        self.engine.fail_config=True
        with self.assertRaises(OSError):
            self.registry.start(self.engine,"lab-two",GEN)
        self.engine.fail_config=False
        with self.assertRaisesRegex(d.DeploymentError,"deployment_slot_reserved"):
            self.start()
        self.registry.stop(self.engine,"lab-two",GEN)
        self.engine.identity.server_id="other-daemon"
        with self.assertRaisesRegex(d.DeploymentError,"daemon_conflict"):
            self.start()
        self.assertFalse(self.engine.mutations())
        self.engine.identity.server_id="fixture-daemon-1"
        self.start()
        # Emergency revocation never requires successful provider readiness
        # or an active approval to clean up the exact registered resources.
        self.profile.revoke("lab-one",GEN)
        self.stop()

    def test_role_tamper_and_revocation_fail_closed(self):
        key=self.root/"bundles/lab-one"/GEN/"gateway/upstream.key"
        raw=key.read_bytes()
        key.write_bytes(b"a"*43)
        with self.assertRaises(ValueError):
            self.start()
        key.write_bytes(raw)
        self.profile.revoke("lab-one",GEN)
        with self.assertRaises(ValueError):
            self.start()
        self.assertFalse(self.engine.mutations())

    def test_v1_explicit_upgrade_keeps_active_litellm_lease(self):
        # Reconstruct the exact legacy version/table, not an automatically
        # created second registry or a fresh authority.
        other=self.tmp/"lite"
        p=ModelProfile.initialize(other,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        with self.registry.locked() as db,db:
            db.execute("DELETE FROM deployments")
            db.execute("ALTER TABLE deployments DROP COLUMN provider")
            db.execute("UPDATE version SET version=1")
        self.registry.register(self.engine,other,"lab-two",GEN)
        self.registry.start(self.engine,"lab-two",GEN)
        before=self.row("lab-two")
        with self.assertRaisesRegex(d.DeploymentError,"registry_upgrade_required"):
            self.register()
        with self.registry.locked() as db:
            self.assertEqual(self.registry._version(db),1)
        self.registry.upgrade()
        self.assertEqual(self.row("lab-two"),before)
        with self.assertRaisesRegex(d.DeploymentError,"registry_upgrade_denied"):
            self.registry.upgrade()
        self.register()
        self.assertEqual(self.registry.status(self.engine,"lab-two",GEN)["provider"],"litellm")
        self.registry.stop(self.engine,"lab-two",GEN)
        self.start()
        self.stop()
