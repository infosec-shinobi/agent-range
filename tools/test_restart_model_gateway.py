"""H05c3b2b2 controlled owned recreation, never native Docker qualification."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools import model_restart_claim as claim
from tools import restart_model_gateway as restart
from tools import test_model_restart_claim as fixtures
from tools import preview_model_restart as preview
from tools.test_observe_model_deployment import ScopedEngine


class RecreateEngine(ScopedEngine):
    """Independent current inventory changes, retained networks and fixed IDs."""
    def __init__(self):
        super().__init__()
        self.recreates = 0
        self.mode = "normal"
        self.on_config = None
        self.before_restart = None
        self.after_restart = None

    def _run(self, *args, **kwargs):
        if args[0] == "compose" and "up" in args and "--force-recreate" in args:
            self.calls.append((args, kwargs))
            self.recreates += 1
            if self.before_restart:
                self.before_restart()
            project = args[args.index("--project-name")+1]
            own = {cid: item for cid, item in self.containers.items()
                   if item["Config"]["Labels"][journal.d.PROJECT] == project}
            if self.mode != "no_effect":
                changed = {cid: f"{int(cid, 16)+4096*self.recreates:064x}" for cid in own}
                for cid, item in own.items():
                    self.containers.pop(cid)
                    item["Id"] = changed[cid]
                    item["State"].update(Running=True, Status="running", Health={"Status": "healthy"})
                    self.containers[item["Id"]] = item
                for network in self.networks.values():
                    for old, new in changed.items():
                        if old in network["Containers"]:
                            network["Containers"][new] = network["Containers"].pop(old)
            if self.mode == "partial":
                cid = next(iter(self.containers))
                self.containers.pop(cid)
                for net in self.networks.values():
                    net["Containers"].pop(cid, None)
            elif self.mode == "foreign":
                next(iter(self.containers.values()))["Config"]["Labels"][journal.d.LEASE] = "f"*32
            elif self.mode == "network_changed":
                old = next(iter(self.networks))
                net = self.networks.pop(old)
                net["Id"] = "e"*64
                self.networks[net["Id"]] = net
                for container in self.containers.values():
                    for endpoint in container["NetworkSettings"]["Networks"].values():
                        if endpoint["NetworkID"] == old:
                            endpoint["NetworkID"] = net["Id"]
            elif self.mode == "unhealthy":
                next(iter(self.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
            if self.after_restart:
                self.after_restart()
            if self.fail_up:
                raise OSError("private sentinel")
            return ""
        result = super()._run(*args, **kwargs)
        if args[0] == "compose" and "config" in args and self.on_config:
            self.on_config()
        return result


class RequestTests(unittest.TestCase):
    def test_invalid_requests_no_files_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = Mock()
            for op, desired, expected in (("../private", 1, 6), ("0"*32, 1, 6),
                                          ("a"*32, True, 6), ("a"*32, 1, False)):
                result = restart.restart(root/"registry", root/"desired", scope="lab-one", operation_id=op,
                                         desired_revision=desired, expected_revision=expected, engine_factory=engine)
                self.assertEqual((result.exit_code, result.claim_state, result.reason),
                                 (1, "not_attempted", "invalid_restart_request"))
                self.assertIsNone(result.summary()["phase"])
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_cli_argument_redaction(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            restart.main(["--registry", "private-sentinel", "--desired-revision", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class RestartEffectTests(unittest.TestCase):
    register = fixtures.RestartClaimTests.register
    plan = fixtures.RestartClaimTests.plan
    init = fixtures.RestartClaimTests.init
    review = fixtures.RestartClaimTests.review
    sql = fixtures.RestartClaimTests.sql
    ready = fixtures.RestartClaimTests.ready
    confirm = fixtures.RestartClaimTests.confirm
    confirmed = fixtures.RestartClaimTests.confirmed
    apply = fixtures.RestartClaimTests.apply
    adopt = fixtures.RestartClaimTests.adopt
    applied = fixtures.RestartClaimTests.applied
    baseline = fixtures.RestartClaimTests.baseline
    record = fixtures.RestartClaimTests.record
    reviewed = fixtures.RestartClaimTests.reviewed
    prepare = fixtures.RestartClaimTests.prepare
    assert_claimed = fixtures.RestartClaimTests.assert_claimed
    commit_failure = fixtures.RestartClaimTests.commit_failure

    def setUp(self):
        fixtures.RestartClaimTests.setUp(self)
        self.engine = RecreateEngine()

    def attempt(self, j, reviewed, *, expected=6, unchanged=True, **kwargs):
        kwargs.setdefault("engine_factory", lambda: self.engine)
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        try:
            return restart.restart(self.registry.path, self.selection._root, scope="lab-one",
                                   operation_id=reviewed["operation_id"], desired_revision=1,
                                   expected_revision=expected, **kwargs)
        finally:
            if unchanged:
                self.assertEqual(before, {p: p.read_bytes() for p in before})

    def assert_uncertain(self, j, result, *, outcome="denied", code=1):
        self.assertEqual((result.outcome, result.exit_code, result.claim_state), (outcome, code, "committed"))
        summary = result.summary()
        self.assertEqual(summary["status"], "reconciliation_required")
        self.assertEqual(summary["phase"], "restart_claimed_uncertain")
        self.assertIsNone(summary["applied_revision"])
        self.assertEqual(summary["runtime_qualification"], "not_assessed")
        self.assert_claimed(j)

    def test_litellm_owned_recreation_retains_lease_and_nonzero_charge(self):
        j, reviewed, profile, cfg = self.prepare()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        old_containers, old_networks = set(self.engine.containers), deepcopy(self.engine.networks)
        manifest = self.engine.manifest_path.read_bytes()
        calls = len(self.engine.calls)
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result, outcome="restart_returned", code=0)
        self.assertTrue(old_containers.isdisjoint(self.engine.containers))
        self.assertEqual(set(self.engine.networks), set(old_networks))
        self.assertEqual(self.engine.manifest_path.read_bytes(), manifest)
        mutations = [a for a, _ in self.engine.calls[calls:] if a[0] == "compose" and "up" in a]
        self.assertEqual(len(mutations), 1)
        command = mutations[0]
        self.assertEqual(command[command.index("up"):], (
            "up", "--detach", "--no-build", "--pull", "never", "--force-recreate", "--no-deps",
            *sorted(journal.d.SERVICES)))
        self.assertEqual(len(self.engine.mutations()), 2)
        for private in (*self.sql(j, "SELECT generation,lease,plan_commitment,commitment FROM operation_restart_claims")[0],
                        token, str(self.root)):
            self.assertNotIn(private, json.dumps(result.summary()))

    def test_bifrost_cli_leaves_reconciliation_required(self):
        j, reviewed, _, _ = self.prepare("bifrost")
        out = StringIO()
        with patch.object(preview.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(restart.main([
                "--registry", str(self.registry.path), "--selection", str(self.selection._root),
                "--scope", "lab-one", "--desired-revision", "1", "--expected-revision", "6",
                reviewed["operation_id"]]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual((result["gateway"], result["outcome"], result["execution"]),
                         ("bifrost", "restart_returned", "reconciliation_required"))
        self.assert_claimed(j)

    def test_stopped_resources_can_be_explicitly_reviewed_and_restarted(self):
        j, _, _, _ = self.baseline()
        for item in self.engine.containers.values():
            item["State"].update(Running=False, Status="exited")
        reviewed = self.record(j)
        self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        self.assert_uncertain(j, self.attempt(j, reviewed), outcome="restart_returned", code=0)

    def test_one_shot_effect_and_closed_context_cannot_replay(self):
        j, reviewed, _, _ = self.prepare()
        with claim._claim_entry(self.registry.path, self.selection._root, scope="lab-one",
                operation_id=reviewed["operation_id"], desired_revision=1, expected_revision=6,
                engine_factory=lambda: self.engine) as held:
            held._restart()
            with self.assertRaisesRegex(preview.RestartDenied, "^effect_entry_consumed$"):
                held._restart()
        with self.assertRaisesRegex(preview.RestartDenied, "^held_restart_claim_required$"):
            held._restart()
        self.assertEqual(self.engine.recreates, 1)
        self.assert_claimed(j)

    def test_registry_query_only_and_authority_writer_stay_held_during_effect(self):
        j, reviewed, profile, _ = self.prepare()
        checks = []
        def held_locks():
            with self.assertRaises(journal.d.DeploymentError):
                with self.registry.locked():
                    self.fail("registry lock released")
            with closing(sqlite3.connect(profile._authority/"model-approvals.sqlite", timeout=.01)) as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("BEGIN IMMEDIATE")
            checks.append(True)
        self.engine.before_restart = held_locks
        self.assert_uncertain(j, self.attempt(j, reviewed), outcome="restart_returned", code=0)
        self.assertEqual(checks, [True])

    def test_missing_upgrade_and_stale_revision_do_not_claim(self):
        j, reviewed, _, _ = self.prepare(upgrade=False)
        result = self.attempt(j, reviewed, engine_factory=Mock())
        self.assertEqual((result.claim_state, result.reason), ("not_attempted", "journal_restart_claim_upgrade_required"))
        j.upgrade_restart_claim("lab-one")
        result = self.attempt(j, reviewed, expected=5, engine_factory=Mock())
        self.assertEqual((result.claim_state, result.reason), ("not_attempted", "journal_revision_conflict"))
        self.assertEqual(j.history("lab-one").revision, 6)
        self.assertEqual(self.engine.recreates, 0)

    def test_legacy_generic_confirmation_cannot_execute(self):
        j, _, _, _ = self.baseline()
        event = self.review(j, action="restart", expected=4)
        self.confirm(j, event, expected=5)
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        result = self.attempt(j, {"operation_id": event.operation_id})
        self.assertEqual((result.claim_state, result.reason), ("not_attempted", "restart_review_changed"))
        self.assertEqual(self.engine.recreates, 0)

    def test_state_drift_before_claim_does_not_execute(self):
        j, reviewed, _, _ = self.prepare()
        next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        result = self.attempt(j, reviewed)
        self.assertEqual((result.claim_state, result.reason), ("not_attempted", "restart_review_changed"))
        self.assertEqual(j.history("lab-one").revision, 6)

    def test_replay_after_normal_return_does_not_recreate_again(self):
        j, reviewed, _, _ = self.prepare()
        self.assert_uncertain(j, self.attempt(j, reviewed), outcome="restart_returned", code=0)
        for revision in (6, 7):
            result = self.attempt(j, reviewed, expected=revision, engine_factory=Mock())
            self.assertEqual(result.claim_state, "not_attempted")
        self.assertEqual(self.engine.recreates, 1)

    def test_config_failure_retains_claim_without_mutation(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.fail_config = True
        self.assert_uncertain(j, self.attempt(j, reviewed))
        self.assertEqual(self.engine.recreates, 0)

    def test_up_failure_after_mutation_retains_lease_and_uncertainty(self):
        j, reviewed, _, _ = self.prepare()
        old = set(self.engine.containers)
        self.engine.fail_up = True
        self.assert_uncertain(j, self.attempt(j, reviewed))
        self.assertTrue(old.isdisjoint(self.engine.containers))
        self.assertEqual(self.engine.recreates, 1)

    def test_no_effect_from_up_return_is_denied(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.mode = "no_effect"
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "deployment_restart_resources_changed")

    def test_network_replacement_is_not_accepted(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.mode = "network_changed"
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "deployment_restart_resources_changed")

    def test_partial_post_effect_inventory_is_denied(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.mode = "partial"
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "deployment_restart_incomplete")

    def test_foreign_post_effect_inventory_is_denied(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.mode = "foreign"
        self.assert_uncertain(j, self.attempt(j, reviewed))

    def test_unhealthy_post_effect_state_does_not_infer_qualification(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.mode = "unhealthy"
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result, outcome="restart_returned", code=0)
        self.assertEqual(result.summary()["control_effectiveness"], "not_assessed")

    def test_config_time_drift_blocks_up_after_claim(self):
        j, reviewed, _, _ = self.prepare()
        now = [0]
        self.engine.on_config = lambda: now.__setitem__(0, 31)
        result = self.attempt(j, reviewed, monotonic=lambda: now[0])
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "inventory_stale")
        self.assertEqual(self.engine.recreates, 0)

    def test_elapsed_effect_time_retains_claim_without_success(self):
        j, reviewed, _, _ = self.prepare()
        now = [0]
        self.engine.after_restart = lambda: now.__setitem__(0, 31)
        result = self.attempt(j, reviewed, monotonic=lambda: now[0])
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "inventory_stale")
        self.assertEqual(self.engine.recreates, 1)

    def test_config_inventory_drift_blocks_mutation(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.on_config = lambda: next(iter(self.engine.containers.values()))["State"]["Health"].update(Status="unhealthy")
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "restart_inventory_changed")
        self.assertEqual(self.engine.recreates, 0)

    def test_sealed_bytes_changed_during_effect_do_not_get_blessed(self):
        j, reviewed, profile, _ = self.prepare()
        generation = self.sql(j, "SELECT generation FROM operation_adoptions")[0][0]
        path = profile._path("lab-one", generation)/"gateway/gateway.key"
        self.engine.after_restart = lambda: path.write_bytes(profile._new_gateway_key())
        self.assert_uncertain(j, self.attempt(j, reviewed, unchanged=False))
        self.assertEqual(self.engine.recreates, 1)

    def test_pending_claim_record_changed_after_config_blocks_mutation(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.on_config = lambda: self.sql(j, "UPDATE operation_restart_claims SET commitment=?", ("a"*64,))
        result = self.attempt(j, reviewed)
        self.assertEqual((result.claim_state, result.exit_code), ("committed", 1))
        self.assertEqual(self.engine.recreates, 0)
        with self.assertRaises(journal.JournalDenied):
            j.history("lab-one")

    def test_commit_unknown_after_durability_never_enters_effect(self):
        j, reviewed, _, _ = self.prepare()
        with self.commit_failure(j, durable=True):
            result = self.attempt(j, reviewed)
        self.assertEqual((result.claim_state, result.reason), ("commit_unknown", "restart_claim_commit_unknown"))
        self.assertIsNone(result.summary()["phase"])
        self.assertEqual(result.summary()["status"], "reconciliation_required")
        self.assert_claimed(j)
        self.assertEqual(self.engine.recreates, 0)

    def test_commit_unknown_before_durability_keeps_confirmation(self):
        j, reviewed, _, _ = self.prepare()
        with self.commit_failure(j, durable=False):
            result = self.attempt(j, reviewed)
        self.assertEqual((result.claim_state, result.reason), ("commit_unknown", "restart_claim_commit_unknown"))
        self.assertEqual(j.history("lab-one").revision, 6)
        self.assertEqual(self.engine.recreates, 0)

    def test_interruption_before_recreation_is_fixed_and_retained(self):
        j, reviewed, _, _ = self.prepare()
        def interrupted():
            raise KeyboardInterrupt("private sentinel")
        self.engine.before_restart = interrupted
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result, outcome="interrupted", code=130)
        self.assertEqual(result.reason, "operation_interrupted")

    def test_interruption_after_recreation_is_fixed_and_retained(self):
        j, reviewed, _, _ = self.prepare()
        def interrupted():
            raise KeyboardInterrupt("private sentinel")
        self.engine.after_restart = interrupted
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result, outcome="interrupted", code=130)
        self.assertNotIn("private sentinel", json.dumps(result.summary()))

    def test_raw_typed_error_is_not_echoed(self):
        j, reviewed, _, _ = self.prepare()
        def injected():
            raise preview.RestartDenied("private sentinel")
        self.engine.before_restart = injected
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "restart_effect_unavailable")

    def test_private_helper_requires_live_read_only_registry_context(self):
        j, reviewed, _, _ = self.prepare()
        with self.registry.locked() as db:
            row = self.registry._row(db, "lab-one")
            with self.assertRaisesRegex(journal.d.DeploymentError, "^deployment_restart_context_required$"):
                self.registry._restart_locked(db, self.engine, "lab-one", row["generation"],
                    provider=row["provider"], _expected_row=row, _resources=(), _revalidate=lambda: None,
                    _authority=lambda: None)
        self.assertEqual(self.engine.recreates, 0)

    def test_foreign_daemon_before_claim_has_no_mutation(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.identity.server_id = "foreign-daemon"
        result = self.attempt(j, reviewed)
        self.assertEqual(result.claim_state, "not_attempted")
        self.assertEqual(self.engine.recreates, 0)

    def test_failed_private_effect_is_still_one_shot(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.fail_config = True
        with claim._claim_entry(self.registry.path, self.selection._root, scope="lab-one",
                operation_id=reviewed["operation_id"], desired_revision=1, expected_revision=6,
                engine_factory=lambda: self.engine) as held:
            with self.assertRaises(OSError):
                held._restart()
            self.engine.fail_config = False
            with self.assertRaisesRegex(preview.RestartDenied, "^effect_entry_consumed$"):
                held._restart()
        self.assertEqual(self.engine.recreates, 0)
        self.assert_claimed(j)

    def test_concurrent_public_attempts_execute_once(self):
        j, reviewed, _, _ = self.prepare()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.attempt(j, reviewed), range(2)))
        self.assertEqual(sum(r.outcome == "restart_returned" for r in results), 1)
        self.assertEqual(self.engine.recreates, 1)
        self.assert_claimed(j)

    def test_daemon_identity_drift_after_effect_is_denied(self):
        j, reviewed, _, _ = self.prepare()
        self.engine.after_restart = lambda: setattr(self.engine.identity, "server_id", "foreign-daemon")
        result = self.attempt(j, reviewed)
        self.assert_uncertain(j, result)
        self.assertEqual(result.reason, "deployment_restart_identity_changed")
