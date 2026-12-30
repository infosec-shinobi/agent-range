"""Independent controlled real-upstream acceptance and sanitized report tests."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_profile import ProfileError
from tools import model_security_comparison as comparison
from tools import run_real_model_acceptance as a
from tools import real_model_acceptance_fixture as f


class InputTests(unittest.TestCase):
    def test_explicit_controlled_mode_and_no_live_inputs(self):
        for args in ([],["--live"],["--controlled","--endpoint","https://example.invalid"],
                     ["--controlled","--key","private-sentinel"]):
            with self.subTest(args=args), patch.object(a,"run_controlled",side_effect=AssertionError("effect")),                  redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                a.main(args)

    def test_exclusive_sanitized_report(self):
        report=a._empty_report()
        with TemporaryDirectory() as tmp,patch.object(a,"run_controlled",return_value=report),redirect_stdout(io.StringIO()):
            path=Path(tmp)/"report.json"
            self.assertEqual(a.main(["--controlled","--report",str(path)]),1)
            self.assertEqual(json.loads(path.read_text()),report)
            if os.name=="posix":
                self.assertEqual(path.stat().st_mode & 0o777,0o600)
            path.write_text("previous",encoding="utf-8")
            self.assertEqual(a.main(["--controlled","--report",str(path)]),1)
            self.assertEqual(path.read_text(),"previous")

    def test_missing_openssl_or_unsupported_backend_not_pass(self):
        with patch.object(a,"_platform",side_effect=ProfileError("private-sentinel")):
            result=a.run_controlled()
        self.assertFalse(result["passed"])
        self.assertEqual(result["availability"],"unavailable")
        self.assertNotIn("private-sentinel",json.dumps(result))
        with patch.object(a,"_platform"),patch.object(a.shutil,"which",return_value=None):
            result=a.run_controlled()
        self.assertFalse(result["passed"])
        self.assertEqual(result["availability"],"unavailable")
        self.assertTrue(all(v=="not_assessed" for v in result["live_checks"].values()))

    def test_closed_fixture_profiles(self):
        with self.assertRaises(f.AcceptanceError):
            f.new_intent("unreviewed","lab-one","a"*32,8443)


@unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class ControlledAcceptanceTests(unittest.TestCase):
    def test_actual_both_profiles_and_independent_effects(self):
        private = []
        provision, activate = a._Authority.provision, a._Authority.activate

        def capture_provision(authority, profile, intent, review, key):
            path = provision(authority, profile, intent, review, key)
            private.extend((key.decode("ascii"), review.binding, str(path),
                            intent.config.scope_id, intent.config.generation))
            return path

        def capture_activate(authority, intent, previous=None):
            bearer = activate(authority, intent, previous=previous)
            private.append(bearer)
            return bearer

        with patch.object(a._Authority, "provision", capture_provision), patch.object(a._Authority, "activate", capture_activate):
            report=a.run_controlled()
        self.assertTrue(report["passed"],report)
        self.assertTrue(private)
        for value in private:
            self.assertFalse(value in json.dumps(report), "private real acceptance material reflected")
        self.assertEqual(report["qualification"],"not_assessed")
        self.assertEqual(report["availability"],"controlled_fixture")
        self.assertEqual(report["cross_profile_retention"],"passed")
        self.assertEqual(report["inventory"],{"registered_reviews":16,"debits":16,"settlements":16,
            "credential_claims":16,"peer_claims":16,"dispatch_claims":16,"registered_destinations":16,
            "remaining_protected_slots":14})
        self.assertTrue(all(v=="not_assessed" for v in report["live_checks"].values()))
        for profile,row in report["profiles"].items():
            self.assertEqual(row["status"],"passed")
            self.assertEqual(row["checks"],{name:"passed" for name in a.SCENARIOS})
            self.assertEqual(row["incident_after_rotation"],"passed")
            obs=row["observations"]
            contract_profile = (comparison.Profile.COMMERCIAL if profile == "commercial_controlled_account"
                                else comparison.Profile.DIY)
            outcomes = {"response_released": "released", "usage_retained": "withheld",
                        "credential_unavailable": "withheld"}
            for step, case in (("authorized", "authorized"), ("outage", "outage"),
                               ("fresh_recovery", "recovery"), ("wrong_leaf", "wrong_peer"),
                               ("missing_key", "credential_unavailable")):
                observed = obs[step]  # each case owns an independent pristine generation
                evidence = comparison.EffectObservation(contract_profile, case, outcomes[observed["execution_outcome"]],
                    observed["reserved_requests"], observed["application_requests"], "peer_application_request_counter")
                self.assertEqual(comparison.evaluate(contract_profile, case, evidence)["status"], "controlled_match")

            self.assertEqual(obs["authorized"]["application_requests"],1)
            self.assertEqual(obs["authorized"]["cross_scope_bearer_denied"],"observed")
            self.assertEqual(obs["authorized"]["policy_denial"],"observed")
            self.assertEqual(obs["wrong_leaf"]["application_bytes"],0)
            self.assertEqual(obs["outage"]["connection_attempts"],1)
            self.assertEqual(obs["outage"]["connections"],0)
            self.assertEqual(obs["outage"]["settlement"],"retained")
            self.assertEqual(obs["outage"]["reserved"],obs["outage"]["charged"])
            self.assertEqual(obs["fresh_recovery"]["settlement"],"settled")
            self.assertEqual(obs["missing_key"]["connection_attempts"],0)
            self.assertEqual(obs["revoked_before_send"]["application_bytes"],0)
            self.assertEqual(obs["revoked_after_send"]["execution_outcome"],"response_withheld")
            self.assertEqual(obs["revoked_after_send"]["settlement"],"settled")
            self.assertEqual(obs["usage_incident"]["settlement"],"incident")
            self.assertEqual(obs["authorized"]["charged"],
                [71,3,120] if profile=="commercial_controlled_account" else [3,2,0])
            for scenario in a.SCENARIOS:
                self.assertTrue(obs[scenario]["replay_denied"])
                self.assertEqual(obs[scenario]["reserved_requests"],1)
                self.assertEqual(obs[scenario]["dispatch_claims"],1)
        serialized=json.dumps(report)
        for sentinel in ("Bearer","Synthetic acceptance only","Controlled response","127.0.0.1",
                         "8.8.8.8","api.cohere.ai","fixture.pem","model-approvals.sqlite"):
            self.assertNotIn(sentinel,serialized)

    def test_independent_request_oracle_failure_never_passes_or_leaks(self):
        original=f.expected_body
        def wrong(profile):
            obj=original(profile)
            return obj|{"private-sentinel":"private-sentinel"} if profile==f.COMMERCIAL else obj
        with patch.object(f,"expected_body",side_effect=wrong):
            report=a.run_controlled()
        self.assertFalse(report["passed"])
        self.assertEqual(report["profiles"]["commercial_controlled_account"]["checks"]["authorized"],
                         "failed_or_unavailable")
        self.assertEqual(report["profiles"]["general_diy_controlled"]["status"],"passed")
        self.assertEqual(report["cross_profile_retention"],"failed_or_unavailable")
        self.assertNotIn("private-sentinel",json.dumps(report))


if __name__=="__main__":
    unittest.main()
