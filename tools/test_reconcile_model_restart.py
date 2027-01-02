"""Durable controlled restart observation adoption, never native qualification."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools import manage_model_restart as manage
from tools import preview_model_restart as eligibility
from tools import preview_restart_reconciliation as preview
from tools import reconcile_model_restart as reconcile
from tools import test_preview_restart_reconciliation as fixtures
from tools import test_model_restart_claim as claim_fixtures
from tools.test_manage_model_binding import _edit
from tools.test_observe_model_deployment import ScopedEngine


class RequestTests(unittest.TestCase):
    def test_invalid_requests_do_not_provision_or_query(self):
        with TemporaryDirectory() as tmp:
            root, engine = Path(tmp), Mock()
            for op, desired, expected in (("../private", 1, 7), ("0"*32, 1, 7),
                    ("a"*32, True, 7), ("a"*32, 1, False), ("a"*32, -1, 7)):
                with self.assertRaisesRegex(eligibility.RestartDenied, "^invalid_restart_reconciliation_request$"):
                    reconcile.adopt_observed(root/"registry", root/"desired", scope="lab-one", operation_id=op,
                        desired_revision=desired, expected_revision=expected, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_unsupported_platform_does_not_provision(self):
        with TemporaryDirectory() as tmp:
            root, engine = Path(tmp), Mock()
            with patch("tools.manage_model_deployment.os.name", "nt"):
                with self.assertRaisesRegex(eligibility.RestartDenied, "^restart_reconciliation_unavailable$"):
                    reconcile.adopt_observed(root/"registry", root/"desired", scope="lab-one", operation_id="a"*32,
                        desired_revision=1, expected_revision=7, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_cli_syntax_and_unexpected_upgrade_errors_are_redacted(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            reconcile.main(["--registry", "private-sentinel", "adopt-observed", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())
        with patch.object(journal.OperationJournal, "upgrade_restart_reconciliation", side_effect=RuntimeError("private-sentinel")), redirect_stdout(out):
            self.assertEqual(reconcile.main(["--registry", "private-sentinel", "upgrade", "lab-one"]), 1)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class RestartAdoptionTests(unittest.TestCase):
    setUp = fixtures.ReconciliationTests.setUp
    register = fixtures.ReconciliationTests.register
    plan = fixtures.ReconciliationTests.plan
    init = fixtures.ReconciliationTests.init
    review = fixtures.ReconciliationTests.review
    sql = fixtures.ReconciliationTests.sql
    ready = fixtures.ReconciliationTests.ready
    confirm = fixtures.ReconciliationTests.confirm
    confirmed = fixtures.ReconciliationTests.confirmed
    apply = fixtures.ReconciliationTests.apply
    adopt = fixtures.ReconciliationTests.adopt
    applied = fixtures.ReconciliationTests.applied
    baseline = fixtures.ReconciliationTests.baseline
    record = fixtures.ReconciliationTests.record
    reviewed = fixtures.ReconciliationTests.reviewed
    prepare = fixtures.ReconciliationTests.prepare
    attempt = fixtures.ReconciliationTests.attempt
    assert_claimed = fixtures.ReconciliationTests.assert_claimed
    claimed = fixtures.ReconciliationTests.claimed
    peer = fixtures.ReconciliationTests.peer
    inventory_hook = fixtures.ReconciliationTests.inventory_hook
    empty_claim = claim_fixtures.RestartClaimTests.empty_claim

    def case(self, provider="litellm", *, effect=True):
        j, reviewed, profile, cfg = self.claimed(provider, effect=effect)
        j.upgrade_restart_reconciliation("lab-one")
        return j, reviewed, profile, cfg

    def adoption(self, j, reviewed, *, expected=7, desired=1, unchanged=True, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            return reconcile.adopt_observed(self.registry.path, self.selection._root, scope="lab-one",
                operation_id=reviewed["operation_id"], desired_revision=desired, expected_revision=expected, **kwargs)
        finally:
            if unchanged:
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*")
                    if p.is_file() and not p.is_relative_to(j.root)})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def deny(self, reason, j, reviewed, **kwargs):
        before = j.path.read_bytes()
        with self.assertRaisesRegex(eligibility.RestartDenied, "^"+reason+"$"):
            self.adoption(j, reviewed, **kwargs)
        self.assertEqual(j.path.read_bytes(), before)
        self.assert_claimed(j)

    def assert_adopted(self, j, *, revision=8, count=2):
        snap = j.history("lab-one")
        self.assertEqual((snap.version, snap.revision), (9, revision))
        result = snap.summary()
        self.assertEqual(len(result["applied_history"]), count)
        last = result["applied_history"][-1]
        self.assertEqual(last["source"], "owner_adopted_restart_observation")
        self.assertEqual((last["effect_attribution"], last["network_continuity"], last["resource_continuity"]),
                         ("not_established", "not_recorded", "not_recorded"))
        self.assertEqual(last["lease_binding"], "recorded_in_claim")
        self.assertIsNone(result["applied_revision"])

    def argv(self, reviewed):
        return ["--registry", str(self.registry.path), "adopt-observed", "lab-one", reviewed["operation_id"],
                "--selection", str(self.selection._root), "--desired-revision", "1", "--expected-revision", "7"]

    def test_explicit_upgrade_preserves_all_history_and_claim(self):
        j, reviewed, _, _ = self.claimed()
        old = j.history("lab-one").events
        records = {table: self.sql(j, "SELECT * FROM "+table) for table in
                   ("operation_witnesses", "operation_adoptions", "operation_restart_claims")}
        marker, calls = j.marker.read_bytes(), len(self.engine.calls)
        self.deny("journal_restart_reconciliation_upgrade_required", j, reviewed,
                  engine_factory=lambda: self.fail("engine before upgrade"))
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(reconcile.main(["--registry", str(self.registry.path), "upgrade", "lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"status": "upgraded", "schema_version": 9, "execution": "blocked"})
        self.assertEqual(j.history("lab-one").events, old)
        for table, rows in records.items():
            self.assertEqual(self.sql(j, "SELECT * FROM "+table), rows)
        self.assertEqual((j.marker.read_bytes(), len(self.engine.calls)), (marker, calls))
        self.assert_claimed(j)
        with self.assertRaisesRegex(journal.JournalDenied, "^journal_restart_reconciliation_upgrade_denied$"):
            j.upgrade_restart_reconciliation("lab-one")

    def test_litellm_adoption_retains_original_history_and_lease(self):
        j, reviewed, _, _ = self.case()
        records = self.sql(j, "SELECT * FROM operation_adoptions")
        claim = self.sql(j, "SELECT * FROM operation_restart_claims")
        result = self.adoption(j, reviewed)
        self.assertEqual((result["status"], result["recorded_applied_revision"], result["journal_revision"]),
                         ("owner_restart_adoption_recorded", 1, 8))
        self.assertEqual(result["applied_state_source"], "owner_adopted_restart_observation")
        self.assertIsNone(result["applied_revision"])
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), records)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_restart_claims"), claim)
        self.assertEqual(self.sql(j, "SELECT claim_seq FROM operation_restart_observations"), [(7,)])
        for private in (str(self.root), *self.engine.containers, *self.engine.networks,
                        *claim[0][2:], *self.sql(j, "SELECT observation_digest,commitment FROM operation_restart_observations")[0]):
            self.assertNotIn(private, json.dumps(result)+json.dumps(j.history("lab-one").summary()))
        self.assert_adopted(j)

    def test_bifrost_cli_records_observation_only(self):
        j, reviewed, _, _ = self.case("bifrost")
        out = StringIO()
        with patch.object(preview.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 0)
        result = json.loads(out.getvalue())
        self.assertEqual((result["gateway"], result["effect_attribution"]), ("bifrost", "not_established"))
        self.assert_adopted(j)

    def test_no_effect_claim_can_be_explicitly_adopted_without_causality(self):
        j, reviewed, _, _ = self.case(effect=False)
        result = self.adoption(j, reviewed)
        self.assertEqual(result["adopted_snapshot_comparison"], "matches_adopted_snapshot")
        self.assertEqual(result["effect_attribution"], "not_established")
        self.assertEqual(self.engine.recreates, 0)
        self.assert_adopted(j)

    def test_network_only_change_is_explicit_current_adoption_not_continuity(self):
        j, reviewed, _, _ = self.case(effect=False)
        old = next(iter(self.engine.networks))
        net = self.engine.networks.pop(old)
        net["Id"] = "e"*64
        self.engine.networks[net["Id"]] = net
        for item in self.engine.containers.values():
            for endpoint in item["NetworkSettings"]["Networks"].values():
                if endpoint["NetworkID"] == old:
                    endpoint["NetworkID"] = net["Id"]
        result = self.adoption(j, reviewed)
        self.assertEqual(result["adopted_snapshot_comparison"], "differs_from_adopted_snapshot")
        self.assertEqual(result["network_continuity"], "not_recorded")
        self.assertEqual(result["effect_attribution"], "not_established")
        self.assert_adopted(j)

    def test_v9_preview_remains_read_only_and_cannot_release(self):
        j, reviewed, _, _ = self.case()
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        result = preview.preview(self.registry.path, self.selection._root, scope="lab-one",
            operation_id=reviewed["operation_id"], desired_revision=1, expected_revision=7,
            engine_factory=lambda: self.engine)
        self.assertEqual(result["status"], "reconciliation_review_only")
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assert_claimed(j)

    def test_empty_partial_unhealthy_and_missing_manifest_remain_claimed(self):
        for mode in ("empty", "partial", "unhealthy", "missing"):
            with self.subTest(mode=mode):
                j, reviewed, _, _ = self.case()
                if mode == "empty":
                    self.engine.containers.clear()
                    self.engine.networks.clear()
                elif mode == "partial":
                    cid = next(iter(self.engine.containers))
                    self.engine.containers.pop(cid)
                    for net in self.engine.networks.values():
                        net["Containers"].pop(cid, None)
                elif mode == "unhealthy":
                    next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
                else:
                    self.engine.manifest_path.unlink()
                self.deny("restart_adoption_candidate_required", j, reviewed)
                # Each subcase uses a fresh isolated registry, not a new generation
                # in the still-claimed registry from a prior subcase.
                self.setUp()

    def test_corrupt_manifest_denied_before_engine(self):
        j, reviewed, _, _ = self.case()
        self.engine.manifest_path.write_bytes(b"private sentinel")
        self.deny("manifest_mismatch", j, reviewed, engine_factory=lambda: self.fail("engine"))

    def test_stale_foreign_and_changed_desired_denied_before_engine(self):
        j, reviewed, _, _ = self.case()
        engine = Mock()
        self.deny("journal_revision_conflict", j, reviewed, expected=6, engine_factory=engine)
        self.deny("operation_not_pending", j, {"operation_id": "a"*32}, engine_factory=engine)
        self.deny("selection_revision_conflict", j, reviewed, desired=2, engine_factory=engine)
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_revision_conflict", j, reviewed, engine_factory=engine)
        engine.assert_not_called()

    def test_revocation_not_reauthorized_by_adoption(self):
        j, reviewed, profile, cfg = self.case()
        profile.revoke_config(cfg)
        self.deny("restart_reconciliation_unavailable", j, reviewed, engine_factory=lambda: self.fail("engine"))

    def test_seal_substitution_not_blessed(self):
        j, reviewed, profile, _ = self.case()
        generation = self.sql(j, "SELECT generation FROM operation_adoptions")[0][0]
        (profile._path("lab-one", generation)/"gateway/gateway.key").write_bytes(profile._new_gateway_key())
        self.deny("restart_reconciliation_unavailable", j, reviewed, engine_factory=lambda: self.fail("engine"))

    def test_charged_authority_unchanged(self):
        j, reviewed, profile, cfg = self.prepare()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        self.assertEqual(self.attempt(j, reviewed).exit_code, 0)
        j.upgrade_restart_reconciliation("lab-one")
        self.assertNotIn(token, json.dumps(self.adoption(j, reviewed)))
        self.assert_adopted(j)

    def test_claimed_lease_change_denied(self):
        j, reviewed, _, _ = self.case()
        with self.registry.locked() as db:
            db.execute("UPDATE deployments SET lease=?", ("f"*32,))
            db.commit()
        self.deny("restart_claim_identity_changed", j, reviewed, engine_factory=lambda: self.fail("engine"))

    def test_daemon_and_foreign_ownership_denied(self):
        j, reviewed, _, _ = self.case()
        old = self.engine.identity.server_id
        self.engine.identity.server_id = "foreign"
        self.deny("inventory_denied", j, reviewed)
        self.engine.identity.server_id = old
        next(iter(self.engine.containers.values()))["Config"]["Labels"][journal.d.LEASE] = "f"*32
        self.deny("restart_reconciliation_unavailable", j, reviewed)

    def test_drift_between_captures_rolls_back(self):
        j, reviewed, _, _ = self.case()
        def drift(calls):
            if calls == 1:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        with self.inventory_hook(drift):
            self.deny("restart_reconciliation_inventory_changed", j, reviewed)

    def test_post_append_inventory_drift_rolls_back(self):
        j, reviewed, _, _ = self.case()
        append = journal.OperationJournal._append
        def changed(db, event):
            append(db, event)
            next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        with patch.object(journal.OperationJournal, "_append", side_effect=changed):
            self.deny("restart_reconciliation_inventory_changed", j, reviewed)

    def test_post_append_expiry_rolls_back(self):
        j, reviewed, _, _ = self.case()
        now, append = [0], journal.OperationJournal._append
        def changed(db, event):
            append(db, event)
            now[0] = 31
        with patch.object(journal.OperationJournal, "_append", side_effect=changed):
            self.deny("inventory_stale", j, reviewed, monotonic=lambda: now[0])

    def test_append_failure_rolls_back_terminal_and_row(self):
        j, reviewed, _, _ = self.case()
        append = journal.OperationJournal._append
        def broken(db, event):
            append(db, event)
            raise RuntimeError("private sentinel")
        with patch.object(journal.OperationJournal, "_append", side_effect=broken):
            self.deny("restart_reconciliation_unavailable", j, reviewed)
        self.assertFalse(self.sql(j, "SELECT * FROM operation_restart_observations"))

    def commit_failure(self, j, *, durable, interrupt=False):
        connect = sqlite3.connect
        class FailedCommit(sqlite3.Connection):
            def commit(self):
                if durable:
                    super().commit()
                if interrupt:
                    raise KeyboardInterrupt("private sentinel")
                raise OSError("private sentinel")
        def hooked(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = FailedCommit
            return connect(path, *args, **kwargs)
        return patch.object(sqlite3, "connect", side_effect=hooked)

    def test_unknown_commit_before_durability_retains_claim(self):
        j, reviewed, _, _ = self.case()
        with self.commit_failure(j, durable=False):
            self.deny("restart_adoption_commit_unknown", j, reviewed)

    def test_lost_acknowledgement_reopens_terminal_history(self):
        j, reviewed, _, _ = self.case()
        with self.commit_failure(j, durable=True):
            with self.assertRaisesRegex(eligibility.RestartDenied, "^restart_adoption_commit_unknown$"):
                self.adoption(j, reviewed)
        self.assert_adopted(j)

    def test_cli_interrupt_before_commit_retains_claim(self):
        j, reviewed, _, _ = self.case()
        out = StringIO()
        with patch.object(journal.OperationJournal, "_append", side_effect=KeyboardInterrupt("private sentinel")), \
                patch.object(preview.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 130)
        self.assertNotIn("private sentinel", out.getvalue())
        self.assert_claimed(j)

    def test_cli_interrupt_after_commit_requires_history_reopen(self):
        j, reviewed, _, _ = self.case()
        out = StringIO()
        with self.commit_failure(j, durable=True, interrupt=True), \
                patch.object(preview.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(reconcile.main(self.argv(reviewed)), 130)
        self.assertEqual(json.loads(out.getvalue())["reason"], "operation_interrupted")
        self.assert_adopted(j)

    def test_retained_rows_are_strictly_validated(self):
        alterations = [
            ("DELETE FROM operation_restart_observations", ()),
            ("UPDATE operation_restart_observations SET claim_seq=4", ()),
            ("UPDATE operation_restart_observations SET lease=?", ("f"*32,)),
            ("UPDATE operation_restart_observations SET observation_digest=?", ("a"*64,)),
            ("UPDATE operation_restart_observations SET comparison='private sentinel'", ()),
            ("UPDATE operation_restart_observations SET commitment=?", ("a"*64,)),
            ("UPDATE operation_events SET phase='owner_adopted_observation' WHERE seq=8", ()),
            ("PRAGMA user_version=8", ()),
        ]
        for statement, args in alterations:
            with self.subTest(statement=statement):
                j, reviewed, _, _ = self.case()
                self.adoption(j, reviewed)
                self.sql(j, statement, args)
                with self.assertRaises(journal.JournalDenied):
                    j.history("lab-one")
                self.setUp()

    def test_concurrent_owners_append_once(self):
        j, reviewed, _, _ = self.case()
        def run(_):
            try:
                return self.adoption(j, reviewed)["status"]
            except eligibility.RestartDenied:
                return "denied"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, range(2)))
        self.assertEqual(sorted(results), ["denied", "owner_restart_adoption_recorded"])
        self.assert_adopted(j)

    def test_terminal_cannot_replay_or_abandon(self):
        j, reviewed, _, _ = self.case()
        self.adoption(j, reviewed)
        for revision, reason in ((7, "journal_revision_conflict"), (8, "operation_not_pending")):
            with self.assertRaisesRegex(eligibility.RestartDenied, "^"+reason+"$"):
                self.adoption(j, reviewed, expected=revision, engine_factory=lambda: self.fail("engine"))
        with self.assertRaisesRegex(journal.JournalDenied, "^operation_not_pending$"):
            j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=8)
        self.assertEqual(self.attempt(j, reviewed, expected=8).claim_state, "not_attempted")
        self.assert_adopted(j)

    def test_successive_restarts_join_latest_baseline_and_original_review(self):
        j, reviewed, _, _ = self.case()
        original = self.sql(j, "SELECT * FROM operation_adoptions")
        self.adoption(j, reviewed)
        for revision in (8, 12):
            result = eligibility.preview(self.registry.path, self.selection._root, scope="lab-one",
                desired_revision=1, expected_revision=revision, engine_factory=lambda: self.engine)
            self.assertEqual(result["baseline_source"], "owner_adopted_restart_observation")
            reviewed = self.record(j, expected=revision)
            self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=revision+1)
            self.assertEqual(self.attempt(j, reviewed, expected=revision+2).exit_code, 0)
            self.assertEqual(self.sql(j, "SELECT adoption_seq FROM operation_restart_claims ORDER BY claim_seq")[-1], (revision,))
            self.adoption(j, reviewed, expected=revision+3)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), original)
        self.assert_adopted(j, revision=16, count=4)

    def test_resource_drift_after_adoption_requires_new_disposition(self):
        j, reviewed, _, _ = self.case()
        self.adoption(j, reviewed)
        old = next(iter(self.engine.containers))
        item = self.engine.containers.pop(old)
        item["Id"] = "e"*64
        self.engine.containers[item["Id"]] = item
        for network in self.engine.networks.values():
            if old in network["Containers"]:
                network["Containers"][item["Id"]] = network["Containers"].pop(old)
        with self.assertRaisesRegex(eligibility.RestartDenied, "^restart_resources_changed$"):
            self.record(j, expected=8)
        self.assert_adopted(j)

    def test_history_reopens_in_independent_process(self):
        j, reviewed, _, _ = self.case()
        self.adoption(j, reviewed)
        result = subprocess.run([sys.executable, "-m", "tools.model_operation_journal", "--registry",
            str(self.registry.path), "history", "lab-one"], capture_output=True, text=True, timeout=15, check=True)
        summary = json.loads(result.stdout)
        self.assertEqual(summary, j.history("lab-one").summary())

    def test_held_registry_and_approval_exclude_other_writers_at_append(self):
        j, reviewed, profile, _ = self.case()
        append, checks = journal.OperationJournal._append, []
        def checked(db, event):
            with self.assertRaises(journal.d.DeploymentError):
                with self.registry.locked():
                    self.fail("registry lock released")
            with closing(sqlite3.connect(profile._authority/"model-approvals.sqlite", timeout=.01)) as other:
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute("BEGIN IMMEDIATE")
            checks.append(True)
            append(db, event)
        with patch.object(journal.OperationJournal, "_append", side_effect=checked):
            self.adoption(j, reviewed)
        self.assertEqual(checks, [True])
        self.assert_adopted(j)

    def test_global_exclusion_removed_only_after_explicit_adoption(self):
        j, reviewed, _, _ = self.case()
        engine = ScopedEngine()
        engine.identity.server_id = "peer-daemon"
        desired = self.peer(engine)
        peer = j.review("lab-two", desired._root, action="apply", desired_revision=1, expected_revision=0,
                        engine_factory=lambda: engine)
        j.confirm("lab-two", desired._root, operation_id=peer.operation_id, desired_revision=1,
                  expected_revision=1, engine_factory=lambda: engine)
        before = j.history("lab-two").events
        args = dict(operation_id=peer.operation_id, desired_revision=1, expected_revision=2,
                    engine_factory=lambda: engine)
        self.assertEqual(j.apply("lab-two", desired._root, **args).reason, "effect_reconciliation_required")
        self.adoption(j, reviewed)
        self.assertEqual(j.history("lab-two").events, before)
        self.assertEqual(j.apply("lab-two", desired._root, **args).exit_code, 0)
        self.assert_adopted(j)

    def test_reserved_final_history_slot_can_close_claim(self):
        j, reviewed, _, _ = self.case()
        with patch.object(journal, "MAX_EVENTS", 8):
            self.adoption(j, reviewed)
        self.assert_adopted(j)

    def test_v9_first_apply_adoption_remains_compatible(self):
        j, event, _, _ = self.confirmed()
        j.upgrade_reconciliation("lab-one")
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        j.upgrade_restart_reconciliation("lab-one")
        self.assertEqual(self.apply(j, event).exit_code, 0)
        self.adopt(j, event)
        self.assertEqual(j.history("lab-one").summary()["applied_history"][-1]["source"], "owner_adopted_observation")

    def test_upgrade_before_claim_preserves_strong_confirmation(self):
        j, reviewed, _, _ = self.prepare()
        witnesses = self.sql(j, "SELECT * FROM operation_witnesses")
        j.upgrade_restart_reconciliation("lab-one")
        self.assertEqual(self.attempt(j, reviewed).exit_code, 0)
        self.adoption(j, reviewed)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), witnesses)
        self.assert_adopted(j)

    def test_failed_upgrade_rolls_back_schema_and_history(self):
        j, _, _, _ = self.claimed()
        before, history = j.path.read_bytes(), journal.OperationJournal._history
        def reject(db, binding, version):
            if version == 9:
                raise journal.JournalDenied("operation_journal_unavailable")
            return history(j, db, binding, version)
        with patch.object(j, "_history", side_effect=reject):
            with self.assertRaises(journal.JournalDenied):
                j.upgrade_restart_reconciliation("lab-one")
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(j.history("lab-one").version, 8)
        self.assert_claimed(j)

    def test_v9_empty_recovery_remains_compatible(self):
        j, event = self.empty_claim()
        j.upgrade_restart_reconciliation("lab-one")
        result = j.recover_empty("lab-one", self.selection._root, operation_id=event.operation_id,
            desired_revision=1, expected_revision=3, engine_factory=lambda: self.engine)
        self.assertEqual(result["status"], "owner_recovery_recorded")
        self.assertFalse(self.engine.mutations())

    def test_v9_changed_context_recovery_remains_compatible(self):
        j, event = self.empty_claim()
        j.upgrade_restart_reconciliation("lab-one")
        self.selection.edit(_edit("lab-one", 1, "none"))
        result = j.recover_changed_empty("lab-one", self.selection._root, operation_id=event.operation_id,
            desired_revision=1, current_desired_revision=2, expected_revision=3, engine_factory=lambda: self.engine)
        self.assertEqual(result["status"], "owner_recovery_recorded")
        self.assertFalse(self.engine.mutations())
