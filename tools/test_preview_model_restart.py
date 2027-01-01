"""H05c3b1 exact historical/current restart eligibility, never an effect."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import asdict
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools import preview_model_restart as restart
from tools import test_model_owner_adoption as fixtures
from tools.test_manage_model_binding import _edit
from tools.manage_model_binding import review as enroll
from tools.test_observe_model_deployment import ScopedEngine


class RequestTests(unittest.TestCase):
    def test_invalid_revisions_and_scope_before_storage_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for scope, desired, expected in (("lab-one", True, 4), ("lab-one", 1, False),
                    ("lab-one", -1, 4), ("lab-one", 1, 4097), ("lab-one", 2**53, 4), ("../bad", 1, 4)):
                with self.assertRaisesRegex(restart.RestartDenied, "^invalid_restart_request$"):
                    restart.preview(root/"registry", root/"desired", scope=scope,
                                    desired_revision=desired, expected_revision=expected,
                                    engine_factory=lambda: self.fail("engine queried"))
            self.assertFalse(list(root.iterdir()))

    def test_unsupported_platform_and_argument_redaction(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = Mock(side_effect=AssertionError("engine queried"))
            with patch("tools.manage_model_deployment.os.name", "nt"):
                with self.assertRaisesRegex(restart.RestartDenied, "^restart_prerequisite_denied$"):
                    restart.preview(root/"registry", root/"desired", scope="lab-one",
                                    desired_revision=1, expected_revision=4,
                                    engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            restart.main(["--registry", "private-sentinel", "--desired-revision", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class RestartEligibilityTests(unittest.TestCase):
    setUp = fixtures.OwnerAdoptionTests.setUp
    register = fixtures.OwnerAdoptionTests.register
    plan = fixtures.OwnerAdoptionTests.plan
    init = fixtures.OwnerAdoptionTests.init
    review = fixtures.OwnerAdoptionTests.review
    sql = fixtures.OwnerAdoptionTests.sql
    ready = fixtures.OwnerAdoptionTests.ready
    confirm = fixtures.OwnerAdoptionTests.confirm
    confirmed = fixtures.OwnerAdoptionTests.confirmed
    apply = fixtures.OwnerAdoptionTests.apply
    adopt = fixtures.OwnerAdoptionTests.adopt
    applied = fixtures.OwnerAdoptionTests.applied

    def baseline(self, provider="litellm"):
        j, event, profile, cfg = self.applied(provider)
        self.adopt(j, event)
        return j, event, profile, cfg

    def preview(self, j, *, desired=1, expected=4, unchanged=True, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            return restart.preview(self.registry.path, self.selection._root, scope="lab-one",
                                   desired_revision=desired, expected_revision=expected, **kwargs)
        finally:
            if unchanged:
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def deny(self, reason, j, **kwargs):
        with self.assertRaisesRegex(restart.RestartDenied, "^"+reason+"$"):
            self.preview(j, **kwargs)

    def test_litellm_read_only_current_join_and_retained_charge(self):
        j, event, profile, cfg = self.baseline()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        result = self.preview(j)
        self.assertEqual(result, {
            "schema_version": 1, "state_kind": "model_gateway_restart_eligibility",
            "status": "reviewable_not_authorized", "action": "restart", "gateway": "litellm",
            "desired_revision": 1, "journal_revision": 4, "historical_adopted_revision": 1,
            "baseline_source": "owner_adopted_observation", "lease_attribution": "not_recorded",
            "transition": "recreate_registered_generation", "requires_downtime": True,
            "inventory": "complete", "readiness": "docker_healthy", "applied_revision": None,
            "operation_record": "not_recorded", "execution": "blocked",
            "runtime_qualification": "not_assessed", "control_effectiveness": "not_assessed"})
        private = self.sql(j, "SELECT generation,lease,observation_digest,commitment FROM operation_adoptions")[0]
        for value in (*private, token, event.operation_id, str(self.root)):
            self.assertNotIn(value, json.dumps(result))
        self.assertEqual(j.history("lab-one").revision, 4)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_bifrost_cli_and_legacy_digest_encoding(self):
        j, _, _, _ = self.baseline("bifrost")
        with self.registry.locked() as db:
            row = self.registry._row(db, "lab-one")
            identity = journal.observe.RegisteredIdentity.from_row(self.registry, row)
            containers, networks = journal.d._inventory(self.engine, row)
        # Original ADR-106 list/tuple encoding must retain the existing digest.
        material = (asdict(identity), hashlib.sha256(journal.d._render(row)).hexdigest(),
                    sorted((role, item["Id"]) for role, item in containers.items()),
                    sorted((role, item["Id"]) for role, item in networks.items()),
                    journal.observe._services(containers))
        old = hashlib.sha256(b"agent-range/h05/adopted-inventory/v1\0" + json.dumps(
            material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()
        self.assertEqual(old, self.sql(j, "SELECT observation_digest FROM operation_adoptions")[0][0])
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(restart.main([
                "--registry", str(self.registry.path), "--selection", str(self.selection._root),
                "--scope", "lab-one", "--desired-revision", "1", "--expected-revision", "4"]), 0)
        self.assertEqual(json.loads(out.getvalue())["gateway"], "bifrost")
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_v5_v6_v7_history_compatible_without_implicit_upgrade(self):
        j, _, _, _ = self.baseline()
        for version in (5, 6, 7):
            self.assertEqual(j.history("lab-one").version, version)
            self.assertEqual(self.preview(j)["historical_adopted_revision"], 1)
            if version == 5:
                j.upgrade_recovery("lab-one")
            elif version == 6:
                j.upgrade_changed_recovery("lab-one")

    def test_unresolved_claim_and_legacy_history_deny_before_engine(self):
        j, _, _, _ = self.applied()
        self.deny("effect_reconciliation_required", j, expected=3,
                  engine_factory=lambda: self.fail("uncertain claim queried daemon"))

    def test_running_out_of_band_without_adoption_is_not_a_baseline(self):
        self.register(start=True)
        j = self.init()
        self.deny("restart_history_required", j, expected=0,
                  engine_factory=lambda: self.fail("no adopted baseline"))
        j.upgrade_confirmation("lab-one")
        j.upgrade_effect_entry("lab-one")
        j.upgrade_reconciliation("lab-one")
        self.deny("restart_history_required", j, expected=0,
                  engine_factory=lambda: self.fail("v5 has no adopted baseline"))

    def test_pending_restart_and_new_journal_revision(self):
        j, _, _, _ = self.baseline()
        event = self.review(j, action="restart", expected=4)
        self.deny("operation_pending", j, expected=5,
                  engine_factory=lambda: self.fail("pending operation queried daemon"))
        j.abandon("lab-one", operation_id=event.operation_id, expected_revision=5)
        self.assertEqual(self.preview(j, expected=6)["journal_revision"], 6)

    def test_stale_journal_and_changed_desired_revision(self):
        j, _, _, _ = self.baseline()
        no_engine = lambda: self.fail("stale history queried daemon")
        self.deny("journal_revision_conflict", j, expected=3, engine_factory=no_engine)
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("restart_baseline_changed", j, desired=2, engine_factory=no_engine)
        self.deny("selection_revision_conflict", j, engine_factory=no_engine)
        self.selection.edit(_edit("lab-one", 2, "litellm"))
        self.deny("restart_baseline_changed", j, desired=3, engine_factory=no_engine)

    def test_stopped_or_unhealthy_resources_remain_separate_from_history(self):
        j, _, _, _ = self.baseline()
        for row in self.engine.containers.values():
            row["State"]["Health"]["Status"] = "unhealthy"
        self.assertEqual(self.preview(j)["readiness"], "not_established")
        for row in self.engine.containers.values():
            row["State"].update(Running=False, Status="exited")
        self.assertEqual(self.preview(j)["readiness"], "not_established")
        self.assertEqual(j.history("lab-one").summary()["last_adopted_revision"], 1)

    def replace_container(self):
        old = next(iter(self.engine.containers))
        row = self.engine.containers.pop(old)
        row["Id"] = "e"*64
        self.engine.containers[row["Id"]] = row
        for network in self.engine.networks.values():
            if old in network["Containers"]:
                network["Containers"][row["Id"]] = network["Containers"].pop(old)

    def test_healthy_replacement_is_not_the_adopted_resources(self):
        j, _, _, _ = self.baseline()
        self.replace_container()
        self.deny("restart_resources_changed", j)

    def test_changed_generation_or_lease_denied_before_engine(self):
        j, _, _, _ = self.baseline()
        for field in ("generation", "lease"):
            with self.registry.locked() as db, db:
                old = self.registry._row(db, "lab-one")[field]
                db.execute("UPDATE deployments SET "+field+"=? WHERE scope='lab-one'", ("f"*32,))
            self.deny("restart_baseline_changed", j, engine_factory=lambda: self.fail("new identity queried daemon"))
            with self.registry.locked() as db, db:
                db.execute("UPDATE deployments SET "+field+"=? WHERE scope='lab-one'", (old,))

    def test_missing_corrupt_manifest_and_partial_inventory(self):
        j, _, _, _ = self.baseline()
        path = self.engine.manifest_path
        manifest = path.read_bytes()
        path.write_bytes(b"{}")
        self.deny("manifest_mismatch", j)
        path.unlink()
        self.deny("restart_prerequisite_denied", j)
        journal.d._write(path, manifest)
        self.assertEqual(self.preview(j)["inventory"], "complete")
        self.engine._run("container", "rm", next(iter(self.engine.containers)))
        self.deny("restart_inventory_incomplete", j)

    def test_unknown_state_and_foreign_inventory_denied(self):
        j, _, _, _ = self.baseline()
        containers = deepcopy(self.engine.containers)
        next(iter(self.engine.containers.values()))["State"].update(Running=False, Status="paused")
        self.deny("restart_inventory_incomplete", j)
        self.engine.containers = containers
        next(iter(self.engine.containers.values()))["Config"]["Labels"][journal.d.PROJECT] = "foreign"
        self.deny("inventory_denied", j)

    def test_second_capture_drift_and_freshness_expiry(self):
        j, _, _, _ = self.baseline()
        inventory = journal.d._inventory
        calls = 0

        def moving(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
            return inventory(*args, **kwargs)

        with patch.object(journal.d, "_inventory", side_effect=moving):
            self.deny("restart_inventory_changed", j)
        ticks = iter((0, 1, 100))
        self.deny("inventory_stale", j, monotonic=lambda: next(ticks))
        for end in (-1, float("nan"), 30):
            ticks = iter((0, end))
            self.deny("inventory_stale", j, monotonic=lambda: next(ticks))

    def test_revocation_during_capture_retains_revocation(self):
        j, _, profile, cfg = self.baseline()
        inventory = journal.d._inventory

        def revoked(*args, **kwargs):
            result = inventory(*args, **kwargs)
            profile.revoke_config(cfg)
            return result

        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=revoked):
            self.deny("restart_prerequisite_denied", j, unchanged=False)
        self.assertEqual(j.path.read_bytes(), before)
        self.deny("restart_prerequisite_denied", j)

    def test_seal_substitution_and_history_corruption_fail_closed(self):
        j, _, profile, _ = self.baseline()
        bundle = profile._path("lab-one", self.sql(j, "SELECT generation FROM operation_adoptions")[0][0])
        original = (bundle/"gateway/gateway.key").read_bytes()
        key = profile._new_gateway_key()
        for role in ("gateway", "ingress"):
            (bundle/role/"gateway.key").write_bytes(key)
        self.deny("restart_prerequisite_denied", j)
        for role in ("gateway", "ingress"):
            (bundle/role/"gateway.key").write_bytes(original)
        self.sql(j, "DELETE FROM operation_adoptions")
        self.deny("restart_prerequisite_denied", j, engine_factory=lambda: self.fail("corrupt history queried daemon"))

    def test_journal_change_between_precheck_and_fresh_preview(self):
        j, _, _, _ = self.baseline()
        reviewed = restart._reviewed_preview

        @contextmanager
        def changed(*args, **kwargs):
            j.record_draft("lab-one", action="restart", desired_revision=1, expected_revision=4)
            with reviewed(*args, **kwargs) as result:
                yield result

        with patch.object(restart, "_reviewed_preview", side_effect=changed):
            self.deny("journal_revision_conflict", j, unchanged=False)
        self.assertEqual(j.history("lab-one").revision, 5)

    def test_raw_engine_failure_and_cli_denial_sanitized(self):
        j, _, _, _ = self.baseline()
        with patch.object(self.engine, "_run", side_effect=RuntimeError("private sentinel")):
            self.deny("restart_prerequisite_denied", j)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(restart.main([
                "--registry", str(self.registry.path), "--selection", str(self.selection._root),
                "--scope", "lab-one", "--desired-revision", "1", "--expected-revision", "3"]), 1)
        self.assertEqual(json.loads(out.getvalue()), {
            "status": "denied", "reason": "journal_revision_conflict", "execution": "blocked"})

    def test_preview_does_not_enable_restart_effect(self):
        j, _, _, _ = self.baseline()
        self.preview(j)
        reviewed = self.review(j, action="restart", expected=4)
        confirmed = self.confirm(j, reviewed, expected=5)
        result = self.apply(j, confirmed, expected=6)
        self.assertEqual(result.reason, "operation_effect_not_supported")
        self.assertEqual(len(self.engine.mutations()), 1)

    def peer(self, engine):
        profile = ModelProfile.initialize(self.root/"peer", "lab-two")
        profile.stage_sealed(json.dumps(config() | {"scope_id": "lab-two"}).encode())
        profile.approve("lab-two", GEN)
        self.registry.register(engine, profile._root, "lab-two", GEN)
        desired = OwnerSelectionStore.initialize(self.root/"peer-desired", expected_scope="lab-two")
        desired.edit(_edit("lab-two", 0, "litellm"))
        enroll(self.registry.path, desired._root, scope="lab-two", enroll=True)
        return desired

    def test_neighbor_draft_preserved_with_scoped_revision_and_no_disclosure(self):
        j, _, _, _ = self.baseline()
        self.peer(self.engine)
        draft = j.record_draft("lab-two", action="apply", desired_revision=1, expected_revision=0)
        before = j.history("lab-two").summary()
        result = self.preview(j)
        self.assertEqual(result["journal_revision"], 4)
        self.assertEqual(j.history("lab-two").summary(), before)
        self.assertNotIn(draft.operation_id, json.dumps(result))

    def test_neighbor_uncertain_claim_on_other_daemon_blocks_before_engine(self):
        j, _, _, _ = self.baseline()
        engine = ScopedEngine()
        engine.identity.server_id = "peer-daemon"
        desired = self.peer(engine)
        event = j.review("lab-two", desired._root, action="apply", desired_revision=1,
                         expected_revision=0, engine_factory=lambda: engine)
        j.confirm("lab-two", desired._root, operation_id=event.operation_id, desired_revision=1,
                  expected_revision=1, engine_factory=lambda: engine)
        self.assertEqual(j.apply("lab-two", desired._root, operation_id=event.operation_id,
                               desired_revision=1, expected_revision=2,
                               engine_factory=lambda: engine).exit_code, 0)
        before = j.history("lab-two").summary()
        self.deny("effect_reconciliation_required", j, engine_factory=lambda: self.fail("no daemon"))
        self.assertEqual(j.history("lab-two").summary(), before)

    def test_foreign_same_scope_selection_store_denied(self):
        j, _, _, _ = self.baseline()
        other = OwnerSelectionStore.initialize(self.root/"other-desired", expected_scope="lab-one")
        other.edit(_edit("lab-one", 0, "litellm"))
        with self.assertRaisesRegex(restart.RestartDenied, "^canonical_binding_denied$"):
            restart.preview(self.registry.path, other._root, scope="lab-one", desired_revision=1,
                            expected_revision=4, engine_factory=lambda: self.engine)
        self.assertEqual(j.history("lab-one").revision, 4)

    def test_identical_journal_db_replacement_during_capture_denied(self):
        import shutil
        j, _, _, _ = self.baseline()
        inventory = journal.d._inventory

        def substituted(*args, **kwargs):
            result = inventory(*args, **kwargs)
            replacement = self.root/"copied-journal"
            shutil.copy2(j.path, replacement)
            replacement.replace(j.path)
            return result

        with patch.object(journal.d, "_inventory", side_effect=substituted):
            self.deny("restart_prerequisite_denied", j, unchanged=False)
        with self.assertRaises(journal.JournalDenied):
            j.history("lab-one")

    def test_manifest_drift_after_second_capture_denied(self):
        j, _, _, _ = self.baseline()
        inventory = journal.d._inventory
        calls = 0

        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            result = inventory(*args, **kwargs)
            if calls == 2:
                self.engine.manifest_path.write_bytes(b"{}")
            return result

        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=changed):
            self.deny("restart_history_changed", j, unchanged=False)
        self.assertEqual(j.path.read_bytes(), before)
