"""Bounded exact scenario facts from real native HTTP/OTLP runs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.run_adapters import ADAPTERS
from tools import run_telemetry_lab as lab
from tools.mcp_lab_fixture import serving
from tools.test_telemetry_lab import MirrorHandler

NATIVE, GUIDED, MIRROR, FAILED, INTERRUPTED = (c * 32 for c in "abcde")


class TelemetryFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.output = cls.root / "lab-08"
        for ident, guided in ((NATIVE, False), (GUIDED, True)):
            with patch("builtins.input", return_value=""):
                code, _, _ = lab.run(output=cls.output, run_id=ident, guided=guided, print_results=False)
            if code != 0:
                raise AssertionError("Native fixture failed")
        received = []
        with serving(MirrorHandler, "mirror", received) as url:
            code, _, _ = lab.run(output=cls.output, run_id=MIRROR, collector_port=int(url.rsplit(":", 1)[1]), print_results=False)
        if code != 0 or len(received) != 50:
            raise AssertionError("Loopback mirror fixture failed")
        original = lab.t.Emitter.export

        def unexpected_drop(emitter, row):
            # Use the real emitter's drop behavior on a scenario that expects completeness.
            emitter.drop_name = "tool.execute"
            return original(emitter, row)

        with patch.object(lab.t.Emitter, "export", unexpected_drop):
            code, _, _ = lab.run(output=cls.output, run_id=FAILED, print_results=False)
        if code != 1:
            raise AssertionError("Unexpected real telemetry drop must fail")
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

    def url(self, case, ident=NATIVE):
        return f"/api/v1/evidence/multi-lab/lab-08/{ident}/scenario-facts/{case}"

    def get(self, case, ident=NATIVE):
        result = self.client.get(self.url(case, ident))
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.headers["cache-control"], "no-store")
        return result.json()

    def test_exact_all_cases_modes_and_delivery(self):
        files = {p: p.read_bytes() for p in self.root.rglob("*.json")}
        for ident, mode, guided in ((NATIVE, "native", False), (GUIDED, "native", True),
                                    (MIRROR, "native_with_collector_mirror", False)):
            detail = self.client.get(f"/api/v1/evidence/multi-lab/lab-08/{ident}").json()["evidence"]
            trace_url = f"/api/v1/telemetry/lab-08/runs/{ident}"
            audit = self.client.get(trace_url)
            self.assertEqual(audit.status_code, 200)
            self.assertEqual((audit.json()["mode"], audit.json()["guided"]), (mode, guided))
            self.assertEqual(self.client.get(trace_url + "/export").json(), audit.json())
            total = 0
            for case, assertion in zip(lab.CASES, detail["scenarios"]):
                result = self.get(case.id, ident)
                self.assertEqual(result["assertion"], assertion)
                self.assertEqual((result["run_id"], result["manifest_sha256"], result["run_finished_at"], result["recorded_mode"], result["guided"]),
                                 (ident, detail["manifest_sha256"], detail["finished_at"], mode, guided))
                obs = result["observation"]
                self.assertEqual(obs["actual_decision"], case.decision)
                self.assertEqual(obs["state"], lab.expected_state(case))
                self.assertEqual(obs["expected_state"], obs["state"])
                self.assertEqual(obs["expected_spans"], len(lab.expected_graph(case)))
                self.assertEqual(obs["received_spans"], obs["expected_spans"] - int(case.missing is not None))
                self.assertEqual(obs["trace_check"]["missing"], [case.missing] if case.missing else [])
                self.assertEqual(obs["trace_verified"], True)
                self.assertEqual(obs["receiver_rejections"], int(case.exporter_fault == "failed"))
                self.assertEqual(obs["export_stats"]["mirror_accepted"], obs["received_spans"] if ident == MIRROR else 0)
                total += obs["received_spans"]
                for key in ("trace_id", "span_id", "spans", "attributes", "events", "project", "ar.subject"):
                    self.assertNotIn('"'+key+'"', json.dumps(result))
            self.assertEqual(total, 50)
        self.assertEqual(files, {p: p.read_bytes() for p in self.root.rglob("*.json")})

    def test_unexpected_drop_preserves_successful_effect_but_fails_trace(self):
        result = self.get("approved-read", FAILED)
        self.assertEqual((result["assertion"]["actual"], result["assertion"]["outcome"]), (200, "fail"))
        obs = result["observation"]
        self.assertTrue(obs["response_verified"] and obs["effects_verified"])
        self.assertFalse(obs["trace_verified"])
        self.assertEqual(obs["state"]["reads"], 1)
        self.assertEqual(obs["received_spans"], 6)
        self.assertEqual(obs["trace_check"]["missing"], ["tool.execute"])
        self.assertIsNone(self.get("missing-approval", FAILED)["observation"])
        self.assertIsNone(self.get("approved-read", INTERRUPTED)["observation"])

    def test_pending_missing_and_tampered_pairs_fail_closed(self):
        url = self.url("approved-read")
        self.assertEqual(self.client.get(url, headers={"Origin": "https://untrusted.example"}).status_code, 403)
        self.assertEqual(self.client.get(self.url("unknown")).status_code, 404)
        self.manager.marker.write_text(json.dumps({"project": ADAPTERS["lab-08"].project_prefix+NATIVE, "run_id": NATIVE}))
        try:
            self.assertEqual(self.client.get(url).status_code, 409)
        finally:
            self.manager.marker.unlink()
        path = self.output / "observations" / (NATIVE + ".json")
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        report = json.loads(original)
        report["observations"][0]["spans"].pop()
        path.write_text(json.dumps(report))
        self.assertEqual(self.client.get(url).status_code, 422)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code, 422)
