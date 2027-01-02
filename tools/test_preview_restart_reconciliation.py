"""Independent controlled restart observations; no native Docker qualification."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import model_operation_journal as journal
from tools import model_restart_claim as claim
from tools import preview_restart_reconciliation as reconcile
from tools import test_restart_model_gateway as fixtures
from tools import test_model_restart_claim as claim_fixtures
from tools.test_manage_model_binding import _edit
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload


class RequestTests(unittest.TestCase):
    def test_unsupported_platform_does_not_provision_or_query(self):
        with TemporaryDirectory() as tmp:
            root, engine = Path(tmp), Mock()
            with patch("tools.manage_model_deployment.os.name", "nt"):
                with self.assertRaisesRegex(reconcile.RestartDenied, "^restart_reconciliation_unavailable$"):
                    reconcile.preview(root/"registry", root/"desired", scope="lab-one", operation_id="a"*32,
                                      desired_revision=1, expected_revision=7, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_invalid_requests_before_files_or_engine(self):
        with TemporaryDirectory() as tmp:
            root, engine = Path(tmp), Mock()
            for op, desired, expected in (("../private", 1, 7), ("0"*32, 1, 7),
                                          ("a"*32, True, 7), ("a"*32, 1, False),
                                          ("a"*32, -1, 7), ("a"*32, 1, 4097)):
                with self.assertRaisesRegex(reconcile.RestartDenied, "^invalid_restart_reconciliation_request$"):
                    reconcile.preview(root/"registry", root/"desired", scope="lab-one", operation_id=op,
                                      desired_revision=desired, expected_revision=expected, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_cli_syntax_redaction(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            reconcile.main(["--registry", "private-sentinel", "--desired-revision", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ReconciliationTests(unittest.TestCase):
    setUp = fixtures.RestartEffectTests.setUp
    register = fixtures.RestartEffectTests.register
    plan = fixtures.RestartEffectTests.plan
    init = fixtures.RestartEffectTests.init
    review = fixtures.RestartEffectTests.review
    sql = fixtures.RestartEffectTests.sql
    ready = fixtures.RestartEffectTests.ready
    confirm = fixtures.RestartEffectTests.confirm
    confirmed = fixtures.RestartEffectTests.confirmed
    apply = fixtures.RestartEffectTests.apply
    adopt = fixtures.RestartEffectTests.adopt
    applied = fixtures.RestartEffectTests.applied
    baseline = fixtures.RestartEffectTests.baseline
    record = fixtures.RestartEffectTests.record
    reviewed = fixtures.RestartEffectTests.reviewed
    prepare = fixtures.RestartEffectTests.prepare
    attempt = fixtures.RestartEffectTests.attempt
    assert_claimed = fixtures.RestartEffectTests.assert_claimed
    peer = claim_fixtures.RestartClaimTests.peer

    def claimed(self, provider="litellm", *, effect=True):
        j, reviewed, profile, cfg = self.prepare(provider)
        if effect:
            self.assertEqual(self.attempt(j, reviewed).exit_code, 0)
        else:
            with claim._claim_entry(self.registry.path, self.selection._root, scope="lab-one",
                    operation_id=reviewed["operation_id"], desired_revision=1, expected_revision=6,
                    engine_factory=lambda: self.engine):
                pass
        self.assert_claimed(j)
        return j, reviewed, profile, cfg

    def sample(self, reviewed, *, expected=7, desired=1, unchanged=True, selection=None, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            return reconcile.preview(self.registry.path, selection or self.selection._root, scope="lab-one",
                operation_id=reviewed["operation_id"], desired_revision=desired, expected_revision=expected, **kwargs)
        finally:
            if unchanged:
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def deny(self, reason, reviewed, **kwargs):
        with self.assertRaisesRegex(reconcile.RestartDenied, "^"+reason+"$"):
            self.sample(reviewed, **kwargs)

    def test_ready_recreated_observation_has_no_continuity_or_attribution(self):
        j, reviewed, _, _ = self.claimed()
        result = self.sample(reviewed)
        self.assertEqual((result["candidate"], result["adopted_snapshot_comparison"]),
                         ("matching_ready_observation", "differs_from_adopted_snapshot"))
        for field in ("resource_continuity", "network_continuity"):
            self.assertEqual(result[field], "not_recorded")
        self.assertEqual(result["effect_attribution"], "not_established")
        self.assertEqual((result["execution"], result["lease"]), ("blocked", "reserved"))
        self.assertIsNone(result["applied_revision"])
        for private in (*self.sql(j, "SELECT generation,lease,plan_commitment,commitment FROM operation_restart_claims")[0],
                        *self.engine.containers, *self.engine.networks, str(self.root)):
            self.assertNotIn(private, json.dumps(result))
        self.assert_claimed(j)

    def test_bifrost_cli_is_read_only(self):
        j, reviewed, _, _ = self.claimed("bifrost")
        before = j.path.read_bytes()
        out = StringIO()
        with patch.object(reconcile.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 0)
        result = json.loads(out.getvalue())
        self.assertEqual((result["gateway"], result["status"]), ("bifrost", "reconciliation_review_only"))
        self.assertEqual(j.path.read_bytes(), before)
        self.assert_claimed(j)

    def argv(self, reviewed):
        return ["--registry", str(self.registry.path), "--selection", str(self.selection._root),
                "--scope", "lab-one", "--desired-revision", "1", "--expected-revision", "7",
                reviewed["operation_id"]]

    def test_no_effect_claim_can_match_old_snapshot_without_proving_restart(self):
        j, reviewed, _, _ = self.claimed(effect=False)
        result = self.sample(reviewed)
        self.assertEqual(result["adopted_snapshot_comparison"], "matches_adopted_snapshot")
        self.assertEqual(result["candidate"], "matching_ready_observation")
        self.assertEqual(result["effect_attribution"], "not_established")
        self.assert_claimed(j)

    def test_network_only_change_cannot_be_misidentified_as_recreation(self):
        _, reviewed, _, _ = self.claimed(effect=False)
        old = next(iter(self.engine.networks))
        net = self.engine.networks.pop(old)
        net["Id"] = "e"*64
        self.engine.networks[net["Id"]] = net
        for item in self.engine.containers.values():
            for endpoint in item["NetworkSettings"]["Networks"].values():
                if endpoint["NetworkID"] == old:
                    endpoint["NetworkID"] = net["Id"]
        result = self.sample(reviewed)
        self.assertEqual(result["candidate"], "matching_ready_observation")
        self.assertEqual(result["adopted_snapshot_comparison"], "differs_from_adopted_snapshot")
        self.assertEqual(result["network_continuity"], "not_recorded")
        self.assertEqual(result["effect_attribution"], "not_established")

    def test_empty_inventory_does_not_release_lease(self):
        j, reviewed, _, _ = self.claimed()
        self.engine.containers.clear()
        self.engine.networks.clear()
        result = self.sample(reviewed)
        self.assertEqual((result["inventory"], result["candidate"]), ("empty", "not_established"))
        self.assert_claimed(j)

    def test_partial_inventory_is_not_ready(self):
        _, reviewed, _, _ = self.claimed()
        cid = next(iter(self.engine.containers))
        self.engine.containers.pop(cid)
        for net in self.engine.networks.values():
            net["Containers"].pop(cid, None)
        result = self.sample(reviewed)
        self.assertEqual((result["inventory"], result["readiness"]), ("partial", "not_established"))
        self.assertEqual(result["adopted_snapshot_comparison"], "not_comparable")

    def test_health_is_separate_from_normalized_snapshot_comparison(self):
        _, reviewed, _, _ = self.claimed(effect=False)
        next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        result = self.sample(reviewed)
        self.assertEqual(result["candidate"], "not_established")
        self.assertEqual(result["adopted_snapshot_comparison"], "matches_adopted_snapshot")

    def test_missing_manifest_is_observed_never_restored(self):
        _, reviewed, _, _ = self.claimed()
        self.engine.manifest_path.unlink()
        result = self.sample(reviewed)
        self.assertEqual((result["manifest"], result["candidate"], result["adopted_snapshot_comparison"]),
                         ("missing", "not_established", "not_comparable"))
        self.assertFalse(self.engine.manifest_path.exists())

    def test_corrupt_manifest_denies_before_engine(self):
        _, reviewed, _, _ = self.claimed()
        self.engine.manifest_path.write_bytes(b"private sentinel")
        engine = Mock()
        self.deny("manifest_mismatch", reviewed, engine_factory=engine)
        engine.assert_not_called()

    def test_unclaimed_and_old_schema_denied_without_upgrade(self):
        j, reviewed, _, _ = self.prepare(upgrade=False)
        engine = Mock()
        self.deny("restart_claim_history_required", reviewed, expected=6, engine_factory=engine)
        self.assertEqual(j.history("lab-one").version, 7)
        j.upgrade_restart_claim("lab-one")
        self.deny("operation_not_restart_claimed", reviewed, expected=6, engine_factory=engine)
        engine.assert_not_called()

    def test_stale_revision_foreign_operation_and_desired_denied_before_engine(self):
        _, reviewed, _, _ = self.claimed()
        engine = Mock()
        self.deny("journal_revision_conflict", reviewed, expected=6, engine_factory=engine)
        self.deny("operation_not_pending", {"operation_id": "a"*32}, engine_factory=engine)
        self.deny("selection_revision_conflict", reviewed, desired=2, engine_factory=engine)
        engine.assert_not_called()

    def test_changed_desired_is_not_implicit_recovery(self):
        j, reviewed, _, _ = self.claimed()
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_revision_conflict", reviewed, engine_factory=lambda: self.fail("engine"))
        self.assert_claimed(j)

    def test_revocation_is_preserved(self):
        j, reviewed, profile, cfg = self.claimed()
        profile.revoke_config(cfg)
        self.deny("restart_reconciliation_unavailable", reviewed, engine_factory=lambda: self.fail("engine"))
        self.assert_claimed(j)

    def test_claim_lease_change_denied_before_engine(self):
        _, reviewed, _, _ = self.claimed()
        with self.registry.locked() as db:
            db.execute("UPDATE deployments SET lease=?", ("f"*32,))
            db.commit()
        self.deny("restart_claim_identity_changed", reviewed, engine_factory=lambda: self.fail("engine"))

    def test_foreign_desired_store_not_adopted(self):
        _, reviewed, _, _ = self.claimed()
        foreign = OwnerSelectionStore.initialize(self.root/"foreign-desired", expected_scope="lab-one")
        foreign.edit(_edit("lab-one", 0, "litellm"))
        self.deny("canonical_binding_denied", reviewed, selection=foreign._root,
                  engine_factory=lambda: self.fail("engine"))

    def test_sealed_key_substitution_denied(self):
        j, reviewed, profile, _ = self.claimed()
        generation = self.sql(j, "SELECT generation FROM operation_adoptions")[0][0]
        (profile._path("lab-one", generation)/"gateway/gateway.key").write_bytes(profile._new_gateway_key())
        self.deny("restart_reconciliation_unavailable", reviewed, engine_factory=lambda: self.fail("engine"))
        self.assert_claimed(j)

    def test_charged_authority_is_preserved(self):
        j, reviewed, profile, cfg = self.prepare()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        self.assertEqual(self.attempt(j, reviewed).exit_code, 0)
        result = self.sample(reviewed)
        self.assertEqual(result["candidate"], "matching_ready_observation")
        self.assertNotIn(token, json.dumps(result))
        self.assert_claimed(j)

    def test_wrong_daemon_denied(self):
        _, reviewed, _, _ = self.claimed()
        self.engine.identity.server_id = "foreign"
        self.deny("inventory_denied", reviewed)

    def test_foreign_ownership_not_adopted(self):
        j, reviewed, _, _ = self.claimed()
        next(iter(self.engine.containers.values()))["Config"]["Labels"][journal.d.LEASE] = "f"*32
        self.deny("restart_reconciliation_unavailable", reviewed)
        self.assert_claimed(j)

    def inventory_hook(self, hook):
        inventory, calls = journal.d._inventory, 0
        def hooked(*args, **kwargs):
            nonlocal calls
            calls += 1
            result = inventory(*args, **kwargs)
            hook(calls)
            return result
        return patch.object(journal.d, "_inventory", side_effect=hooked)

    def test_inventory_drift_denied_between_captures(self):
        _, reviewed, _, _ = self.claimed()
        def drift(calls):
            if calls == 1:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        with self.inventory_hook(drift):
            self.deny("restart_reconciliation_inventory_changed", reviewed)

    def test_daemon_drift_denied_between_captures(self):
        _, reviewed, _, _ = self.claimed()
        with self.inventory_hook(lambda _: setattr(self.engine.identity, "server_id", "foreign")):
            self.deny("inventory_denied", reviewed)

    def test_manifest_drift_after_final_capture_denied_without_repair(self):
        _, reviewed, _, _ = self.claimed()
        def drift(calls):
            if calls == 2:
                self.engine.manifest_path.unlink()
        with self.inventory_hook(drift):
            self.deny("restart_reconciliation_state_changed", reviewed, unchanged=False)
        self.assertFalse(self.engine.manifest_path.exists())

    def test_expired_negative_and_nonfinite_observations_denied(self):
        j, reviewed, _, _ = self.claimed()
        for end in (100, -1, float("nan")):
            ticks = iter((0, end))
            self.deny("inventory_stale", reviewed, monotonic=lambda: next(ticks))
        self.assert_claimed(j)

    def test_journal_inode_replacement_denied_without_repair(self):
        j, reviewed, _, _ = self.claimed()
        def replace(calls):
            if calls == 1:
                other = j.path.with_suffix(".replacement")
                other.write_bytes(j.path.read_bytes())
                other.chmod(0o600)
                other.replace(j.path)
        with self.inventory_hook(replace):
            self.deny("restart_reconciliation_unavailable", reviewed, unchanged=False)

    def test_corrupt_claim_denied_before_engine(self):
        j, reviewed, _, _ = self.claimed()
        self.sql(j, "UPDATE operation_restart_claims SET commitment=?", ("a"*64,))
        self.deny("restart_reconciliation_unavailable", reviewed, engine_factory=lambda: self.fail("engine"))

    def test_injected_typed_error_does_not_echo_private_text(self):
        j, reviewed, _, _ = self.claimed()
        def fail():
            raise reconcile.RestartDenied("private sentinel")
        self.deny("restart_reconciliation_unavailable", reviewed, engine_factory=fail)
        out = StringIO()
        with patch.object(reconcile.observe, "_engine", side_effect=fail), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 1)
        self.assertNotIn("private sentinel", out.getvalue())
        self.assert_claimed(j)

    def test_cli_interrupt_fixed_and_claim_retained(self):
        j, reviewed, _, _ = self.claimed()
        out = StringIO()
        with patch.object(reconcile.observe, "_engine", side_effect=KeyboardInterrupt("private sentinel")), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 130)
        self.assertEqual(json.loads(out.getvalue())["reason"], "operation_interrupted")
        self.assertNotIn("private sentinel", out.getvalue())
        self.assert_claimed(j)

    def test_preview_cannot_release_abandon_or_replay_claim(self):
        j, reviewed, _, _ = self.claimed()
        self.sample(reviewed)
        self.assertEqual(self.attempt(j, reviewed, expected=7).claim_state, "not_attempted")
        with self.assertRaisesRegex(journal.JournalDenied, "^effect_reconciliation_required$"):
            j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=7)
        with self.assertRaisesRegex(journal.JournalDenied, "^operation_not_claimed$"):
            j.adopt_observed("lab-one", self.selection._root, operation_id=reviewed["operation_id"],
                desired_revision=1, expected_revision=7, engine_factory=lambda: self.fail("engine"))
        self.assert_claimed(j)

    def test_other_scope_history_is_preserved_and_not_exported(self):
        j, reviewed, _, _ = self.claimed()
        engine = fixtures.RecreateEngine()
        engine.identity.server_id = "peer-daemon"
        desired = self.peer(engine)
        peer = j.record_draft("lab-two", action="apply", desired_revision=1, expected_revision=0)
        before = j.history("lab-two").events
        result = self.sample(reviewed)
        self.assertEqual(result["journal_revision"], 7)
        self.assertNotIn(peer.operation_id, json.dumps(result))
        self.assertEqual(j.history("lab-two").events, before)
        self.assertTrue(desired._root.exists())
