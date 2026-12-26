"""Controlled Docker inventory fixtures; no actual Docker acceptance claim."""
import copy
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import inspect_model_acceptance as a
from tools import manage_model_deployment as d
from tools.test_manage_model_deployment import FakeEngine


BASE_ID = a._pin()["platforms"]["linux/amd64"]["config_digest"]
LAYER = "sha256:" + "1"*64
COPY = "sha256:" + "2"*64
GATEWAY_ID = "sha256:" + "3"*64
RUNTIME_ID = "sha256:" + "4"*64


class AcceptanceEngine(FakeEngine):
    def __init__(self):
        super().__init__()
        pin = a._pin()
        self.base = {"Id": BASE_ID, "Os": "linux", "Architecture": "amd64",
                     "RepoDigests": ["ghcr.io/berriai/litellm@" + pin["index_digest"]],
                     "RootFS": {"Type": "layers", "Layers": [LAYER]},
                     "Config": {"User": "65532:65532", "Entrypoint": pin["declared_entrypoint"],
                                "WorkingDir": "/app", "Env": ["secret=PRIVATE_SENTINEL"],
                                "ExposedPorts": {f"{port}/tcp": {} for port in pin["declared_ports_tcp"]}}}
        self.images = {}
        self.images[pin["image"]] = self.base

    def _create(self, project):
        super()._create(project)
        for item in self.containers.values():
            role = item["Config"]["Labels"][d.SERVICE]
            is_gateway = role == "model-gateway"
            iid = GATEWAY_ID if is_gateway else RUNTIME_ID
            entry = ["python", "/app/agent-range-entrypoint.py"] if is_gateway else [
                "python", "-m", "dashboard.backend.model_runtime"]
            cmd = [] if is_gateway else [role.removeprefix("model-")]
            image = copy.deepcopy(self.base)
            image["Id"] = iid
            image["RootFS"]["Layers"].append(COPY)
            image["Config"]["Entrypoint"] = entry
            self.images[iid] = image
            item["Image"] = iid
            item["Config"].update(Entrypoint=entry, Cmd=cmd, Env=image["Config"]["Env"][:])

    def _run(self, *args, **kwargs):
        if args[:2] == ("image", "inspect"):
            self.calls.append((args, kwargs))
            if args[2] not in self.images:
                raise OSError("PRIVATE_SENTINEL")
            return json.dumps([self.images[args[2]]])
        return super()._run(*args, **kwargs)


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0, "private non-root POSIX required")
class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.tmp/"profile"
        self.profile = ModelProfile.initialize(self.root, "lab-one")
        self.profile.stage(json.dumps(config()).encode())
        self.profile.approve("lab-one", GEN)
        self.registry = d.Registry(self.tmp/"registry")
        self.registry.initialize()
        self.engine = AcceptanceEngine()
        self.registry.register(self.engine, self.root, "lab-one", GEN)

    def inspect(self, phase="preflight", generation=GEN):
        before = list(self.engine.mutations())
        report = a.inspect(self.registry, lambda: self.engine, phase, "lab-one", generation)
        self.assertEqual(before, self.engine.mutations())
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(report))
        self.assertNotIn(str(self.tmp), json.dumps(report))
        self.assertEqual(report["control_effectiveness"], "not_assessed")
        self.assertEqual(report["qualification"], "not_assessed")
        self.assertEqual(set(report["outstanding"].values()), {"not_assessed"})
        return report

    def start(self):
        self.registry.start(self.engine, "lab-one", GEN)

    def test_scope_preflight_running_cleanup(self):
        self.assertTrue(self.inspect()["phase_passed"])
        self.start()
        report = self.inspect("running")
        self.assertTrue(report["phase_passed"])
        self.assertEqual(report["runtime_images"]["model-gateway"], GATEWAY_ID)
        self.assertFalse(self.inspect("cleanup")["phase_passed"])
        self.registry.stop(self.engine, "lab-one", GEN)
        self.assertTrue(self.inspect("cleanup")["phase_passed"])
        self.assertFalse(self.inspect("running")["phase_passed"])

    def test_other_scope_lease_blocks_preflight_even_without_resources(self):
        root = self.tmp/"other"
        other = ModelProfile.initialize(root, "lab-two")
        other.stage(json.dumps(config() | {"scope_id": "lab-two"}).encode())
        other.approve("lab-two", GEN)
        self.registry.register(self.engine, root, "lab-two", GEN)
        self.engine.fail_config = True
        with self.assertRaises(OSError):
            self.registry.start(self.engine, "lab-two", GEN)
        self.assertFalse(self.engine.containers)
        self.assertFalse(self.engine.networks)
        report = self.inspect()
        self.assertEqual(report["checks"]["local_pinned_base"], "pass")
        self.assertEqual(report["checks"]["empty_project"], "failed_or_unavailable")
        self.registry.stop(self.engine, "lab-two", GEN)
        self.assertTrue(self.inspect()["phase_passed"])

    def test_wrong_digest_metadata_platform_or_missing_base(self):
        original = copy.deepcopy(self.engine.base)
        for field, value in (("Id", "sha256:" + "e"*64), ("RepoDigests", []),
                             ("Architecture", "arm"), ("Config", {}), ("RootFS", {})):
            with self.subTest(field=field):
                self.engine.base.update({field: value})
                report = self.inspect()
                self.assertEqual(report["checks"]["local_pinned_base"], "failed_or_unavailable")
                self.assertEqual(report["checks"]["empty_project"], "not_run")
                self.engine.base.clear()
                self.engine.base.update(copy.deepcopy(original))
        self.engine.images.clear()
        self.assertFalse(self.inspect()["phase_passed"])

    def test_arm64_config_matches_only_its_platform(self):
        pin = a._pin()
        self.engine.base.update(Architecture="arm64",
                                Id=pin["platforms"]["linux/arm64"]["config_digest"])
        self.assertTrue(self.inspect()["phase_passed"])
        self.engine.base["Architecture"] = "amd64"
        self.assertFalse(self.inspect()["phase_passed"])

    def test_approval_and_daemon_required(self):
        self.engine.identity.server_id = "different"
        self.assertEqual(self.inspect()["checks"]["approved_registration"], "failed_or_unavailable")
        self.engine.identity.server_id = "fixture-daemon-1"
        self.profile.revoke("lab-one", GEN)
        self.assertFalse(self.inspect()["phase_passed"])

    def test_generation_rotation_preflight(self):
        other = "b"*32
        self.profile.stage(json.dumps(config() | {"generation": other}).encode())
        self.profile.approve("lab-one", other, previous=GEN)
        self.assertFalse(self.inspect()["phase_passed"])
        self.assertTrue(self.inspect(generation=other)["phase_passed"])

    def test_running_does_not_accept_wrong_layer_or_entrypoint_or_environment(self):
        self.start()
        gateway = next(c for c in self.engine.containers.values() if c["Image"] == GATEWAY_ID)
        self.engine.images[GATEWAY_ID]["RootFS"]["Layers"][0] = COPY
        self.assertEqual(self.inspect("running")["checks"]["runtime_image_relationship"],
                         "failed_or_unavailable")
        self.engine.images[GATEWAY_ID]["RootFS"]["Layers"][0] = LAYER
        gateway["Config"]["Cmd"] = ["unexpected"]
        self.assertFalse(self.inspect("running")["phase_passed"])
        gateway["Config"]["Cmd"] = []
        gateway["Config"]["Env"].append("PRIVATE_SENTINEL")
        self.assertFalse(self.inspect("running")["phase_passed"])

    def test_unhealthy_is_not_ready(self):
        self.start()
        next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        report = self.inspect("running")
        self.assertEqual(report["checks"]["runtime_image_relationship"], "pass")
        self.assertEqual(report["checks"]["self_readiness"], "failed_or_unavailable")
        self.assertFalse(report["phase_passed"])

    def test_cleanup_after_revocation_and_missing_authority(self):
        self.start()
        self.profile.revoke("lab-one", GEN)
        self.registry.stop(self.engine, "lab-one", GEN)
        self.assertTrue(self.inspect("cleanup")["phase_passed"])
        (self.root/"authority/model-approvals.sqlite").unlink()
        self.assertEqual(self.inspect("cleanup")["checks"]["authority_retained"], "failed_or_unavailable")

    def test_no_engine_is_unavailable_not_pass(self):
        def unavailable():
            raise OSError("PRIVATE_SENTINEL")
        report = a.inspect(self.registry, unavailable, "preflight", "lab-one", GEN)
        self.assertFalse(report["phase_passed"])
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(report))
        self.assertEqual(report["checks"]["approved_registration"], "failed_or_unavailable")

    def test_second_inspection_detects_replacement(self):
        self.start()
        original = a._runtime_images
        def replace(engine, containers, base):
            value = original(engine, containers, base)
            next(iter(engine.containers.values()))["Image"] = "sha256:" + "f"*64
            return value
        with patch.object(a, "_runtime_images", side_effect=replace):
            self.assertFalse(self.inspect("running")["phase_passed"])


class InputTests(unittest.TestCase):
    def test_invalid_generation_is_not_echoed(self):
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(a.main(["preflight", "lab-one", "PRIVATE_SENTINEL"]), 1)
        self.assertNotIn("PRIVATE_SENTINEL", out.getvalue())

    def test_native_windows_refuses_without_engine(self):
        with patch.object(d.os, "name", "nt"):
            report = a.inspect(None, lambda: self.fail("engine called"), "preflight", "lab-one", GEN)
        self.assertFalse(report["phase_passed"])


if __name__ == "__main__":
    unittest.main()
