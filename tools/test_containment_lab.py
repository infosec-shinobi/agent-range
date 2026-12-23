"""Native E06 regression checks; no Docker, model or real credential."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from tools import containment_lab_fixture as f, run_containment_lab as r
from tools import validate_lab09_atlas as atlas, validate_mitre_atlas as a
from tools.telemetry_wire import new_id, traceparent
from tools.fixture_test_support import unavailable_endpoint
from tools.mcp_lab_fixture import LocalHandler, serving


class ContainmentTests(unittest.TestCase):
    def test_native_run_and_report_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            code, result, report = r.run(output=output, print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(result["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 23)
            rows = {x["scenario"]: x for x in report["observations"]}
            for case in ("suspended-a", "suspended-b"):
                self.assertEqual(rows[case]["actual"], 403)
                self.assertEqual(rows[case]["state"]["reads"], 2)
            self.assertEqual(rows["still-valid"]["actual"], 200)
            self.assertEqual(rows["issuance-blocked"]["state"]["issued"], 1)
            self.assertEqual(rows["revoked-a"]["actual"], 401)
            self.assertEqual(rows["revoked-b"]["actual"], 401)
            self.assertEqual(rows["old-after-recovery"]["actual"], 401)
            self.assertEqual(rows["fresh-read"]["actual"], 200)
            self.assertEqual(rows["authority-outage"]["actual"], 503)
            self.assertEqual(rows["expired-credential"]["decision"], "expired")
            self.assertEqual(rows["expired-credential"]["state"]["reads"], 4)
            self.assertEqual(len(report["propagation"]), 4)
            self.assertTrue(all(x["commit_to_denial_ns"] >= x["ack_to_denial_ns"] >= x["ack_to_probe_start_ns"] >= 0 for x in report["propagation"]))
            self.assertEqual(r.read_saved_run(result["run_id"], output), (result, report))
            for word in ("Bearer", "Authorization", "http://", "fixture_token", "agent_key", "operator_key", "reviewer_key"):
                self.assertNotIn(word, json.dumps(report))
            for mutation in (
                lambda o: o["observations"][5]["state"].update(reads=3),
                lambda o: o["observations"][5]["events"].clear(),
                lambda o: o["observations"][5]["events"][0].update(trace_id=new_id(32)),
                lambda o: o["observations"][5]["events"][0].update(revision=0),
                lambda o: o["observations"][5]["events"][0].update(received_ns=0),
                lambda o: o["propagation"][0].update(commit_to_denial_ns=0),
                lambda o: o["observations"][0].update(credential="DO-NOT-STORE"),
                lambda o: o["observations"].pop(),
            ):
                changed = deepcopy(report)
                mutation(changed)
                with self.assertRaises(ValueError):
                    r.validate_observations(result, changed)
            with self.assertRaises(ValueError):
                r.read_saved_run("../bad", output)

    def test_non_operator_and_non_reviewer_cannot_change_lifecycle(self):
        with f.lab_services() as services, f.local_client() as client:
            authority, resource, audit, base, resource_url, gateways = services
            trace = new_id(32)
            _, _, token = r.issue(client, base, authority, trace, "normal")
            for path, key in (("/suspend", token), ("/revoke", authority.reviewer_key),
                              ("/approve-recovery", authority.operator_key), ("/recover", authority.agent_key),
                              ("/decide", token), ("/inspect", token)):
                status, _ = f.post(client, base, path, key, trace, {})
                self.assertEqual(status, 401)
            self.assertTrue(authority.active)
            self.assertEqual(authority.revision, 0)
            self.assertEqual(f.post(client, resource_url, "/read", token, trace, {"record_id": f.RECORD, "revision": 0})[0], 401)
            self.assertEqual(resource.reads, 0)

    def test_trace_id_is_not_authority_and_bad_origin_rejected(self):
        with f.lab_services() as services, f.local_client() as client:
            authority, resource, _, base, _, gateways = services
            headers = {"traceparent": traceparent((new_id(32), new_id(16)))}
            self.assertEqual(client.post(base+"/suspend", json={}, headers=headers).status_code, 401)
            headers["Authorization"] = "Bearer "+authority.operator_key
            headers["Origin"] = "http://example.invalid"
            self.assertEqual(client.post(base+"/suspend", json={}, headers=headers).status_code, 403)
            headers.pop("Origin")
            headers["traceparent"] = "not-a-trace"
            self.assertEqual(client.post(base+"/suspend", json={}, headers=headers).status_code, 400)
            self.assertTrue(authority.active)
            self.assertEqual(resource.reads, 0)

    def test_real_authority_transport_failure_denies(self):
        with f.lab_services() as services, f.local_client() as client:
            authority, resource, audit, base, resource_url, _ = services
            trace = new_id(32)
            _, _, token = r.issue(client, base, authority, trace, "normal")
            # A bound, non-listening endpoint cannot be reassigned to the
            # gateway while the real connection failure is exercised.
            with unavailable_endpoint() as closed:
                gateway = f.Gateway(authority.reporter, closed, resource_url, authority.gateway_key, resource.key)
                with serving(f.GatewayHandler, "state", gateway) as url:
                    self.assertNotEqual(url, closed)
                    status, body = f.post(client, url, "/read", token, trace, {"record_id": f.RECORD})
            self.assertEqual((status, body), (503, {"decision": "authority_unavailable", "revision": None}))
            self.assertEqual(resource.reads, 0)

    def test_stalled_authority_returns_real_503_before_outer_read_timeout(self):
        # Real authority socket accepts the request but never answers. Release
        # the handler after observing the gateway's own bounded read failure.
        received, release = threading.Event(), threading.Event()

        class SilentAuthority(LocalHandler):
            def do_POST(self):
                if self.body() is not None:
                    received.set()
                    release.wait(timeout=f.RUNNER_READ_TIMEOUT)

        with f.lab_services() as services, f.local_client() as client:
            authority, resource, audit, base, resource_url, _ = services
            trace = new_id(32)
            _, _, token = r.issue(client, base, authority, trace, "normal")
            with serving(SilentAuthority, "state", None) as silent:
                try:
                    gateway = f.Gateway(authority.reporter, silent, resource_url, authority.gateway_key, resource.key)
                    with serving(f.GatewayHandler, "state", gateway) as url:
                        self.assertEqual(f.post(client, url, "/read", token, trace, {"record_id": f.RECORD}),
                                         (503, {"decision": "authority_unavailable", "revision": None}))
                        self.assertTrue(received.is_set())
                        self.assertEqual(resource.reads, 0)
                finally:
                    release.set()

    def test_audit_loss_cannot_allow_suspended_agent(self):
        with f.lab_services() as services, f.local_client() as client:
            credentials = {}
            for case in r.CASES[:5]:
                self.assertEqual(r.exercise(case, services, client, credentials)["outcome"], "pass")
            with patch.object(f.Reporter, "emit", return_value=None):
                row = r.exercise(r.CASES[5], services, client, credentials)
            self.assertEqual(row["actual"], 403)
            self.assertEqual(row["state"]["reads"], 2)
            self.assertEqual(row["events"], [])
            self.assertEqual(row["outcome"], "fail")

    def test_guided_interrupt_keeps_incomplete_evidence(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", side_effect=EOFError):
            code, result, report = r.run(guided=True, output=Path(tmp), print_results=False)
            self.assertEqual(code, 2)
            self.assertEqual(result["cleanup"], "success")
            self.assertEqual(report["observations"], [])
            self.assertEqual(r.read_saved_run(result["run_id"], Path(tmp)), (result, report))

    def test_atlas_exact_pins_and_scope(self):
        trace = atlas.load()
        self.assertEqual(len(trace["scenario_links"]), 14)
        pack, review, _ = a.load()
        for change in (
            lambda x: x.update(status="accepted"),
            lambda x: x["scenario_links"][0].update(control_ids=["IR-02"]),
            lambda x: x["scenario_links"][0].update(technique_id="AML.T0103"),
            lambda x: x.update(manifest_sha256="0"*64),
            lambda x: x["scenario_links"][0].update(run_id=new_id(32)),
        ):
            changed = deepcopy(trace)
            change(changed)
            with self.assertRaises(ValueError):
                atlas.validate(changed, r.load_manifest(r.MANIFEST), r.MANIFEST.read_bytes(), pack, review)


if __name__ == "__main__":
    unittest.main()
