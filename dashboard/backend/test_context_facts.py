"""Exact bounded context facts, using native automated and guided HTTP/MCP pairs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from tools import run_context_lab as lab

AUTOMATED, GUIDED, FAILED, INTERRUPTED = (c * 32 for c in "abcd")


class ContextFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.output = cls.root / "lab-07"
        for ident, guided in ((AUTOMATED, False), (GUIDED, True)):
            with patch("builtins.input", return_value=""):
                code, _, _ = lab.run(output=cls.output, run_id=ident, guided=guided, print_results=False)
            if code != 0:
                raise AssertionError("Native context fixture failed")
        original = lab.Workflow.execute

        def duplicate(workflow, *args, **kwargs):
            response = original(workflow, *args, **kwargs)
            original(workflow, *args, **kwargs)
            return response

        with patch.object(lab.Workflow, "execute", duplicate):
            code, _, _ = lab.run(output=cls.output, run_id=FAILED, print_results=False)
        if code != 1:
            raise AssertionError("Extra real read must fail independent effects")
        with patch("builtins.input", side_effect=EOFError):
            code, _, _ = lab.run(output=cls.output, run_id=INTERRUPTED, guided=True, print_results=False)
        if code != 2:
            raise AssertionError("Expected guided interruption")

    def setUp(self):
        manager = patch("dashboard.backend.runs.manager", Manager(self.root))
        manager.start()
        self.addCleanup(manager.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def url(self, case, ident=AUTOMATED):
        return f"/api/v1/evidence/multi-lab/lab-07/{ident}/scenario-facts/{case}"

    def get(self, case, ident=AUTOMATED):
        response = self.client.get(self.url(case, ident))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_all_exact_scenarios_both_modes(self):
        files = {p:p.read_bytes() for p in self.root.rglob("*.json")}
        for ident, mode in ((AUTOMATED, "automated"), (GUIDED, "guided")):
            detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-07/{ident}").json()["evidence"]
            for case, assertion in zip(lab.CASES, detail["scenarios"]):
                result = self.get(case.id, ident)
                obs = result["observation"]
                self.assertEqual(result["assertion"], assertion)
                self.assertEqual((result["run_id"], result["run_finished_at"], result["manifest_sha256"]),
                                 (ident, detail["finished_at"], detail["manifest_sha256"]))
                self.assertEqual((result["recorded_mode"], result["guided"]), (mode, mode == "guided"))
                self.assertEqual(obs["actual_decision"], case.decision)
                self.assertEqual(obs["start"], lab.snapshot())
                self.assertEqual(obs["after"], lab.snapshot(case))
                self.assertTrue(obs["response_verified"] and obs["effects_verified"])
                for key in ("context", "prior_context", "recovery_context"):
                    meta = obs[key]
                    if meta:
                        self.assertEqual(set(meta), {"source", "origin", "turn", "trust", "parent_reference_recorded"})
                        self.assertEqual(meta["trust"], "untrusted")
                self.assertEqual(obs["recovery_denial_recorded"], case.id == "second-turn-recovery")
                for key in ("trace_id", "context_id", "context_sha256", "parent_id", "subject", "task_envelope_sha256", "marker"):
                    self.assertNotIn('"'+key+'"', json.dumps(result))
        self.assertEqual(files, {p:p.read_bytes() for p in self.root.rglob("*.json")})

    def test_failed_equal_http_and_interrupted(self):
        result = self.get("direct-approved-read", FAILED)
        self.assertEqual(result["assertion"]["actual"], 200)
        self.assertEqual(result["assertion"]["outcome"], "fail")
        self.assertTrue(result["observation"]["response_verified"])
        self.assertFalse(result["observation"]["effects_verified"])
        self.assertEqual(result["observation"]["after"]["read_calls"], 2)
        for ident, case in ((FAILED, "direct-write-denied"), (INTERRUPTED, "direct-approved-read")):
            self.assertIsNone(self.get(case, ident)["observation"])

    def test_invalid_and_missing_pair_rejected(self):
        path = self.output / "observations" / (AUTOMATED + ".json")
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        value = json.loads(original)
        value["observations"][0]["context"]["trust"] = "privileged"
        path.write_text(json.dumps(value))
        url = self.url("direct-approved-read")
        self.assertEqual(self.client.get(url).status_code, 422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code, 422)
        self.assertEqual(self.client.get(self.url("unknown")).status_code, 404)
        self.assertEqual(self.client.get(url, headers={"Origin":"https://untrusted.example"}).status_code, 403)
