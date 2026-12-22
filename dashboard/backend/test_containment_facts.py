"""Exact bounded scenario facts over native sequential containment evidence."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.run_adapters import ADAPTERS
from tools import run_containment_lab as lab

AUTO, GUIDED, FAILED, INTERRUPTED = (c * 32 for c in "abcd")


class ContainmentFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.output = cls.root / "lab-09"
        for ident, guided in ((AUTO, False), (GUIDED, True)):
            with patch("builtins.input", return_value=""):
                code, _, _ = lab.run(output=cls.output, run_id=ident, guided=guided, print_results=False)
            if code != 0:
                raise AssertionError("Real containment fixture failed")
        original = lab.f.Reporter.emit

        def drop_suspended(reporter, trace, status, decision, revision):
            if decision == "suspended" and reporter.source == "gateway-a":
                return
            return original(reporter, trace, status, decision, revision)

        with patch.object(lab.f.Reporter, "emit", drop_suspended):
            code, _, _ = lab.run(output=cls.output, run_id=FAILED, print_results=False)
        if code != 1:
            raise AssertionError("Missing actual audit event must fail independently")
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
        return f"/api/v1/evidence/multi-lab/lab-09/{ident}/scenario-facts/{case}"

    def get(self, case, ident=AUTO):
        result = self.client.get(self.url(case, ident))
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.headers["cache-control"], "no-store")
        return result.json()

    def test_all_exact_modes_states_audits_and_bounds(self):
        saved = {p:p.read_bytes() for p in self.root.rglob("*.json")}
        for ident, mode in ((AUTO, "automated"), (GUIDED, "guided")):
            detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-09/{ident}").json()["evidence"]
            previous = None
            timing = []
            for case, assertion in zip(lab.CASES, detail["scenarios"]):
                result = self.get(case.id, ident)
                self.assertEqual(result["assertion"], assertion)
                self.assertEqual((result["run_id"], result["manifest_sha256"], result["run_finished_at"], result["recorded_mode"], result["guided"]),
                    (ident, detail["manifest_sha256"], detail["finished_at"], mode, mode=="guided"))
                obs = result["observation"]
                self.assertEqual(obs["actual_decision"], case.decision)
                self.assertEqual(obs["after"], lab.expected_state(case))
                self.assertEqual(obs["before"], previous)
                previous = obs["after"]
                self.assertTrue(all(obs[key] for key in ("response_verified","state_verified","audit_verified","transition_verified")))
                self.assertEqual([(e["source"],e["status"],e["decision"]) for e in obs["received_events"]], lab.expected_events(case))
                self.assertTrue(all(e["correlated"] and e["within_operation"] for e in obs["received_events"]))
                if case.id in ("suspend","revoke"):
                    self.assertEqual(len(obs["propagation"]),2)
                    timing.extend(obs["propagation"])
                elif case.id.startswith(("suspended-","revoked-")):
                    self.assertEqual(len(obs["propagation"]),1)
                    self.assertIn(obs["propagation"][0],timing)
                else:
                    self.assertEqual(obs["propagation"],[])
                for key in ("trace_id","received_ns","started_ns","finished_ns","transition_ns","credential","project"):
                    self.assertNotIn('"'+key+'"',json.dumps(result))
            self.assertEqual(len(timing),4)
            self.assertTrue(all(x["commit_to_denial_ns"]>=x["ack_to_denial_ns"]>=x["ack_to_probe_start_ns"]>=0 for x in timing))
        self.assertEqual(saved,{p:p.read_bytes() for p in self.root.rglob("*.json")})

    def test_actual_audit_loss_preserves_denial_and_effects(self):
        result = self.get("suspended-a", FAILED)
        self.assertEqual((result["assertion"]["actual"],result["assertion"]["outcome"]),(403,"fail"))
        obs = result["observation"]
        self.assertTrue(obs["response_verified"] and obs["state_verified"])
        self.assertFalse(obs["audit_verified"])
        self.assertEqual(obs["after"]["reads"],2)
        self.assertEqual(len(obs["expected_events"]),2)
        self.assertEqual(len(obs["received_events"]),1)
        self.assertEqual(obs["propagation"],[])
        self.assertEqual(self.get("suspend",FAILED)["observation"]["propagation"],[])
        self.assertIsNone(self.get("suspended-b",FAILED)["observation"])
        self.assertIsNone(self.get("issue-original",INTERRUPTED)["observation"])

    def test_pending_missing_and_tampered_pairs_fail_closed(self):
        url = self.url("suspend")
        self.assertEqual(self.client.get(url,headers={"Origin":"https://untrusted.example"}).status_code,403)
        self.assertEqual(self.client.get(self.url("unknown")).status_code,404)
        self.manager.marker.write_text(json.dumps({"project":ADAPTERS["lab-09"].project_prefix+AUTO,"run_id":AUTO}))
        try:
            self.assertEqual(self.client.get(url).status_code,409)
        finally:
            self.manager.marker.unlink()
        path=self.output/"observations"/(AUTO+".json")
        original=path.read_bytes()
        self.addCleanup(path.write_bytes,original)
        report=json.loads(original)
        report["propagation"][0]["commit_to_denial_ns"]+=1
        path.write_text(json.dumps(report))
        self.assertEqual(self.client.get(url).status_code,422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code,422)
