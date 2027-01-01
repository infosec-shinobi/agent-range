"""H05c2c1 controlled independent claim inventory, no Docker or provider calls."""
import json
import os
from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from tools import model_operation_journal as journal
from tools.model_operation_journal import JournalDenied, main
from tools.test_manage_model_binding import _edit
from tools import test_managed_model_apply as fixtures
from tools import test_model_effect_entry as entry_fixtures


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ClaimReconciliationTests(unittest.TestCase):
    setUp = fixtures.ManagedApplyTests.setUp
    register = fixtures.ManagedApplyTests.register
    plan = fixtures.ManagedApplyTests.plan
    init = fixtures.ManagedApplyTests.init
    review = fixtures.ManagedApplyTests.review
    sql = fixtures.ManagedApplyTests.sql
    ready = fixtures.ManagedApplyTests.ready
    confirm = fixtures.ManagedApplyTests.confirm
    confirmed = fixtures.ManagedApplyTests.confirmed
    apply = fixtures.ManagedApplyTests.apply
    assert_claim = fixtures.ManagedApplyTests.assert_claim
    entry = entry_fixtures.EffectEntryTests.entry

    def preview(self, j, event, *, expected=3, revision=1, **kwargs):
        kwargs.setdefault("engine_factory", lambda: self.engine)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        calls = len(self.engine.calls)
        try:
            return j.preview_reconciliation("lab-one", self.selection._root,
                operation_id=event.operation_id, desired_revision=revision,
                expected_revision=expected, **kwargs)
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def assert_projection(self, result, lease, manifest, coverage, candidate=False):
        self.assertEqual((result["lease"], result["manifest"], result["inventory"]),
                         (lease, manifest, coverage))
        self.assertEqual(result["candidate"], "matching_ready_observation" if candidate else "not_established")
        self.assertIsNone(result["applied_revision"])
        self.assertEqual(result["phase"], "effect_claimed_uncertain")
        self.assertEqual(result["lease_attribution"], "not_recorded")
        self.assertEqual(result["execution"], "blocked")
        self.assertEqual(result["runtime_qualification"], "not_assessed")
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_litellm_ready(self):
        j, event, _, _ = self.confirmed()
        self.assertEqual(self.apply(j, event).exit_code, 0)
        self.assert_projection(self.preview(j, event), "reserved", "verified", "complete", True)
        self.assert_claim(j, leased=True)

    def test_bifrost_ready_and_cli(self):
        j, event, _, _ = self.confirmed(provider="bifrost")
        self.assertEqual(self.apply(j, event).exit_code, 0)
        out = StringIO()
        with patch.object(journal.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(main(["--registry", str(self.registry.path), "preview-reconciliation",
                "lab-one", event.operation_id, "--selection", str(self.selection._root),
                "--desired-revision", "1", "--expected-revision", "3"]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["gateway"], "bifrost")
        self.assert_projection(result, "reserved", "verified", "complete", True)
        self.assert_claim(j, leased=True)

    def test_claim_without_lease(self):
        j, event, _, _ = self.confirmed()
        with self.entry(j, event):
            pass
        self.assert_projection(self.preview(j, event), "unreserved", "not_applicable", "empty")
        self.assert_claim(j, leased=False)

    def test_reserved_empty_and_missing_manifest(self):
        j, event, _, _ = self.confirmed()
        self.engine.fail_config = True
        self.assertNotEqual(self.apply(j, event).exit_code, 0)
        self.assert_projection(self.preview(j, event), "reserved", "verified", "empty")
        self.engine.manifest_path.unlink()
        self.assert_projection(self.preview(j, event), "reserved", "missing", "empty")
        self.assert_claim(j, leased=True)

    def test_partial_inventory(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        self.engine._run("container", "rm", next(iter(self.engine.containers)))
        self.assert_projection(self.preview(j, event), "reserved", "verified", "partial")

    def test_nonhealthy_and_missing_manifest_never_candidate(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        state = next(iter(self.engine.containers.values()))["State"]
        state["Health"]["Status"] = "starting"
        self.assert_projection(self.preview(j, event), "reserved", "verified", "complete")
        state["Health"]["Status"] = "healthy"
        self.engine.manifest_path.unlink()
        self.assert_projection(self.preview(j, event), "reserved", "missing", "complete")

    def test_manifest_corruption_denied(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        self.engine.manifest_path.write_bytes(b"private sentinel")
        with self.assertRaisesRegex(JournalDenied, "^manifest_mismatch$"):
            self.preview(j, event, engine_factory=lambda: self.fail("no engine"))

    def test_foreign_inventory_not_empty(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        next(iter(self.engine.containers.values()))["Config"]["Labels"][journal.d.SERVICE] = "foreign"
        with self.assertRaisesRegex(JournalDenied, "^inventory_denied$"):
            self.preview(j, event)

    def test_no_claim_or_stale_revision_no_engine(self):
        j, event, _, _ = self.confirmed()
        with self.assertRaisesRegex(JournalDenied, "^operation_not_claimed$"):
            self.preview(j, event, expected=2, engine_factory=lambda: self.fail("no engine"))
        with self.entry(j, event):
            pass
        with self.assertRaisesRegex(JournalDenied, "^journal_revision_conflict$"):
            self.preview(j, event, expected=2, engine_factory=lambda: self.fail("no engine"))

    def test_desired_edit_denied_before_engine(self):
        j, event, _, _ = self.confirmed()
        with self.entry(j, event):
            pass
        self.selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(JournalDenied, "^selection_revision_conflict$"):
            self.preview(j, event, engine_factory=lambda: self.fail("no engine"))

    def test_freshness_and_engine_failure(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        ticks = iter((0, 100))
        with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
            self.preview(j, event, monotonic=lambda: next(ticks))
        with self.assertRaisesRegex(JournalDenied, "^reconciliation_unavailable$"):
            self.preview(j, event, engine_factory=lambda: (_ for _ in ()).throw(RuntimeError("private sentinel")))

    def test_replay_stays_blocked_after_matching_observation(self):
        j, event, _, _ = self.confirmed()
        self.apply(j, event)
        self.preview(j, event)
        result = self.apply(j, event, expected=3)
        self.assertEqual(result.reason, "effect_reconciliation_required")
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_changed_review_commitment_denied_before_engine(self):
        j, event, _, _ = self.confirmed()
        with self.entry(j, event):
            pass
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("a"*64,))
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.preview(j, event, engine_factory=lambda: self.fail("no engine"))

    def test_out_of_band_start_does_not_prove_claim_attribution(self):
        j, event, _, _ = self.confirmed()
        with self.entry(j, event):
            pass
        with self.registry.locked() as db:
            generation = self.registry._row(db, "lab-one")["generation"]
        self.registry.start(self.engine, "lab-one", generation)
        self.assert_projection(self.preview(j, event), "reserved", "verified", "complete", True)
        self.assert_claim(j, leased=True)
