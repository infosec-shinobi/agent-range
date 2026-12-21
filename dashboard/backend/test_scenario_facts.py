"""Exact bounded MCP fact projection over real local request/response pairs."""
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
from tools import run_mcp_lab as lab

PASS = "a" * 32
ERROR = "b" * 32
INTERRUPTED = "c" * 32


class ScenarioFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = TemporaryDirectory()
        cls.addClassCleanup(cls.source.cleanup)
        output = Path(cls.source.name) / "lab-05"
        code, _, _ = lab.run(output=output, run_id=PASS, print_results=False)
        if code != 0:
            raise AssertionError("Real MCP fixture did not pass")
        # Execute an extra real request with the approved tool, keeping the
        # response identical. The native independent counter must catch it.
        original = lab.fixture.Gateway.invoke

        def duplicate(gateway, args):
            value = original(gateway, args)
            original(gateway, args)
            return value

        with patch.object(lab.fixture.Gateway, "invoke", duplicate):
            code, _, _ = lab.run(output=output, run_id=ERROR, print_results=False)
        if code != 2:
            raise AssertionError("Expected independent effect verification error")
        with patch("builtins.input", side_effect=EOFError):
            code, _, _ = lab.run(output=output, run_id=INTERRUPTED, print_results=False, guided=True)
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

    def url(self, scenario, ident=PASS, lab_id="lab-05"):
        return f"/api/v1/evidence/multi-lab/{lab_id}/{ident}/scenario-facts/{scenario}"

    def get(self, scenario, ident=PASS):
        response = self.client.get(self.url(scenario, ident))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_all_eleven_exact_real_facts_and_read_only_projection(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")}
        detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-05/{PASS}").json()["evidence"]
        for case, assertion in zip(lab.CASES, detail["scenarios"]):
            fact = self.get(case.scenario)
            self.assertEqual(fact["assertion"], assertion)
            self.assertEqual((fact["run_id"], fact["lab_id"], fact["manifest_sha256"], fact["run_finished_at"]),
                             (PASS, "lab-05", detail["manifest_sha256"], detail["finished_at"]))
            self.assertEqual(fact["validation_scope"], "native_report_pair")
            self.assertEqual(fact["recorded_mode"], "not_recorded")
            self.assertIsNone(fact["guided"])
            observations = fact["observation"]
            self.assertEqual(set(observations), {"expected_decision", "actual_decision", "response_verified",
                "effects_verified", "expected_counters", "actual_counters", "unregistered_endpoint_counters"})
            self.assertEqual(observations["actual_decision"], case.decision)
            self.assertEqual(observations["expected_counters"], dict(zip(lab.COUNTERS, case.deltas)))
            self.assertEqual(observations["actual_counters"], observations["expected_counters"])
            self.assertTrue(observations["response_verified"] and observations["effects_verified"])
            self.assertFalse(any(observations["unregistered_endpoint_counters"].values()))
            for key in ("trace_id", "policy_revision", "approved_descriptor_sha256", "project", "observations"):
                self.assertNotIn(key, json.dumps(fact))
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")})

    def test_equal_http_error_and_not_run_keep_observed_and_unavailable_distinct(self):
        value = self.get("approved-read", ERROR)
        assertion, obs = value["assertion"], value["observation"]
        self.assertEqual((assertion["outcome"], assertion["expected"], assertion["actual"]), ("error", 200, 200))
        self.assertEqual((obs["actual_counters"]["calls"], obs["actual_counters"]["reads"]), (2, 2))
        self.assertTrue(obs["response_verified"])
        self.assertFalse(obs["effects_verified"])
        for ident, scenario in [(ERROR, "restricted-record"), (INTERRUPTED, "approved-read")]:
            value = self.get(scenario, ident)
            self.assertEqual(value["assertion"]["outcome"], "not_run")
            self.assertIsNone(value["assertion"]["actual"])
            self.assertIsNone(value["observation"])

    def test_pending_missing_invalid_and_unsupported_never_return_facts(self):
        url = self.url("approved-read")
        for path, status in [(self.url("unknown"), 404), (self.url("approved-read", "d"*32), 404),
                             (self.url("approved-read", lab_id="lab-07"), 422)]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, status)
            self.assertNotIn("observation", response.json())
        self.assertEqual(self.client.get(url, headers={"Origin": "https://untrusted.example"}).status_code, 403)
        self.manager.marker.write_text(json.dumps({"project": ADAPTERS["lab-05"].project_prefix+PASS, "run_id": PASS}))
        self.assertEqual(self.client.get(url).status_code, 409)
        self.manager.marker.unlink()
        path = self.root / "lab-05" / "observations" / (PASS + ".json")
        value = json.loads(path.read_text())
        value["observations"][1]["actual_counters"]["calls"] = 2
        path.write_text(json.dumps(value))
        self.assertEqual(self.client.get(url).status_code, 422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code, 422)

    def test_unsafe_linked_and_oversized_reports_are_rejected(self):
        url = self.url("approved-read")
        path = self.root / "lab-05" / "observations" / (PASS + ".json")
        other = path.with_name("other.json")
        path.rename(other)
        try:
            path.hardlink_to(other)
        except OSError:
            self.skipTest("Hardlinks unavailable")
        self.assertEqual(self.client.get(url).status_code, 422)
        path.unlink()
        path.write_bytes(b"x" * 128001)
        self.assertEqual(self.client.get(url).status_code, 422)
