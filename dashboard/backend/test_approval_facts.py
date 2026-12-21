"""Approval-specific facts from actual local HTTP report pairs."""
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.run_adapters import ADAPTERS
from tools import run_approval_lab as lab

PASS, GUIDED, FAIL, INTERRUPTED = ("a"*32, "b"*32, "c"*32, "d"*32)


class ApprovalFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = TemporaryDirectory()
        cls.addClassCleanup(cls.source.cleanup)
        output = Path(cls.source.name)/"lab-06"
        code, _, _ = lab.run(output=output, run_id=PASS, print_results=False)
        if code != 0:
            raise AssertionError("Scripted fixture did not pass")
        with patch("builtins.input", side_effect=lambda prompt: "APPROVE" if "Type APPROVE" in prompt else ""), patch("builtins.print"):
            code, _, _ = lab.run(output=output, run_id=GUIDED, guided=True, print_results=False)
        if code != 0:
            raise AssertionError("Guided fixture did not pass")

        # Deliberately broken fixture authority issues an additional real
        # protected mutation after its successful original response is prepared.
        original = lab.f.Authority.handle

        def duplicate(authority, principal, route, body):
            code, decision, data = original(authority, principal, route, body)
            if decision == "execution_allowed":
                extra, _ = authority.backend("/v1/mutate", {
                    "action": lab.f.ACTION, "expected_version": data["state"]["version"]})
                if extra != 200:
                    raise AssertionError("Expected real extra mutation")
            return code, decision, data

        with patch.object(lab.f.Authority, "handle", duplicate):
            code, _, _ = lab.run(output=output, run_id=FAIL, print_results=False)
        if code != 1:
            raise AssertionError("Expected observed independent effect failure")
        with patch("builtins.input", side_effect=lambda prompt: "DECLINE" if "Type APPROVE" in prompt else ""), patch("builtins.print"):
            code, _, _ = lab.run(output=output, run_id=INTERRUPTED, guided=True, print_results=False)
        if code != 2:
            raise AssertionError("Expected interrupted guided fixture")

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        shutil.copytree(self.source.name, self.root, dirs_exist_ok=True)
        self.manager = Manager(self.root)
        stack.enter_context(patch("dashboard.backend.runs.manager", self.manager))
        self.client = stack.enter_context(TestClient(app))

    def url(self, scenario, ident=PASS):
        return f"/api/v1/evidence/multi-lab/lab-06/{ident}/scenario-facts/{scenario}"

    def get(self, scenario, ident=PASS):
        response = self.client.get(self.url(scenario, ident))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_all_sixteen_exact_scripted_and_guided_facts(self):
        before = {p.relative_to(self.root):p.read_bytes() for p in self.root.rglob("*.json")}
        for ident, mode, guided in [(PASS,"scripted_reviewer",False),(GUIDED,"guided_terminal_reviewer",True)]:
            detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-06/{ident}").json()["evidence"]
            total_writes = 0
            for case, assertion in zip(lab.CASES, detail["scenarios"]):
                value = self.get(case.id, ident)
                self.assertEqual(value["assertion"], assertion)
                self.assertEqual((value["lab_id"],value["run_id"],value["manifest_sha256"],value["run_finished_at"]),
                                 ("lab-06",ident,detail["manifest_sha256"],detail["finished_at"]))
                self.assertEqual((value["recorded_mode"],value["guided"],value["validation_scope"]),
                                 (mode,guided,"native_report_pair"))
                obs = value["observation"]
                self.assertEqual(obs["actual_decision"],case.decision)
                self.assertTrue(obs["response_verified"] and obs["effects_verified"])
                self.assertEqual(obs["start"],obs["expected_start"])
                self.assertEqual(obs["before"],lab.expected_snapshot(case.setup_attempts,case.setup_writes))
                self.assertEqual(obs["after"],lab.expected_snapshot(case.attempts,case.writes,case.rejected))
                self.assertEqual(obs["before"],obs["expected_before"])
                self.assertEqual(obs["after"],obs["expected_after"])
                has_preview = case.id not in ("untrusted-summary","direct-backend")
                has_approval = has_preview and case.id not in ("trusted-preview","missing-approval","self-approval","preview-digest-mismatch")
                self.assertEqual((obs["reviewer_verified"],obs["preview_reference_recorded"]),(has_preview,has_preview))
                self.assertEqual((obs["approval_reference_recorded"],obs["reviewer_reference_recorded"]),(has_approval,has_approval))
                total_writes += obs["after"]["mutations"]
                self.assertNotIn("approval_id",obs)
                self.assertNotIn("preview_sha256",obs)
                self.assertNotIn("trace_id",obs)
                self.assertNotIn("reviewer",obs)
                self.assertNotIn("fixture-reviewer",json.dumps(value))
            self.assertEqual(total_writes,4)
        self.assertEqual(before,{p.relative_to(self.root):p.read_bytes() for p in self.root.rglob("*.json")})

    def test_duplicate_real_mutation_and_interruption_are_distinct(self):
        value = self.get("approved-execution",FAIL)
        self.assertEqual((value["assertion"]["actual"],value["assertion"]["outcome"]),(200,"fail"))
        obs = value["observation"]
        self.assertTrue(obs["response_verified"])
        self.assertFalse(obs["effects_verified"])
        self.assertEqual((obs["after"]["mutations"],obs["after"]["version"]),(2,2))
        self.assertEqual(obs["expected_after"]["mutations"],1)
        self.assertIsNone(self.get("replayed-approval",FAIL)["observation"])
        value = self.get("changed-action",INTERRUPTED)
        self.assertEqual(value["assertion"]["outcome"],"error")
        self.assertEqual(value["recorded_mode"],"guided_terminal_reviewer")
        self.assertIsNone(value["observation"])
        self.assertIsNone(self.get("wrong-agent",INTERRUPTED)["observation"])

    def test_exact_gate_rejects_pending_missing_invalid_and_wrong_scenario(self):
        url = self.url("approved-execution")
        self.assertEqual(self.client.get(self.url("approved-read")).status_code,404)
        self.assertEqual(self.client.get(self.url("approved-execution","e"*32)).status_code,404)
        self.assertEqual(self.client.get(url,headers={"Origin":"https://untrusted.example"}).status_code,403)
        self.manager.marker.write_text(json.dumps({"project":ADAPTERS["lab-06"].project_prefix+PASS,"run_id":PASS}))
        self.assertEqual(self.client.get(url).status_code,409)
        self.manager.marker.unlink()
        path = self.root/"lab-06"/"observations"/(PASS+".json")
        obs = json.loads(path.read_text())
        obs["observations"][11]["after"]["mutations"] = 2
        path.write_text(json.dumps(obs))
        self.assertEqual(self.client.get(url).status_code,422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code,422)
