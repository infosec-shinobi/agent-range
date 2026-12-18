"""Native HTTP assertions and approval/evidence regression checks for E02."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from tools import approval_lab_fixture as f, run_approval_lab as r


class ApprovalLabTests(unittest.TestCase):
    def test_full_native_run_and_saved_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, run, report = r.run(output=Path(tmp), print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 16)
            self.assertEqual([x["actual"] for x in report["observations"]], [c.status for c in r.CASES])
            self.assertEqual(sum(x["after"]["mutations"] for x in report["observations"]), 4)
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))
            serialized = json.dumps(report)
            self.assertNotIn("record_token", serialized)
            self.assertNotIn("Bearer", serialized)
            self.assertNotIn("http://", serialized)
            for field, value in (("approval_id", None), ("effects_verified", False), ("reviewer", None)):
                changed = deepcopy(report)
                changed["observations"][-1][field] = value
                with self.assertRaises(ValueError):
                    r.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["observations"][2]["after"]["mutations"] = 1
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            with self.assertRaises(ValueError):
                r.read_saved_run("../evidence", Path(tmp))

    def test_concurrent_execute_consumes_once(self):
        with f.lab_services() as services, httpx.Client(trust_env=False, timeout=5) as client:
            w = r.Workflow(services, client, False)
            w.preview()
            w.approval()
            def submit(_):
                with httpx.Client(trust_env=False, timeout=5) as other:
                    return other.post(w.public+"/v1/execute", json={"preview_id": w.preview_id,
                        "approval_id": w.approval_id, "action": f.ACTION},
                        headers={"Authorization": "Bearer "+w.authority.tokens[f.AGENT]})
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(submit, range(2)))
            self.assertEqual(sorted(x.status_code for x in responses), [200, 409])
            self.assertEqual({x.json()["decision"] for x in responses}, {"execution_allowed", "approval_consumed"})
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(1, 1))
            # A different reviewer request cannot resurrect the consumed proposal.
            response = w.post("/v1/approve", {"preview_id": w.preview_id, "preview_sha256": w.preview_sha}, f.REVIEWER)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["decision"], "approval_not_pending")

    def test_revoked_approval_cannot_be_regranted(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client, False)
            w.preview()
            w.approval()
            w.checked(w.post("/v1/revoke", {"preview_id": w.preview_id, "approval_id": w.approval_id}, f.REVIEWER),
                      "approval_revoked")
            self.assertEqual(w.post("/v1/approve", {"preview_id": w.preview_id, "preview_sha256": w.preview_sha}, f.REVIEWER).status_code, 409)
            self.assertEqual(w.execute().json()["decision"], "approval_revoked")
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))

    def test_unknown_capability_and_invalid_payloads(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client, False)
            headers = {"Authorization": "Bearer "+w.authority.tokens[f.AGENT], "Content-Type":"application/json"}
            url = w.public+"/v1/preview"
            self.assertEqual(client.post(url, json={"action":f.ACTION}).status_code, 401)
            for body in (b'{"action":{},"action":{}}', b'['+b' '*9000+b']', b'{"action":NaN}'):
                self.assertEqual(client.post(url, headers=headers, content=body).status_code, 400)
            self.assertEqual(client.post(url, headers=dict(headers, Origin="https://example.invalid"), json={"action":f.ACTION}).status_code, 403)
            self.assertEqual(client.post(url, headers=dict(headers, Host="example.invalid"), json={"action":f.ACTION}).status_code, 403)
            self.assertEqual(w.post("/v1/preview", {"action":dict(f.ACTION, record_id="demo-999")}).status_code, 400)
            self.assertEqual(w.post("/v1/preview", {"action":f.ACTION, "subject":f.REVIEWER}).status_code, 400)
            self.assertFalse(w.authority.proposals)
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))

    def test_wrong_approval_id_and_digest_cannot_commit(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client, False)
            w.preview()
            w.approval()
            approval = w.approval_id
            w.approval_id = "0"*32 if approval != "0"*32 else "1"*32
            self.assertEqual(w.execute().json()["decision"], "approval_required")
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))
            w.approval_id = approval
            self.assertEqual(w.execute().status_code, 200)

    def test_expiry_boundary_and_no_reapproval(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client, False)
            w.preview()
            w.approval()
            w.authority.clock_offset += f.TTL
            self.assertEqual(w.execute().json()["decision"], "approval_expired")
            self.assertEqual(w.post("/v1/approve", {"preview_id":w.preview_id, "preview_sha256":w.preview_sha}, f.REVIEWER).status_code, 409)
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))

    def test_guided_decline_leaves_pending_and_no_mutation(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client, True)
            w.preview()
            with patch("builtins.input", return_value="DECLINE"), patch("builtins.print"):
                with self.assertRaises(KeyboardInterrupt):
                    w.approval()
            self.assertIsNone(w.authority.proposals[w.preview_id].approval_id)
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))
        # Full runner aborts rather than invent approval or pass evidence.
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", side_effect=[""]*6+["DECLINE"]), patch("builtins.print"):
            code, run, report = r.run(guided=True, output=Path(tmp), print_results=False)
            self.assertEqual(code, 2)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(report["mode"], "guided_terminal_reviewer")
            self.assertEqual(len(report["observations"]), 5)
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))

    def test_cleanup_and_bounded_preview_store(self):
        with f.lab_services() as services, httpx.Client(trust_env=False, timeout=.3) as client:
            w = r.Workflow(services, client, False)
            for _ in range(f.MAX_PREVIEWS):
                self.assertEqual(w.post("/v1/preview", {"action": f.ACTION}).status_code, 200)
            self.assertEqual(w.post("/v1/preview", {"action":f.ACTION}).status_code, 429)
            self.assertEqual(w.record.snapshot(), r.expected_snapshot(0, 0))
            public, backend = w.public, w.backend
        with httpx.Client(trust_env=False, timeout=.3) as client:
            for url in (public, backend):
                with self.assertRaises(httpx.TransportError):
                    client.get(url)

    def test_status_only_is_insufficient(self):
        # Even with a matched status/decision, corrupt state invalidates a pass.
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            services[3].mutations = 1
            obs = r.exercise_case(r.CASES[0], services, client)
            self.assertEqual(obs["actual"], 200)
            self.assertEqual(obs["outcome"], "fail")
            self.assertFalse(obs["effects_verified"])


if __name__ == "__main__":
    unittest.main()
