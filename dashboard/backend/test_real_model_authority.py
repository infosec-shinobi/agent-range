"""Shared durable authority fixtures; no actual model call or reservation."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import hashlib
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_http import BifrostApprovalStore
from dashboard.backend.model_approval import ApprovalError, ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_contract import TrustedInputBound, reservation_evidence
from dashboard.backend.test_model_gateway_contract import GEN, config, parse as parse_config
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_model_provider import payload as synthetic_payload


def intent(generation=GEN, scope="lab-one", gateway="litellm", upstream="commercial"):
    raw = envelope(gateway, upstream)
    raw["config"].update(generation=generation, scope_id=scope)
    return parse(raw)


class RealAuthorityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.path = self.directory / "model-approvals.sqlite"
        self.synthetic = ApprovalStore.initialize(self.directory)
        self.real = RealApprovalStore(self.directory)
        self.intent = intent()
        self.raw = payload()
        self.bound = TrustedInputBound(self.intent.binding, "chat",
                                       hashlib.sha256(self.raw).hexdigest(), "1"*64, 11)
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def rows(self, query, params=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query, params).fetchall()

    def activate(self, value=None):
        value = self.intent if value is None else value
        self.real.upgrade()
        self.real.approve(value)
        token = self.real.issue(value, "agent-one")
        self.real.transition(value, "agent-one", "draft", "active")
        self.real.policy(value, "agent-one", "chat", True)
        return "Bearer " + token

    def plan(self, auth, **kwargs):
        args = dict(intent=self.intent, raw=self.raw, authorization=auth, bound=self.bound)
        return self.real._plan(**(args | kwargs)).reason

    def test_explicit_migration_no_creation_no_activation_idempotent(self):
        with self.assertRaisesRegex(ApprovalError, "^authority_unavailable$"):
            self.real.approve(self.intent)
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(1,)])
        absent = self.directory / "absent"
        with self.assertRaisesRegex(ApprovalError, "^authority_unavailable$"):
            RealApprovalStore(absent).upgrade()
        self.assertFalse(absent.exists())
        self.real.upgrade()
        RealApprovalStore(self.directory).upgrade()
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(2,)])
        self.assertEqual(self.rows("SELECT * FROM approvals"), [])
        self.assertEqual(self.rows("SELECT * FROM real_approvals"), [])

    def test_migration_preserves_existing_synthetic_budget_identity_policy(self):
        old = parse_config(config())
        self.synthetic.approve(old)
        token = self.synthetic.issue(old, "agent-one")
        self.synthetic.transition(old, "agent-one", "draft", "active")
        self.synthetic.policy(old, "agent-one", "chat", True)
        runner = AuthorizedSyntheticIngress(old, self.synthetic)
        for _ in range(2):
            self.assertEqual(runner.invoke(synthetic_payload(), authorization="Bearer "+token).outcome,
                             "synthetic_response")
        before = self.rows("SELECT * FROM usage"), self.rows("SELECT * FROM identities"), self.rows("SELECT * FROM policies")
        self.real.upgrade()
        self.assertEqual((self.rows("SELECT * FROM usage"), self.rows("SELECT * FROM identities"),
                          self.rows("SELECT * FROM policies")), before)
        reopened = AuthorizedSyntheticIngress(old, ApprovalStore(self.directory))
        self.assertEqual(reopened.invoke(synthetic_payload(), authorization="Bearer "+token).outcome,
                         "synthetic_response")
        self.assertEqual(reopened.invoke(synthetic_payload(), authorization="Bearer "+token).outcome,
                         "budget_denied")

    def test_cross_provider_cas_tombstones_and_no_implicit_fallback(self):
        old = parse_config(config())
        self.synthetic.approve(old)
        self.real.upgrade()
        new = intent("b"*32, gateway="bifrost")
        for previous in (None, "f"*32):
            with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
                self.real.approve(new, previous=previous)
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            self.real.approve(self.intent, previous=GEN)
        self.real.approve(new, previous=GEN)
        with self.assertRaisesRegex(ApprovalError, "^generation_denied$"):
            self.synthetic.revoke(old)
        self.assertEqual(self.rows("SELECT * FROM usage"), [("lab-one",GEN,"chat",0,0)])
        with self.assertRaisesRegex(ApprovalError, "^fixture_config_denied$"):
            BifrostApprovalStore(self.directory).approve(new.config, previous=new.config.generation)
        later = parse_config(config("bifrost") | {"generation":"c"*32})
        bifrost = BifrostApprovalStore(self.directory)
        bifrost.approve(later, previous="b"*32)
        with self.assertRaisesRegex(ApprovalError, "^generation_denied$"):
            self.real.revoke(new)
        bifrost.revoke(later)
        for store, value in ((self.real,new),(self.synthetic,old),(bifrost,later)):
            with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
                store.approve(value)
        self.assertEqual(self.rows("SELECT active FROM approvals"), [(0,), (0,), (0,)])

    def test_lifecycle_policy_and_exact_bound_revalidated_transactionally(self):
        self.real.upgrade()
        self.real.approve(self.intent)
        token = self.real.issue(self.intent, "agent-one")
        auth = "Bearer "+token
        self.assertEqual(self.plan(auth), "identity_or_scope_denied")
        self.real.transition(self.intent, "agent-one", "draft", "active")
        self.assertEqual(self.plan(auth), "route_denied")
        self.real.policy(self.intent, "agent-one", "chat", True)
        self.assertEqual(self.plan(auth), "reservation_planned")
        self.assertEqual(self.plan(auth, bound=None), "metering_denied")
        self.assertEqual(self.plan(auth, raw=payload(prompt="other")), "metering_denied")
        self.real.policy(self.intent, "agent-one", "chat", False)
        self.assertEqual(self.plan(auth), "route_denied")
        self.real.policy(self.intent, "agent-one", "chat", True)
        self.real.transition(self.intent, "agent-one", "active", "suspended")
        self.assertEqual(self.plan(auth), "identity_or_scope_denied")
        self.real.transition(self.intent, "agent-one", "suspended", "active")
        self.assertEqual(self.plan(auth), "reservation_planned")
        self.real.transition(self.intent, "agent-one", "active", "retired")
        self.assertEqual(self.plan(auth), "identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^lifecycle_denied$"):
            self.real.transition(self.intent, "agent-one", "retired", "active")

    def test_expiry_no_reissue_and_scope_generation_isolation(self):
        auth = self.activate()
        other = intent(scope="lab-two", upstream="self_hosted")
        other_auth = self.activate(other)
        self.assertEqual(self.plan(other_auth), "identity_or_scope_denied")
        self.assertEqual(self.plan(auth, intent=other), "identity_or_scope_denied")
        with patch("dashboard.backend.model_approval.time.time", return_value=10**12):
            self.assertEqual(self.plan(auth), "identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^identity_exists$"):
            self.real.issue(self.intent, "agent-one")
        self.real.revoke(self.intent)
        self.assertEqual(self.plan(auth), "real_approval_denied")
        self.assertEqual(self.rows("SELECT scope FROM approvals WHERE active=1"), [("lab-two",)])

    def test_reopen_exact_binding_and_forgery_deny(self):
        auth = self.activate()
        self.real = RealApprovalStore(self.directory)
        self.assertEqual(self.plan(auth), "reservation_planned")
        raw = envelope()
        raw["reviews"][0]["pricing_review_sha256"] = "3"*64
        changed = parse(raw)
        self.assertEqual(self.plan(auth, intent=changed), "real_approval_denied")
        with self.assertRaisesRegex(ApprovalError, "^generation_denied$"):
            self.real.revoke(changed)
        forged = replace(self.intent, reviews=())
        with self.assertRaisesRegex(ApprovalError, "^real_approval_denied$"):
            self.real.approve(forged)
        self.assertEqual(self.plan(auth, intent=forged), "real_approval_denied")
        self.assertEqual(self.plan(auth), "reservation_planned")

    def test_concurrent_cross_kind_compare_and_swap_one_winner(self):
        self.synthetic.approve(parse_config(config()))
        self.real.upgrade()
        a = intent("b"*32)
        b = parse_config(config("bifrost") | {"generation":"c"*32})
        def try_approve(pair):
            store, value = pair
            try:
                store.approve(value, previous=GEN)
                return "approved"
            except ApprovalError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(try_approve, [(self.real,a), (BifrostApprovalStore(self.directory),b)]))
        self.assertEqual(results.count("approved"), 1)
        self.assertEqual(results.count("generation_conflict"), 1)
        self.assertEqual(len(self.rows("SELECT generation FROM approvals WHERE active=1")), 1)
        self.assertEqual(len(self.rows("SELECT generation FROM approvals")), 2)

    def test_approval_marker_failure_rolls_back_rotation(self):
        old = parse_config(config())
        self.synthetic.approve(old)
        self.real.upgrade()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TRIGGER fail_marker BEFORE INSERT ON real_approvals
                BEGIN SELECT RAISE(ABORT,'private-sentinel'); END""")
        with self.assertRaisesRegex(ApprovalError, "^authority_unavailable$"):
            self.real.approve(intent("b"*32), previous=GEN)
        self.assertEqual(self.rows("SELECT generation,active FROM approvals"), [(GEN,1)])
        self.assertEqual(self.rows("SELECT * FROM real_approvals"), [])

    def test_schema_and_marker_damage_fail_closed(self):
        auth = self.activate()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE real_approvals SET binding=?", ("f"*64,))
        self.assertEqual(self.plan(auth), "real_approval_denied")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE version SET schema_version=1")
        with self.assertRaisesRegex(ApprovalError, "^authority_unavailable$"):
            self.real.upgrade()
        self.assertEqual(self.plan(auth), "real_approval_denied")

    def test_planning_has_no_budget_or_private_material_at_rest_in_evidence(self):
        auth = self.activate()
        result = self.real._plan(self.intent, self.raw, authorization=auth, bound=self.bound)
        evidence = reservation_evidence(result)
        self.assertEqual(evidence["budget_state"], "not_reserved")
        self.assertEqual(evidence["dispatch_state"], "not_executed")
        self.assertEqual(self.rows("SELECT * FROM usage"), [])
        for marker in (auth.split()[1], "private-prompt-sentinel", "model.example.invalid",
                       "secret:model-test", "test-chat", "1"*64, "2"*64):
            self.assertNotIn(marker.encode(), self.path.read_bytes())
            self.assertNotIn(marker, repr(result)+repr(evidence))


if __name__ == "__main__":
    unittest.main()
