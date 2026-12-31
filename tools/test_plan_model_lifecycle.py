"""H05c1a controlled lifecycle preview with protected owner state."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d
from tools.manage_model_binding import review
from tools.plan_model_lifecycle import PlanDenied, main, preview
from tools.test_manage_model_binding import _edit
from tools.test_observe_model_deployment import ScopedEngine


class RequestTests(unittest.TestCase):
    def test_invalid_actions_and_revisions_before_storage(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for action, revision in (("exec", 1), ("apply", True), ("apply", -1),
                                     ("apply", 2**53), (["apply"], 1), ("apply", "1")):
                with self.assertRaisesRegex(PlanDenied, "^invalid_plan_request$"):
                    preview(root/"reg", root/"desired", scope="lab-one", action=action,
                            expected_revision=revision, engine_factory=lambda: self.fail("engine"))
            self.assertFalse(list(root.iterdir()))

    def test_unsupported_platform_denial(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("tools.manage_model_deployment.os.name", "nt"):
                with self.assertRaisesRegex(PlanDenied, "^plan_prerequisite_denied$"):
                    preview(root/"reg", root/"desired", scope="lab-one", action="apply",
                            expected_revision=1, engine_factory=lambda: self.fail("engine"))
            self.assertFalse(list(root.iterdir()))


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry = d.Registry(self.root/"registry")
        self.registry.initialize()
        self.selection = OwnerSelectionStore.initialize(self.root/"selection", expected_scope="lab-one")
        self.engine = ScopedEngine()

    def register(self, provider="litellm", *, sealed=True, enroll=True, start=False):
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

    def plan(self, action="apply", revision=1, **kwargs):
        return preview(self.registry.path, self.selection._root, scope="lab-one",
                       action=action, expected_revision=revision,
                       engine_factory=lambda: self.engine, **kwargs)

    def deny(self, reason, action="apply", revision=1, **kwargs):
        with self.assertRaisesRegex(PlanDenied, "^"+reason+"$"):
            self.plan(action, revision, **kwargs)

    def test_offline_unregistered_and_rollback_no_engine(self):
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("selection_disabled", revision=0)
            self.deny("rollback_history_unavailable", "rollback", 0)
            self.selection.edit(_edit("lab-one", 0, "litellm"))
            self.deny("registration_required")
            self.deny("rollback_history_unavailable", "rollback")
        self.assertEqual(self.selection.read().revision, 1)

    def test_litellm_apply_read_only_preview_and_closed_output(self):
        profile, _ = self.register()
        files = [p for p in self.root.rglob("*") if p.is_file()]
        before = {p:p.read_bytes() for p in files}
        calls = len(self.engine.calls)
        result = self.plan()
        self.assertEqual(result.summary(), {
            "schema_version":1,"state_kind":"model_gateway_lifecycle_preview",
            "status":"reviewable_not_authorized","action":"apply","desired_revision":1,
            "gateway":"litellm","transition":"start_registered_generation",
            "requires_downtime":False,"applied_revision":None,"operation_record":"not_recorded",
            "execution":"blocked","runtime_qualification":"not_assessed"})
        self.assertEqual(result.registration.generation, GEN)
        self.assertIsNone(result.registration.lease)
        self.assertEqual(result.resources[:2], ((), ()))
        text = json.dumps(result.summary()) + repr(result)
        for private in (GEN, "lab-one", str(self.root), result.registration.authority_binding,
                        result.registration.daemon, result.registration.project,
                        (profile._path("lab-one",GEN)/"gateway/gateway.key").read_text()):
            self.assertNotIn(private, text)
        self.assertEqual(before, {p:p.read_bytes() for p in files})
        self.assertTrue(all(a[0]=="info" or a[:2] in (("container","ls"),("network","ls"),
                                                    ("container","inspect"),("network","inspect"))
                            for a,_ in self.engine.calls[calls:]))
        self.deny("deployment_not_reserved", "restart")

    def test_bifrost_apply_and_same_generation_restart(self):
        self.register("bifrost")
        self.assertEqual(self.plan().summary()["gateway"], "bifrost")
        self.registry.start(self.engine, "lab-one", GEN, provider="bifrost")
        self.deny("deployment_already_reserved")
        r = self.plan("restart")
        self.assertEqual(r.summary()["transition"], "recreate_registered_generation")
        self.assertTrue(r.summary()["requires_downtime"])
        self.assertEqual(len(r.resources[0]), len(d.SERVICES))
        self.assertEqual(len(r.resources[1]), len(d.NETS))
        self.assertIsNotNone(r.registration.lease)
        self.deny("rollback_history_unavailable", "rollback")
        self.assertEqual(set(dict(r.resources[0]).values()), set(self.engine.containers))

    def test_revision_and_provider_mismatch_before_engine(self):
        self.register()
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("selection_revision_conflict", revision=0)
            self.selection.edit(_edit("lab-one", 1, "bifrost"))
            self.deny("selection_provider_conflict", revision=2)
            self.selection.edit(_edit("lab-one", 2, "none"))
            self.deny("selection_disabled", revision=3)

    def test_disabled_reserved_and_revoked_deny_restart(self):
        profile, cfg = self.register(start=True)
        profile.revoke_config(cfg)
        self.deny("plan_prerequisite_denied", "restart")
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_disabled", "restart", 2)
        self.assertEqual(len(self.engine.containers), len(d.SERVICES))

    def test_unsealed_and_unenrolled_deny(self):
        self.register(sealed=False, enroll=False)
        self.deny("plan_prerequisite_denied")
        review(self.registry.path, self.selection._root, scope="lab-one", enroll=True)
        self.deny("bundle_unsealed")

    def test_alternate_store_and_tampered_seal_deny(self):
        profile, _ = self.register()
        other = OwnerSelectionStore.initialize(self.root/"other", expected_scope="lab-one")
        other.edit(_edit("lab-one", 0, "litellm"))
        with self.assertRaisesRegex(PlanDenied, "^canonical_binding_denied$"):
            preview(self.registry.path, other._root, scope="lab-one", action="apply",
                    expected_revision=1, engine_factory=lambda: self.engine)
        replacement = profile._new_gateway_key()
        bundle = profile._path("lab-one", GEN)
        for role in ("gateway", "ingress"):
            (bundle/role/"gateway.key").write_bytes(replacement)
        profile.load("lab-one", GEN)
        self.deny("plan_prerequisite_denied")

    def test_revision_changed_during_inventory(self):
        self.register()
        original = d._inventory
        def changed(*args, **kwargs):
            r = original(*args, **kwargs)
            self.selection.edit(_edit("lab-one", 1, "none"))
            return r
        with patch.object(d, "_inventory", side_effect=changed):
            self.deny("selection_revision_conflict")

    def test_partial_and_unknown_restart_deny(self):
        self.register(start=True)
        role = next(row for row in self.engine.containers.values()
                    if row["Config"]["Labels"][d.SERVICE] == "model-gateway")
        role["State"].update(Running=False, Status="paused")
        self.deny("restart_inventory_incomplete", "restart")
        del self.engine.containers[role["Id"]]
        for net in self.engine.networks.values():
            net["Containers"].pop(role["Id"], None)
        self.deny("restart_inventory_incomplete", "restart")

    def test_stale_or_wall_independent_negative_elapsed(self):
        self.register()
        for end in (30, -1, float("nan")):
            times = iter((0, end))
            self.deny("inventory_stale", monotonic=lambda: next(times))

    def test_foreign_daemon_and_overlapping_network(self):
        self.register()
        daemon = self.engine.identity.server_id
        self.engine.identity.server_id = "foreign"
        self.deny("inventory_denied")
        self.engine.identity.server_id = daemon
        # Register a neighbor while both empty; launch it and then deny
        # selected apply due to fixed network overlap rather than adopting it.
        peer = ModelProfile.initialize(self.root/"peer", "lab-two")
        peer.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        peer.approve("lab-two", GEN)
        separate = d.Registry(self.root/"separate-registry")
        separate.initialize()
        separate.register(self.engine, peer._root, "lab-two", GEN)
        separate.start(self.engine, "lab-two", GEN)
        self.deny("inventory_denied")
        self.assertEqual(len(self.engine.containers), len(d.SERVICES))

    def test_cli_fixed_denial_and_no_raw_data(self):
        self.register()
        with redirect_stdout(StringIO()) as out:
            status = main(["--registry", str(self.registry.path), "--selection", str(self.selection._root),
                           "--scope","lab-one","--expected-revision","1","rollback"])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(out.getvalue()),
                         {"status":"denied","reason":"rollback_history_unavailable","execution":"blocked"})

    def test_revoke_during_capture_blocks_review(self):
        profile, cfg = self.register()
        original = d._inventory
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            profile.revoke_config(cfg)
            return result
        with patch.object(d, "_inventory", side_effect=changed):
            self.deny("plan_prerequisite_denied")
        self.assertFalse(self.engine.containers)

    def test_identical_selection_db_replacement_during_capture(self):
        self.register()
        original = d._inventory
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            replacement = self.root/"replacement"
            shutil.copy2(self.selection._path, replacement)
            replacement.replace(self.selection._path)
            return result
        with patch.object(d, "_inventory", side_effect=changed):
            self.deny("selection_revision_conflict")

    def test_registry_lock_busy_no_engine(self):
        self.register()
        with self.registry.locked(), patch.object(
                self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("plan_prerequisite_denied")

    def test_neighbor_reserved_slot_without_resources_denies_before_engine(self):
        self.register()
        peer = ModelProfile.initialize(self.root/"peer", "lab-two")
        peer.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        peer.approve("lab-two", GEN)
        self.registry.register(self.engine, peer._root, "lab-two", GEN)
        self.registry.start(self.engine, "lab-two", GEN)
        # Simulate externally removed resources with a retained H04 lease.
        self.engine.containers.clear()
        self.engine.networks.clear()
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("daemon_slot_reserved")
        with self.registry.locked() as db:
            self.assertIsNotNone(self.registry._row(db, "lab-two")["lease"])
