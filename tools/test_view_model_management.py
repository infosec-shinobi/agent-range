"""Controlled H05b2 join; local protected stores and inert Docker fixture."""
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d, observe_model_deployment as observe
from tools.manage_model_binding import review
from tools.test_manage_model_binding import _edit
from tools.test_observe_model_deployment import ScopedEngine
from tools.view_model_management import view


class PlatformTests(unittest.TestCase):
    def test_unsupported_no_effect(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("tools.manage_model_deployment.os.name", "nt"):
                result = view(root/"registry", root/"desired", scope="lab-one",
                              engine_factory=lambda: self.fail("engine invoked"))
            self.assertEqual(result["registered"]["state"], "unavailable")
            self.assertEqual(result["desired"]["state"], "unavailable")
            self.assertFalse(list(root.iterdir()))


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class JoinTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry = d.Registry(self.root/"registry")
        self.registry.initialize()
        self.engine = ScopedEngine()
        self.selection = OwnerSelectionStore.initialize(self.root/"desired", expected_scope="lab-one")

    def register(self, provider="litellm", *, enroll=True, start=True, sealed=True):
        cls = ModelProfile if provider == "litellm" else BifrostModelProfile
        profile = cls.initialize(self.root/"profile", "lab-one")
        cfg = (profile.stage_sealed if sealed else profile.stage)(json.dumps(config(provider)).encode())
        profile.approve("lab-one", GEN)
        self.registry.register(self.engine, profile._root, "lab-one", GEN, provider=provider)
        self.selection.edit(_edit("lab-one", 0, provider))
        if enroll:
            review(self.registry.path, self.selection._root, scope="lab-one", enroll=True)
        if start:
            self.registry.start(self.engine, "lab-one", GEN, provider=provider)
        return profile, cfg

    def sample(self, selection=None, **kwargs):
        return view(self.registry.path, selection or self.selection._root,
                    scope="lab-one", engine_factory=lambda: self.engine, **kwargs)

    def test_offline_unregistered(self):
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon invoked")):
            r = self.sample()
        self.assertEqual(r["desired"], {"state":"local_only","revision":0,"gateway":"none",
                                       "upstream":None,"opt_in":False})
        self.assertEqual(r["registered"]["state"], "unregistered")
        self.assertEqual(r["observed"]["result"], "not_registered")
        self.assertEqual(r["observed"]["provenance"], "matched")

    def test_litellm_exact_read_only_closed(self):
        profile, _ = self.register()
        files = [p for p in self.root.rglob("*") if p.is_file()]
        before = {p:p.read_bytes() for p in files}
        r = self.sample()
        self.assertEqual(r["desired"]["state"], "canonical")
        self.assertEqual(r["canonical_binding"], "verified")
        self.assertEqual(r["registered_approval"], "current")
        self.assertEqual(r["bundle_integrity"], "verified")
        self.assertEqual(r["intent_relation"], "provider_match")
        self.assertEqual(r["observed"]["coverage"], "complete")
        self.assertEqual(r["applied"], {"state":"not_recorded","revision":None})
        self.assertEqual(r["drift"], [])
        self.assertEqual(r["managed_apply"], "blocked_lifecycle")
        self.assertEqual(r["runtime_qualification"], "not_assessed")
        self.assertEqual(r["control_effectiveness"], "not_assessed")
        self.assertEqual(before, {p:p.read_bytes() for p in files})
        payload = json.dumps(r)
        for private in (GEN, "lab-one", str(self.root), *self.engine.containers,
                        *self.engine.networks, (profile._path("lab-one",GEN)/"gateway/gateway.key").read_text()):
            self.assertNotIn(private, payload)

    def test_bifrost_provider_mismatch(self):
        self.register("bifrost")
        self.assertEqual(self.sample()["registered_approval"], "current")
        self.selection.edit(_edit("lab-one", 1, "litellm"))
        r = self.sample()
        self.assertEqual(r["registered"]["gateway"], "bifrost")
        self.assertEqual(r["intent_relation"], "provider_mismatch")
        self.assertIn("desired_provider_mismatch", r["drift"])
        self.assertEqual(r["observed"]["coverage"], "complete")

    def test_disabled_revoked_and_missing_authority(self):
        profile, cfg = self.register()
        self.selection.edit(_edit("lab-one", 1, "none"))
        profile.revoke_config(cfg)
        r = self.sample()
        self.assertEqual(r["intent_relation"], "disabled")
        self.assertEqual(r["registered_approval"], "not_current")
        self.assertIn("disabled_intent_resources_present", r["drift"])
        self.assertEqual(r["observed"]["coverage"], "complete")
        shutil.rmtree(profile._root)
        r = self.sample()
        self.assertEqual(r["canonical_binding"], "unavailable")
        self.assertEqual(r["registered_approval"], "unknown")
        self.assertEqual(r["observed"]["coverage"], "complete")

    def test_alternate_store_conflict(self):
        self.register()
        other = OwnerSelectionStore.initialize(self.root/"other", expected_scope="lab-one")
        r = self.sample(other._root)
        self.assertEqual(r["canonical_binding"], "conflict")
        self.assertEqual(r["desired"]["state"], "conflict")
        self.assertIsNone(r["desired"]["revision"])
        self.assertEqual(r["registered_approval"], "unknown")
        self.assertEqual(r["observed"]["coverage"], "complete")

    def test_unenrolled_then_unsealed(self):
        self.register(enroll=False, sealed=False, start=False)
        r = self.sample()
        self.assertEqual(r["canonical_binding"], "not_enrolled")
        self.assertEqual(r["desired"]["state"], "local_only")
        review(self.registry.path, self.selection._root, scope="lab-one", enroll=True)
        r = self.sample()
        self.assertEqual(r["bundle_integrity"], "unsealed")
        self.assertIn("registered_bundle_unsealed", r["drift"])
        self.assertIn("enabled_intent_inventory_empty", r["drift"])

    def test_revision_changed_during_capture(self):
        self.register()
        real = observe.capture
        def capture(*args, **kwargs):
            snap = real(*args, **kwargs)
            self.selection.edit(_edit("lab-one", 1, "none"))
            return snap
        with patch.object(observe, "capture", side_effect=capture):
            r = self.sample()
        self.assertEqual(r["desired_revision_check"], "changed")
        self.assertEqual(r["desired"]["revision"], 2)
        self.assertEqual(r["observed"]["provenance"], "matched")

    def test_lease_changed_during_capture(self):
        self.register(start=False)
        real = observe.capture
        def capture(*args, **kwargs):
            snap = real(*args, **kwargs)
            self.registry.start(self.engine, "lab-one", GEN)
            return snap
        with patch.object(observe, "capture", side_effect=capture):
            r = self.sample()
        self.assertEqual(r["registered"]["lease"], "reserved")
        self.assertEqual(r["observed"]["provenance"], "changed")
        self.assertEqual(r["observed"]["result"], "conflict")
        self.assertTrue(all(x["deployment"] == "unknown" for x in r["observed"]["services"].values()))

    def test_stale_and_partial(self):
        self.register()
        self.engine.containers.clear()
        for net in self.engine.networks.values():
            net["Containers"].clear()
        self.assertIn("inventory_partial", self.sample()["drift"])
        times = iter((0, 31))
        r = self.sample(monotonic=lambda: next(times))
        self.assertEqual(r["observed"]["result"], "stale")
        self.assertEqual(r["observed"]["coverage"], "unknown")

    def test_generation_changed_during_capture(self):
        profile, _ = self.register(start=False)
        real = observe.capture
        def capture(*args, **kwargs):
            snap = real(*args, **kwargs)
            new = "d"*32
            profile.stage_sealed(json.dumps(config() | {"generation":new}).encode())
            profile.approve("lab-one", new, previous=GEN)
            self.registry.start(self.engine, "lab-one", new)
            return snap
        with patch.object(observe, "capture", side_effect=capture):
            r = self.sample()
        self.assertEqual(r["registered_approval"], "current")
        self.assertEqual(r["observed"]["provenance"], "changed")
        self.assertEqual(r["observed"]["coverage"], "unknown")
        self.assertIn("registration_changed_during_capture", r["drift"])

    def test_registered_during_unregistered_capture(self):
        real = observe.capture
        def capture(*args, **kwargs):
            snap = real(*args, **kwargs)
            self.register()
            return snap
        with patch.object(observe, "capture", side_effect=capture):
            r = self.sample()
        self.assertEqual(r["registered"]["state"], "registered")
        self.assertEqual(r["observed"]["provenance"], "changed")
        self.assertEqual(r["observed"]["result"], "conflict")

    def test_neighbor_not_joined(self):
        self.register()
        neighbor = ModelProfile.initialize(self.root/"neighbor", "lab-two")
        neighbor.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        neighbor.approve("lab-two", GEN)
        self.registry.register(self.engine, neighbor._root, "lab-two", GEN)
        other = OwnerSelectionStore.initialize(self.root/"other", expected_scope="lab-two")
        self.assertEqual(self.sample()["observed"]["coverage"], "complete")
        r = view(self.registry.path, other._root, scope="lab-two",
                 engine_factory=lambda: self.engine)
        self.assertNotEqual(r["observed"]["coverage"], "complete")
        self.assertEqual(r["registered"]["lease"], "unreserved")
        self.assertTrue(self.engine.containers)

    def test_coordinated_key_substitution_does_not_verify(self):
        profile, _ = self.register()
        bundle = profile._path("lab-one", GEN)
        replacement = profile._new_gateway_key()
        for role in ("ingress", "gateway"):
            (bundle/role/"gateway.key").write_bytes(replacement)
        profile.load("lab-one", GEN)
        r = self.sample()
        self.assertEqual(r["canonical_binding"], "verified")
        self.assertEqual(r["bundle_integrity"], "invalid")
        self.assertEqual(r["registered_approval"], "unknown")
        self.assertIn("registered_bundle_invalid", r["drift"])
        self.assertEqual(r["observed"]["coverage"], "complete")
