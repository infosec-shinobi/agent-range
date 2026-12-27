"""Independent Bifrost image/inventory fixtures; never actual Docker qualification."""
from contextlib import redirect_stdout
import copy
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import inspect_bifrost_acceptance as a
from tools import manage_model_deployment as d
from tools.test_manage_model_deployment import FakeEngine

GATEWAY = "sha256:" + "a"*64
RUNTIME = "sha256:" + "b"*64
COPY = "sha256:" + "c"*64


class Engine(FakeEngine):
    def __init__(self, arch="amd64"):
        super().__init__()
        self.arch = arch
        self.images = {}
        self.bases = {}
        for name, spec in a._pins().items():
            pin = spec["platforms"]["linux/"+arch]
            repo = "maximhq/bifrost" if name == "bifrost" else "python"
            self.bases[name] = self.images[spec["image"]] = {
                "Id": pin["config_digest"], "Architecture": arch, "Os": "linux",
                "RepoDigests": [repo+"@"+spec["image"].split("@")[1]],
                "RootFS": {"Type": "layers", "Layers": pin["diff_ids"][:]},
                "Config": copy.deepcopy(pin["config"])}

    def _create(self, project):
        super()._create(project)
        for item in self.containers.values():
            role = item["Config"]["Labels"][d.SERVICE]
            gateway = role == "model-gateway"
            image = copy.deepcopy(self.bases["bifrost" if gateway else "python"])
            iid = GATEWAY if gateway else RUNTIME
            image["Id"] = item["Image"] = iid
            image["RootFS"]["Layers"] += [COPY]*(1 if gateway else 4)
            cfg = image["Config"]
            cfg.update(User="65532:65532", WorkingDir="/app", Cmd=None,
                       Entrypoint=item["Config"]["Entrypoint"])
            if not gateway:
                cfg["Env"] += ["PYTHONDONTWRITEBYTECODE=1", "PYTHONUNBUFFERED=1"]
            self.images[iid] = image
            item["Config"].update({k:copy.deepcopy(cfg[k]) for k in
                                   ("Env", "WorkingDir", "Volumes", "ExposedPorts")})

    def _run(self, *args, **kwargs):
        if args[:2] == ("image", "inspect"):
            self.calls.append((args,kwargs))
            if args[2] not in self.images:
                raise OSError("PRIVATE_SENTINEL")
            return json.dumps([self.images[args[2]]])
        return super()._run(*args, **kwargs)


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0, "private non-root POSIX required")
class BifrostAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.tmp/"profile"
        self.profile = BifrostModelProfile.initialize(self.root,"lab-one")
        self.profile.stage(json.dumps(config("bifrost")).encode())
        self.profile.approve("lab-one",GEN)
        self.registry = d.Registry(self.tmp/"registry")
        self.registry.initialize()
        self.engine = Engine()
        self.registry.register(self.engine,self.root,"lab-one",GEN,provider="bifrost")

    def start(self):
        self.registry.start(self.engine,"lab-one",GEN,provider="bifrost")

    def stop(self):
        self.registry.stop(self.engine,"lab-one",GEN,provider="bifrost")

    def observe(self,phase="preflight",generation=GEN,scope="lab-one"):
        before = len(self.engine.calls)
        report = a.inspect(self.registry,lambda:self.engine,phase,scope,generation)
        for args,_ in self.engine.calls[before:]:
            self.assertTrue(args[0]=="info" or args[:2] in {
                ("image","inspect"),("container","ls"),("container","inspect"),
                ("network","ls"),("network","inspect")},args)
        self.assertNotIn("PRIVATE_SENTINEL",json.dumps(report))
        self.assertNotIn(str(self.tmp),json.dumps(report))
        self.assertEqual(report["profile"],"bifrost_synthetic_candidate")
        self.assertEqual(report["qualification"],"not_assessed")
        self.assertEqual(report["control_effectiveness"],"not_assessed")
        self.assertEqual(set(report["outstanding"].values()),{"not_assessed"})
        return report

    def test_two_platforms_each_phase_and_revoked_cleanup(self):
        for arch in ("amd64","arm64"):
            with self.subTest(arch=arch):
                self.engine = Engine(arch)
                self.assertTrue(self.observe()["phase_passed"])
                self.start()
                r = self.observe("running")
                self.assertTrue(r["phase_passed"],r)
                self.assertEqual(set(r["base_images"]),{"python","bifrost"})
                self.assertEqual(r["runtime_images"]["model-gateway"],GATEWAY)
                self.assertFalse(self.observe("cleanup")["phase_passed"])
                if arch=="arm64":
                    self.profile.revoke("lab-one",GEN)
                    self.assertFalse(self.observe("running")["phase_passed"])
                self.stop()
                self.assertTrue(self.observe("cleanup")["phase_passed"])

    def test_pinned_base_config_layer_digest_platform_and_missing(self):
        for name in ("bifrost","python"):
            base = self.engine.bases[name]
            original = copy.deepcopy(base)
            for key,value in (("Id",GATEWAY),("RepoDigests",["foreign@"+base["RepoDigests"][0].split("@")[1]]),
                              ("Architecture","arm64"),("RootFS",{"Type":"layers","Layers":[COPY]}),
                              ("Config",{})):
                with self.subTest(name=name,key=key):
                    base[key] = value
                    self.assertEqual(self.observe()["checks"]["local_pinned_base"],"failed_or_unavailable")
                    base.clear()
                    base.update(copy.deepcopy(original))
        with patch.object(a,"IMAGES_SHA","0"*64):
            self.assertFalse(self.observe()["phase_passed"])
        self.engine.images.clear()
        self.assertFalse(self.observe()["phase_passed"])

    def test_mixed_platform_denied(self):
        ar = Engine("arm64")
        ref = a._pins()["python"]["image"]
        self.engine.images[ref] = ar.images[ref]
        self.assertFalse(self.observe()["phase_passed"])

    def test_derived_runtime_roles_configs_and_layers(self):
        self.start()
        for iid in (GATEWAY,RUNTIME):
            image = self.engine.images[iid]
            original = copy.deepcopy(image)
            for field,value in (("User","root"),("Entrypoint",["bad"]),("Cmd",{}),
                                ("Volumes",{"/foreign":{}}),("Env",["key=PRIVATE_SENTINEL"])):
                with self.subTest(iid=iid,field=field):
                    image["Config"][field] = value
                    self.assertEqual(self.observe("running")["checks"]["runtime_image_relationship"],
                                     "failed_or_unavailable")
                    image.clear()
                    image.update(copy.deepcopy(original))
            image["RootFS"]["Layers"][0] = COPY
            self.assertFalse(self.observe("running")["phase_passed"])
            image.clear()
            image.update(copy.deepcopy(original))
        next(iter(self.engine.containers.values()))["Config"]["Env"].append("PRIVATE_SENTINEL")
        self.assertFalse(self.observe("running")["phase_passed"])

    def test_runtime_readiness_and_replacement(self):
        self.start()
        first = next(iter(self.engine.containers.values()))
        first["State"]["Health"]["Status"] = "unhealthy"
        self.assertEqual(self.observe("running")["checks"]["self_readiness"],"failed_or_unavailable")
        first["State"]["Health"]["Status"] = "healthy"
        orig = a._runtime_images
        def replace(engine, containers, bases):
            ids = orig(engine,containers,bases)
            first["Image"] = COPY
            return ids
        with patch.object(a,"_runtime_images",side_effect=replace):
            self.assertFalse(self.observe("running")["phase_passed"])

    def test_wrong_provider_other_lease_and_daemon(self):
        root = self.tmp/"lite"
        p = ModelProfile.initialize(root,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        self.registry.register(self.engine,root,"lab-two",GEN)
        for phase in ("preflight","running","cleanup"):
            self.assertFalse(self.observe(phase,scope="lab-two")["phase_passed"])
        self.engine.fail_config = True
        with self.assertRaises(OSError):
            self.registry.start(self.engine,"lab-two",GEN)
        self.assertEqual(self.observe()["checks"]["empty_project"],"failed_or_unavailable")
        self.registry.stop(self.engine,"lab-two",GEN)
        self.engine.identity.server_id = "other"
        self.assertFalse(self.observe()["phase_passed"])

    def test_new_generation_and_retained_authority(self):
        other = "b"*32
        self.profile.stage(json.dumps(config("bifrost")|{"generation":other}).encode())
        self.profile.approve("lab-one",other,previous=GEN)
        self.assertFalse(self.observe()["phase_passed"])
        self.assertTrue(self.observe(generation=other)["phase_passed"])
        self.assertFalse(self.observe("cleanup",generation=other)["phase_passed"])
        self.assertTrue(self.observe("cleanup")["phase_passed"])
        (self.root/"authority/model-approvals.sqlite").unlink()
        self.assertEqual(self.observe("cleanup")["checks"]["authority_retained"],"failed_or_unavailable")


class InputTests(unittest.TestCase):
    def test_invalid_generation_not_echoed_and_windows_denied(self):
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(a.main(["preflight","lab-one","PRIVATE_SENTINEL"]),1)
        self.assertNotIn("PRIVATE_SENTINEL",out.getvalue())
        with patch.object(d.os,"name","nt"):
            r = a.inspect(None,lambda:self.fail("engine called"),"preflight","lab-one",GEN)
        self.assertFalse(r["phase_passed"])


if __name__ == "__main__":
    unittest.main()
