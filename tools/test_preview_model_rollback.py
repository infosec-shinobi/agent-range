"""Controlled source assessment; target selection and runtime remain unqualified."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import preview_model_rollback as rollback
from tools import preview_model_restart as restart
from tools import test_preview_model_restart as fixtures
from tools import test_reconcile_model_restart as adoption
from tools.test_manage_model_binding import _edit


class RequestTests(unittest.TestCase):
    def test_invalid_requests_do_not_query_or_provision(self):
        with TemporaryDirectory() as tmp:
            root, engine = Path(tmp), Mock()
            for scope, desired, expected in (("../bad", 1, 4), ("lab-one", True, 4), ("lab-one", 1, -1)):
                with self.assertRaisesRegex(restart.RestartDenied, "^invalid_restart_request$"):
                    rollback.preview(root/"registry", root/"desired", scope=scope, desired_revision=desired,
                                     expected_revision=expected, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_cli_rejects_imported_target_and_redacts_arguments(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            rollback.main(["--registry", "private-sentinel", "--target", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class SourceTests(unittest.TestCase):
    setUp = fixtures.RestartEligibilityTests.setUp
    register = fixtures.RestartEligibilityTests.register
    plan = fixtures.RestartEligibilityTests.plan
    init = fixtures.RestartEligibilityTests.init
    review = fixtures.RestartEligibilityTests.review
    sql = fixtures.RestartEligibilityTests.sql
    ready = fixtures.RestartEligibilityTests.ready
    confirm = fixtures.RestartEligibilityTests.confirm
    confirmed = fixtures.RestartEligibilityTests.confirmed
    apply = fixtures.RestartEligibilityTests.apply
    adopt = fixtures.RestartEligibilityTests.adopt
    applied = fixtures.RestartEligibilityTests.applied
    baseline = fixtures.RestartEligibilityTests.baseline

    def sample(self, *, expected=4, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            return rollback.preview(self.registry.path, self.selection._root, scope="lab-one",
                desired_revision=1, expected_revision=expected, **kwargs)
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
            self.assertTrue(all(a[0] == "info" or a[:2] in (("container", "ls"), ("network", "ls"),
                ("container", "inspect"), ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def test_initial_source_has_no_target_or_execution_permission(self):
        j, event, _, _ = self.baseline()
        result = self.sample()
        self.assertEqual((result["status"], result["target"], result["execution"]),
            ("source_reviewable_target_required", "not_selected", "blocked"))
        self.assertEqual(result["target_generation"], "fresh_generation_required")
        self.assertEqual(result["target_approval"], "new_approval_required")
        self.assertIsNone(result["applied_revision"])
        for private in (str(self.root), event.operation_id, *self.engine.containers, *self.engine.networks):
            self.assertNotIn(private, json.dumps(result))
        self.assertEqual(j.history("lab-one").revision, 4)

    def test_bifrost_cli(self):
        self.baseline("bifrost")
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(rollback.main(["--registry", str(self.registry.path), "--selection", str(self.selection._root),
                "--scope", "lab-one", "--desired-revision", "1", "--expected-revision", "4"]), 0)
        self.assertEqual(json.loads(out.getvalue())["gateway"], "bifrost")

    def test_stopped_source_readiness_is_separate(self):
        self.baseline()
        next(iter(self.engine.containers.values()))["State"].update(Running=False, Status="exited")
        self.assertEqual(self.sample()["readiness"], "not_established")

    def test_uncertain_source_denies_before_engine(self):
        self.applied()
        engine = Mock()
        with self.assertRaisesRegex(restart.RestartDenied, "^effect_reconciliation_required$"):
            self.sample(expected=3, engine_factory=engine)
        engine.assert_not_called()

    def test_stale_and_changed_desired_deny(self):
        self.baseline()
        with self.assertRaisesRegex(restart.RestartDenied, "^journal_revision_conflict$"):
            self.sample(expected=3)
        self.selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaises(restart.RestartDenied):
            self.sample()

    def test_revocation_does_not_restore_source_approval(self):
        _, _, profile, cfg = self.baseline()
        profile.revoke_config(cfg)
        with self.assertRaises(restart.RestartDenied):
            self.sample()

    def test_manifest_corruption_denies(self):
        self.baseline()
        self.engine.manifest_path.write_bytes(b"private sentinel")
        with self.assertRaisesRegex(restart.RestartDenied, "^manifest_mismatch$"):
            self.sample()

    def test_expired_capture_denies(self):
        self.baseline()
        ticks = iter((0, 100))
        with self.assertRaisesRegex(restart.RestartDenied, "^inventory_stale$"):
            self.sample(monotonic=lambda: next(ticks))

    def test_raw_typed_errors_are_redacted(self):
        self.baseline()
        with patch.object(rollback, "_reviewed_restart", side_effect=restart.RestartDenied("private sentinel")):
            with self.assertRaisesRegex(restart.RestartDenied, "^rollback_source_unavailable$"):
                self.sample()

    def test_latest_restart_adoption_is_used(self):
        # Reuse the independently tested full owner workflow fixture, not an
        # imported summary, while keeping its TestCase out of discovery globals.
        fixture = adoption.RestartAdoptionTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        j, reviewed, _, _ = fixture.case()
        fixture.adoption(j, reviewed)
        before = j.path.read_bytes()
        result = rollback.preview(fixture.registry.path, fixture.selection._root, scope="lab-one",
            desired_revision=1, expected_revision=8, engine_factory=lambda: fixture.engine)
        self.assertEqual(result["baseline_source"], "owner_adopted_restart_observation")
        self.assertEqual(j.path.read_bytes(), before)
