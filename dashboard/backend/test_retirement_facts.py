"""Exact bounded retirement facts over real sequential fixture pairs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.run_adapters import ADAPTERS
from dashboard.backend.scenario_facts import retirement_state
from tools import run_retirement_lab as lab

AUTO, GUIDED, BAD_INVENTORY, BAD_AUDIT, INTERRUPTED = (c * 32 for c in "abcde")


class RetirementFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.output = cls.root / "lab-10"
        for ident, guided in ((AUTO, False), (GUIDED, True)):
            with patch("builtins.input", return_value=""):
                code, result, _ = lab.run(output=cls.output, run_id=ident, guided=guided, print_results=False)
            if code != 0:
                failures = [(row["scenario"], row["outcome"], row["expected"], row["actual"])
                            for row in result["scenarios"] if row["outcome"] in ("fail", "error")]
                raise AssertionError(
                    f"Native retirement fixture failed: guided={guided}; exit={code}; "
                    f"cleanup={result['cleanup']}; assertions={failures[:1]}; "
                    f"reason={result['reason']}"
                )
        original = lab.f.done

        def hide_residual(handler, reporter, trace, status, decision, **extra):
            # Fault only the actual inventory HTTP response; independent fixture
            # state still includes the outstanding grants and orphan resources.
            if decision == "inventory" and extra["inventory"]["original"] == "retired":
                extra["inventory"]["residual_grants"] = []
            return original(handler, reporter, trace, status, decision, **extra)

        with patch.object(lab.f, "done", hide_residual):
            code, _, _ = lab.run(output=cls.output, run_id=BAD_INVENTORY, print_results=False)
        if code != 1:
            raise AssertionError("Incorrect actual inventory must fail")
        emit = lab.f.Reporter.emit

        def drop_retired(reporter, trace, status, decision):
            if reporter.source == "gateway" and decision == "retired":
                return
            return emit(reporter, trace, status, decision)

        with patch.object(lab.f.Reporter, "emit", drop_retired):
            code, _, _ = lab.run(output=cls.output, run_id=BAD_AUDIT, print_results=False)
        if code != 1:
            raise AssertionError("Missing actual audit event must fail")
        with patch("builtins.input", side_effect=EOFError):
            code, _, _ = lab.run(output=cls.output, run_id=INTERRUPTED, guided=True, print_results=False)
        if code != 2:
            raise AssertionError("Expected guided interruption")

    def setUp(self):
        self.manager = Manager(self.root)
        patcher = patch("dashboard.backend.runs.manager", self.manager)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def url(self, case, ident=AUTO):
        return f"/api/v1/evidence/multi-lab/lab-10/{ident}/scenario-facts/{case}"

    def get(self, case, ident=AUTO):
        result = self.client.get(self.url(case, ident))
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.headers["cache-control"], "no-store")
        return result.json()

    def test_all_exact_modes_states_inventory_and_audits(self):
        files = {p: p.read_bytes() for p in self.root.rglob("*.json")}
        for ident, mode in ((AUTO, "automated"), (GUIDED, "guided")):
            detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-10/{ident}").json()["evidence"]
            previous = None
            self.assertEqual(len(detail["scenarios"]), 42)
            for case, assertion in zip(lab.CASES, detail["scenarios"]):
                result = self.get(case.id, ident)
                self.assertEqual(result["assertion"], assertion)
                self.assertEqual((result["run_id"], result["manifest_sha256"], result["run_finished_at"], result["recorded_mode"], result["guided"]),
                    (ident, detail["manifest_sha256"], detail["finished_at"], mode, mode == "guided"))
                obs = result["observation"]
                self.assertEqual(obs["actual_decision"], case.decision)
                self.assertEqual(obs["after"], retirement_state(lab.EXPECTED[case.id]).model_dump())
                self.assertEqual(obs["before"], previous)
                previous = obs["after"]
                self.assertTrue(all(obs[k] for k in ("response_verified", "state_verified", "inventory_verified", "audit_verified")))
                self.assertEqual(obs["inventory"], obs["after"] if case.decision == "inventory" else None)
                self.assertEqual([(e["source"], e["status"], e["decision"]) for e in obs["received_events"]], lab.expected_events(case))
                self.assertTrue(all(e["correlated"] and e["within_operation"] for e in obs["received_events"]))
                for key in ("trace_id", "received_ns", "started_ns", "finished_ns", "credential", "proposal", "project", "record-v1", "generation-1"):
                    self.assertNotIn('"'+key+'"', json.dumps(result))
            self.assertEqual((previous["original"], previous["successor"], previous["original_reads"], previous["successor_reads"], previous["job_dispatches"]),
                             ("retired", "active", 2, 1, 1))
            self.assertEqual(previous["residual_grants"], [])
            self.assertEqual(previous["activation_review_revision"], 4)
        self.assertEqual(files, {p: p.read_bytes() for p in self.root.rglob("*.json")})

    def test_actual_inventory_and_audit_faults_preserve_independent_state(self):
        result = self.get("retired-inventory", BAD_INVENTORY)
        self.assertEqual((result["assertion"]["actual"], result["assertion"]["outcome"]), (200, "fail"))
        obs = result["observation"]
        self.assertFalse(obs["response_verified"] or obs["inventory_verified"])
        self.assertTrue(obs["state_verified"] and obs["audit_verified"])
        self.assertEqual(obs["inventory"]["residual_grants"], [])
        self.assertEqual(obs["after"]["residual_grants"], [lab.DEFERRED, lab.PRIMARY])
        self.assertIsNone(self.get("retired-primary", BAD_INVENTORY)["observation"])
        result = self.get("retired-primary", BAD_AUDIT)
        self.assertEqual((result["assertion"]["actual"], result["assertion"]["outcome"]), (403, "fail"))
        obs = result["observation"]
        self.assertTrue(obs["response_verified"] and obs["state_verified"])
        self.assertFalse(obs["audit_verified"])
        self.assertEqual(obs["after"]["original_reads"], 2)
        self.assertEqual(len(obs["received_events"]), 1)
        self.assertIsNone(self.get("retired-job-grant", BAD_AUDIT)["observation"])
        self.assertIsNone(self.get("issue-original", INTERRUPTED)["observation"])

    def test_pending_missing_and_tampered_pair_fail_closed(self):
        url = self.url("retired-inventory")
        self.assertEqual(self.client.get(url, headers={"Origin":"https://untrusted.example"}).status_code,403)
        self.assertEqual(self.client.get(self.url("unknown")).status_code,404)
        self.manager.marker.write_text(json.dumps({"project":ADAPTERS["lab-10"].project_prefix+AUTO,"run_id":AUTO}))
        try:
            self.assertEqual(self.client.get(url).status_code,409)
        finally:
            self.manager.marker.unlink()
        path = self.output / "observations" / (AUTO + ".json")
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        report = json.loads(original)
        report["observations"][10]["inventory"]["residual_grants"] = []
        path.write_text(json.dumps(report))
        self.assertEqual(self.client.get(url).status_code,422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code,422)
