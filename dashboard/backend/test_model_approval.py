"""H04.2b1 actual local identity, lifecycle, policy and atomic budget effects."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalError, ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_gateway_contract import offline_default
from dashboard.backend.model_provider import FIXTURE_TEXT, FixtureError
from dashboard.backend.test_model_gateway_contract import GEN, config, parse
from dashboard.backend.test_model_provider import payload


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.path = self.directory / "model-approvals.sqlite"
        self.store = ApprovalStore.initialize(self.directory)
        self.config = parse(config())
        self.store.approve(self.config)
        self.token = self.store.issue(self.config, "agent-one")
        self.auth = "Bearer " + self.token
        self.ingress = AuthorizedSyntheticIngress(self.config, self.store)
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def activate(self, *, policy=True):
        self.store.transition(self.config, "agent-one", "draft", "active")
        if policy:
            self.store.policy(self.config, "agent-one", "chat", True)

    def call(self, raw=None, *, auth=None, ingress=None):
        return (ingress or self.ingress).invoke(payload() if raw is None else raw,
                                                authorization=self.auth if auth is None else auth)

    def usage(self, scope="lab-one", generation=GEN):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT requests,tokens FROM usage WHERE scope=? AND generation=? AND route='chat'",
                              (scope, generation)).fetchone()

    def denied(self, outcome, raw=None, **kwargs):
        before = self.usage(), self.ingress.request_count("chat")
        self.assertEqual(self.call(raw, **kwargs).outcome, outcome)
        self.assertEqual((self.usage(), self.ingress.request_count("chat")), before)

    def test_default_no_model_no_store_access(self):
        other = self.directory / "not-created"
        runner = AuthorizedSyntheticIngress(offline_default("lab-one", GEN), ApprovalStore(other))
        self.assertEqual(runner.invoke(payload(), authorization=self.auth).outcome, "model_disabled")
        self.assertFalse(other.exists())
        self.assertEqual(runner.request_count("chat"), 0)

    def test_actual_credential_lifecycle_and_policy_are_independent(self):
        self.denied("identity_or_scope_denied")
        self.activate(policy=False)
        self.denied("route_denied")
        self.store.policy(self.config, "agent-one", "chat", False)
        self.denied("route_denied")
        self.store.policy(self.config, "agent-one", "chat", True)
        result = self.call()
        self.assertEqual(result.outcome, "synthetic_response")
        self.assertEqual(result.response.text, FIXTURE_TEXT[:10])
        self.assertEqual(self.usage(), (1, 15))
        self.assertEqual(self.ingress.request_count("chat"), 1)
        self.store.policy(self.config, "agent-one", "chat", False)
        self.denied("route_denied")

    def test_missing_wrong_and_untrusted_identity_inputs(self):
        self.activate()
        self.assertEqual(self.ingress.invoke(payload(), authorization=None).outcome,
                         "identity_or_scope_denied")
        for auth in ("", "Bearer " + "x"*43, "bearer "+self.token,
                     self.auth+" ", "Bearer "+self.token+"x"):
            self.denied("identity_or_scope_denied", auth=auth)
        self.denied("invalid_request", payload(agent_id="agent-one"))
        self.denied("invalid_request", payload(scope_id="lab-one"))
        self.denied("invalid_request", payload(generation=GEN))
        self.denied("invalid_request", payload(policy=True))
        self.denied("invalid_request", payload(api_key="sentinel"))
        self.denied("route_denied", payload(route="other"))
        self.denied("call_limits_denied", payload(prompt="é"*51))

    def test_suspension_retirement_and_stale_transition_denied(self):
        self.activate()
        self.store.transition(self.config, "agent-one", "active", "suspended")
        self.denied("identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^lifecycle_denied$"):
            self.store.transition(self.config, "agent-one", "active", "retired")
        self.store.transition(self.config, "agent-one", "suspended", "active")
        self.assertEqual(self.call().outcome, "synthetic_response")
        self.store.transition(self.config, "agent-one", "active", "retired")
        self.denied("identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^lifecycle_denied$"):
            self.store.transition(self.config, "agent-one", "retired", "active")

    def test_expired_credential_denied_and_no_reissue_reset(self):
        self.activate()
        with patch("dashboard.backend.model_approval.time.time", return_value=10**12):
            self.denied("identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^identity_exists$"):
            self.store.issue(self.config, "agent-one")
        with self.assertRaisesRegex(ApprovalError, "^identity_denied$"):
            self.store.issue(self.config, "other")
        with self.assertRaisesRegex(ApprovalError, "^identity_denied$"):
            self.store.issue(self.config, "agent-one", ttl_seconds=3601)

    def test_persisted_budget_cannot_reopen_or_reprovision_to_reset(self):
        self.activate()
        for _ in range(3):
            self.assertEqual(self.call().outcome, "synthetic_response")
        reopened_store = ApprovalStore(self.directory)
        reopened = AuthorizedSyntheticIngress(self.config, reopened_store)
        self.denied("budget_denied", ingress=reopened)
        self.assertEqual(reopened.request_count("chat"), 0)
        self.assertEqual(self.usage(), (3, 45))
        with self.assertRaisesRegex(ApprovalError, "^authority_unavailable$"):
            ApprovalStore.initialize(self.directory)
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            reopened_store.approve(self.config, previous=GEN)
        self.assertEqual(self.usage(), (3, 45))

    def test_atomic_concurrent_reservation(self):
        self.activate()
        runners = [AuthorizedSyntheticIngress(self.config, ApprovalStore(self.directory))
                   for _ in range(12)]
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda r: self.call(ingress=r).outcome, runners))
        self.assertEqual(results.count("synthetic_response"), 3)
        self.assertTrue(set(results) <= {"synthetic_response", "budget_denied", "authority_unavailable"})
        self.assertEqual(sum(r.request_count("chat") for r in runners), 3)
        self.assertEqual(self.usage(), (3, 45))

    def test_token_budget_and_outage_charge_conservative_bound(self):
        raw = config()
        raw["scope_id"] = "lab-two"
        raw["routes"][0]["limits"].update(max_output_tokens=64, max_total_tokens=164)
        cfg = parse(raw)
        self.store.approve(cfg)
        token = self.store.issue(cfg, "agent-one")
        self.store.transition(cfg, "agent-one", "draft", "active")
        self.store.policy(cfg, "agent-one", "chat", True)
        runner = AuthorizedSyntheticIngress(cfg, self.store)
        with patch.object(runner._backend, "dispatch", side_effect=FixtureError("private-sentinel")):
            result = self.call(payload(prompt="a"*100,limit=64), auth="Bearer "+token, ingress=runner)
            self.assertEqual(result.outcome, "fixture_dispatch_denied")
            self.assertNotIn("private-sentinel", repr(result))
        self.assertEqual(self.usage("lab-two"), (1, 164))
        self.assertEqual(self.call(auth="Bearer "+token, ingress=runner).outcome, "budget_denied")
        self.assertEqual(runner.request_count("chat"), 0)

    def test_cross_scope_and_generation_rotation_revocation(self):
        self.activate()
        raw = config()
        raw["scope_id"] = "lab-two"
        second = parse(raw)
        self.store.approve(second)
        token = self.store.issue(second, "agent-one")
        self.store.transition(second, "agent-one", "draft", "active")
        self.store.policy(second, "agent-one", "chat", True)
        runner = AuthorizedSyntheticIngress(second, self.store)
        self.denied("identity_or_scope_denied", auth="Bearer "+token)
        self.assertEqual(self.call(ingress=runner).outcome, "identity_or_scope_denied")
        self.assertEqual(runner.request_count("chat"), 0)
        raw = config()
        raw["generation"] = "b"*32
        rotated = parse(raw)
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            self.store.approve(rotated, previous="c"*32)
        self.store.approve(rotated, previous=GEN)
        self.denied("generation_denied")
        rotated_runner = AuthorizedSyntheticIngress(rotated, self.store)
        self.assertEqual(self.call(ingress=rotated_runner).outcome, "identity_or_scope_denied")
        new_token = self.store.issue(rotated, "agent-one")
        self.store.transition(rotated, "agent-one", "draft", "active")
        self.store.policy(rotated, "agent-one", "chat", True)
        self.assertEqual(self.call(ingress=rotated_runner, auth="Bearer "+new_token).outcome,
                         "synthetic_response")
        self.assertEqual(self.usage(generation="b"*32), (1, 15))
        self.store.revoke(rotated)
        self.assertEqual(self.call(ingress=rotated_runner, auth="Bearer "+new_token).outcome,
                         "generation_denied")
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            self.store.approve(self.config)
        self.assertEqual(self.usage(), (0, 0))

    def test_config_binding_and_real_routes_denied(self):
        self.activate()
        raw = config()
        raw["routes"][0]["limits"]["max_requests"] = 4
        self.denied("generation_denied", ingress=AuthorizedSyntheticIngress(parse(raw), self.store))
        for cfg in (parse(config(upstream="commercial")), parse(config(gateway="bifrost"))):
            self.denied("fixture_config_denied", ingress=AuthorizedSyntheticIngress(cfg, self.store))
            with self.assertRaisesRegex(ApprovalError, "^fixture_config_denied$"):
                self.store.approve(cfg)
        with self.assertRaisesRegex(ApprovalError, "^route_denied$"):
            self.store.policy(self.config, "agent-one", "chat", 1)
        with self.assertRaisesRegex(ApprovalError, "^route_denied$"):
            self.store.policy(self.config, "agent-one", "other", True)

    def test_storage_failure_and_missing_database_fail_closed(self):
        self.activate()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertEqual(self.call().outcome, "authority_unavailable")
            self.assertEqual(self.ingress.request_count("chat"), 0)
            db.rollback()
        self.assertEqual(self.usage(), (0, 0))
        self.path.unlink()
        self.assertEqual(self.call().outcome, "authority_unavailable")
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b"not a database")
        self.assertEqual(self.call().outcome, "authority_unavailable")
        self.assertEqual(self.ingress.request_count("chat"), 0)

    def test_private_storage_permissions_and_example_generation(self):
        raw = config()
        raw["generation"] = "0"*32
        with self.assertRaisesRegex(ApprovalError, "^fixture_config_denied$"):
            self.store.approve(parse(raw))
        if os.name != "nt":
            self.activate()
            self.path.chmod(0o644)
            try:
                self.assertEqual(self.call().outcome, "authority_unavailable")
            finally:
                self.path.chmod(0o600)
            self.directory.chmod(0o755)
            try:
                self.assertEqual(self.call().outcome, "authority_unavailable")
            finally:
                self.directory.chmod(0o700)
            self.assertEqual(self.usage(), (0, 0))
            self.assertEqual(self.ingress.request_count("chat"), 0)

    def test_raw_credential_prompt_and_output_not_stored(self):
        self.activate()
        prompt = "private-prompt-marker"
        result = self.call(payload(prompt=prompt))
        self.assertEqual(result.outcome, "synthetic_response")
        for marker in (self.token, prompt, result.response.text):
            self.assertNotIn(marker.encode(), self.path.read_bytes())
            self.assertNotIn(marker, repr(result))
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT digest, lifecycle FROM identities").fetchone()
            self.assertEqual(len(row[0]), 64)
            self.assertEqual(row[1], "active")


if __name__ == "__main__":
    unittest.main()
