"""Shared H04.5a contract: static coverage and fail-closed observations."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

from tools import model_security_comparison as c


class ComparisonTests(unittest.TestCase):
    def test_catalog_closed_no_effects_or_qualification(self):
        with patch("socket.socket", side_effect=AssertionError("network")), \
             patch("sqlite3.connect", side_effect=AssertionError("authority")):
            catalog = c.catalog()
        self.assertEqual(catalog["default"], "no_model")
        self.assertEqual(catalog["qualification"], "not_assessed")
        self.assertEqual(set(catalog["profiles"]), {p.value for p in c.Profile})
        for row in catalog["profiles"].values():
            self.assertEqual(set(row["assertions"]), set(catalog["assertions"]))
            self.assertLessEqual(set(row["assertions"].values()), {"not_assessed", "not_applicable"})

    def test_cli_static_only_and_no_live_flags(self):
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(c.main([]), 0)
        self.assertEqual(json.loads(stream.getvalue()), c.catalog())
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            c.main(["--live"])

    def test_provider_specific_measurement_limits(self):
        rows = c.catalog()["profiles"]
        self.assertEqual(rows[c.Profile.LITELLM.value]["attempt_source"], "none")
        self.assertEqual(rows[c.Profile.BIFROST.value]["attempt_source"], "upstream_http_attempt_counter")
        self.assertNotEqual(rows[c.Profile.COMMERCIAL.value]["meter"], rows[c.Profile.DIY.value]["meter"])
        self.assertNotEqual(rows[c.Profile.OFFLINE.value]["effect_source"], rows[c.Profile.LITELLM.value]["effect_source"])
        self.assertIn("windows_credential_acl_unavailable", rows[c.Profile.DIY.value]["gaps"])

    def test_same_common_counts_different_observation_sources(self):
        for profile in list(c.Profile)[1:]:
            source = c.catalog()["profiles"][profile.value]["effect_source"]
            for scenario, outcome, debit, effects in (
                ("authorized", "released", 1, 1), ("policy_denied", "denied", 0, 0),
                ("budget_denied", "denied", 0, 0)):
                with self.subTest(profile=profile, scenario=scenario):
                    result = c.evaluate(profile, scenario, c.EffectObservation(profile, scenario, outcome, debit, effects, source))
                    self.assertEqual(result["status"], "controlled_match")
                    self.assertEqual(result["qualification"], "not_assessed")

    def test_no_cross_source_inheritance(self):
        source = "upstream_successful_dispatch_counter"
        result = c.evaluate(c.Profile.DIY, "authorized", c.EffectObservation(c.Profile.DIY, "authorized", "released", 1, 1, source))
        self.assertEqual(result["status"], "invalid_observation")

    def test_profile_and_case_binding_even_with_same_counter_shape(self):
        observation = c.EffectObservation(c.Profile.LITELLM, "authorized", "released", 1, 1,
                                          "upstream_successful_dispatch_counter")
        self.assertEqual(c.evaluate(c.Profile.BIFROST, "authorized", observation)["status"], "invalid_observation")
        self.assertEqual(c.evaluate(c.Profile.LITELLM, "recovery", observation)["status"], "invalid_observation")

    def test_missing_is_not_zero_and_bad_counts_are_invalid(self):
        p = c.Profile.BIFROST
        source = "upstream_successful_dispatch_counter"
        self.assertEqual(c.evaluate(p, "policy_denied", None)["status"], "not_assessed")
        for n, status in ((None, "unavailable"), (False, "invalid_observation"),
                          (-1, "invalid_observation"), (2**63, "invalid_observation"),
                          (0.0, "invalid_observation"), (1, "controlled_mismatch")):
            with self.subTest(n=n):
                result = c.evaluate(p, "policy_denied", c.EffectObservation(p, "policy_denied", "denied", 0, n, source))
                self.assertEqual(result["status"], status)

    def test_outage_retains_debit_and_no_observed_effect(self):
        p = c.Profile.COMMERCIAL
        source = "peer_application_request_counter"
        for outcome, debit, effects, status in (("withheld", 1, 0, "controlled_match"),
                ("withheld", 0, 0, "controlled_mismatch"), ("withheld", 1, 1, "controlled_mismatch"),
                ("released", 1, 0, "controlled_mismatch")):
            result = c.evaluate(p, "outage", c.EffectObservation(p, "outage", outcome, debit, effects, source))
            self.assertEqual(result["status"], status)

    def test_no_transport_or_joined_claim_assessment_for_offline(self):
        for p, case in ((c.Profile.DISABLED, "authorized"), (c.Profile.OFFLINE, "outage"),
                        (c.Profile.LITELLM, "replay_denied"), (c.Profile.BIFROST, "wrong_peer")):
            self.assertEqual(c.evaluate(p, case, None)["status"], "not_applicable")
            observation = c.EffectObservation(p, case, "released", 1, 1, "none")
            self.assertEqual(c.evaluate(p, case, observation)["status"], "invalid_observation")

    def test_fixed_diagnostics_and_redaction(self):
        sentinel = "private-prompt-or-key"
        for p, scenario in ((sentinel, "authorized"), (c.Profile.DIY, sentinel)):
            with self.assertRaisesRegex(ValueError, "^invalid_comparison_case$"):
                c.evaluate(p, scenario, None)
        for obs in (c.EffectObservation(c.Profile.DIY, "authorized", sentinel, 1, 1, sentinel), {"secret": sentinel}):
            report = c.evaluate(c.Profile.DIY, "authorized", obs)
            self.assertEqual(report["status"], "invalid_observation")
            self.assertNotIn(sentinel, json.dumps(report))

    def test_catalog_is_fresh(self):
        first = c.catalog()
        first["profiles"]["general_diy_vllm"]["gaps"].clear()
        self.assertTrue(c.catalog()["profiles"]["general_diy_vllm"]["gaps"])

    def test_actual_offline_shared_assertions_with_independent_ledger(self):
        from contextlib import closing
        from pathlib import Path
        import sqlite3
        from tempfile import TemporaryDirectory

        from dashboard.backend.model_gateway_contract import RoutePolicyDecision, TrustedAgent
        from dashboard.backend.model_provider import SyntheticBudget, SyntheticModelRunner
        from dashboard.backend.test_model_gateway_contract import GEN, config, parse

        with TemporaryDirectory() as tmp, patch("socket.socket", side_effect=AssertionError("network")):
            path = Path(tmp) / "budget.sqlite"
            cfg = parse(config())
            SyntheticBudget.provision(path, cfg)
            runner = SyntheticModelRunner(cfg, path)
            agent = TrustedAgent("lab-one", GEN, "agent-one", True)
            foreign = TrustedAgent("other", GEN, "agent-one", True)
            decision = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True)
            denied = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", False)
            raw = b'{"route_id":"chat","prompt":"private-offline-prompt","max_output_tokens":10}'
            profile = c.Profile.OFFLINE

            def sample():
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    count = db.execute("SELECT requests FROM usage WHERE route='chat'").fetchone()[0]
                return count, runner.request_count("chat")

            for case, identity, policy in (("scope_denied", foreign, decision),
                                           ("policy_denied", agent, denied),
                                           ("authorized", agent, decision)):
                before = sample()
                response = runner.invoke(raw, agent=identity, decision=policy)
                after = sample()
                outcomes = {"synthetic_response": "released", "identity_or_scope_denied": "denied",
                            "route_denied": "denied"}
                evidence = c.EffectObservation(profile, case, outcomes[response.outcome],
                    after[0]-before[0], after[1]-before[1], "fixture_dispatch_counter")
                report = c.evaluate(profile, case, evidence)
                self.assertEqual(report["status"], "controlled_match")
                encoded = json.dumps(report)
                for value in (cfg.scope_id, cfg.generation, "agent-one", "private-offline-prompt", str(path)):
                    self.assertFalse(value in encoded)
                if response.response is not None:
                    self.assertFalse(response.response.text in encoded)

    def test_portable_projection_closed_for_every_profile(self):
        from dataclasses import replace
        import secrets

        private = "private-" + secrets.token_hex(16)
        for profile in c.Profile:
            source = c.catalog()["profiles"][profile.value]["effect_source"]
            sample = c.CounterSample(profile, private, secrets.token_hex(16), "private-route",
                                     secrets.token_hex(16), secrets.token_hex(16), source, 0, 0)
            after = replace(sample, debits=1, effects=1)
            report = c.compare_samples(profile, "authorized", "released", sample, after)
            public = {"schema_version", "profile", "scenario", "effect_source", "meter", "qualification", "status"}
            if profile is c.Profile.DISABLED:
                self.assertEqual(report["status"], "invalid_observation")
                self.assertEqual(c.evaluate(profile, "authorized", None)["status"], "not_applicable")
            else:
                self.assertEqual(report["status"], "controlled_match")
                public.add("observed")
                self.assertEqual(report["observed"], {"outcome": "released", "debit_delta": 1, "effect_delta": 1})
            self.assertEqual(set(report), public)
            for value in (sample.scope, sample.generation, sample.route, sample.epoch, sample.authority_epoch):
                self.assertFalse(value in json.dumps(report))
            for malformed in (replace(after, effect_source=private), replace(after, scope=private + "/key"),
                              replace(after, debits=private), replace(after, generation=private)):
                rejected = c.compare_samples(profile, "authorized", private, sample, malformed)
                self.assertEqual(rejected["status"], "invalid_observation")
                self.assertFalse(private in json.dumps(rejected))
                self.assertNotIn("observed", rejected)
            self.assertEqual(report["qualification"], "not_assessed")
