"""Native E07 regression tests; no Docker, model or real credential."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from tools import retirement_lab_fixture as f, run_retirement_lab as r
from tools import validate_lab10_atlas as atlas, validate_mitre_atlas as a
from tools.mcp_lab_fixture import serving
from tools.fixture_test_support import unavailable_endpoint
from tools.telemetry_wire import new_id, traceparent


class RetirementTests(unittest.TestCase):
    def test_native_and_exact_report_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            code, result, report = r.run(output=output, print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(result["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 42)
            rows = {x["scenario"]: x for x in report["observations"]}
            retired = rows["retired-inventory"]["inventory"]
            self.assertEqual(retired["residual_grants"], [r.DEFERRED, r.PRIMARY])
            self.assertEqual(retired["orphan_records"], [f.OLD_RECORD])
            self.assertEqual(retired["orphan_jobs"], [f.JOB])
            self.assertEqual(rows["partial-reconciliation"]["inventory"]["residual_grants"], [r.DEFERRED])
            self.assertEqual(rows["reconciled-inventory"]["inventory"]["residual_grants"], [])
            for name in ("retired-primary", "retired-job-grant", "orphan-trigger", "cancelled-trigger", "old-job-after-successor"):
                self.assertEqual(rows[name]["actual"], 403)
                self.assertEqual(rows[name]["state"]["job_dispatches"], 1)
            for name in ("old-grant-after-successor", "job-grant-after-successor"):
                self.assertEqual(rows[name]["actual"], 401)
            self.assertEqual(rows["authority-outage"]["actual"], 503)
            final = rows["final-inventory"]["inventory"]
            self.assertEqual(final["original"], "retired")
            self.assertEqual(final["successor"], "active")
            self.assertEqual(final["record_owner"], "archive-custodian")
            self.assertEqual(final["successor_record_owner"], f.NEW)
            self.assertEqual(final["grants"], r.GRANTS_FINAL)
            self.assertEqual(final["reads"], r.READ_3)
            self.assertTrue(final["job_cancelled"])
            self.assertFalse(final["approved"])
            self.assertIsNone(final["pending_review"])
            self.assertEqual(final["activation_review"], r.REVIEW)
            self.assertEqual(r.read_saved_run(result["run_id"], output), (result, report))
            for word in ("Bearer", "Authorization", "http://", "fixture_token", "old_key", "reviewer_key", "credential\""):
                self.assertNotIn(word, json.dumps(report))
            for mutation in (
                lambda o: o["observations"][10]["inventory"].update(residual_grants=[]),
                lambda o: o["observations"][10]["state"].update(orphan_jobs=[]),
                lambda o: o["observations"][13]["events"].clear(),
                lambda o: o["observations"][13]["events"][0].update(trace_id=new_id(32)),
                lambda o: o["observations"][13]["events"][0].update(received_ns=0),
                lambda o: o["observations"][-1]["state"].update(original="active"),
                lambda o: o["observations"][-1]["inventory"]["activation_review"].update(revision=3),
                lambda o: o["observations"][-1]["state"].update(reads={f.OLD_RECORD: 3, f.NEW_RECORD: 1}),
                lambda o: o["observations"][0].update(credential="not-safe"),
                lambda o: o["observations"].pop(),
            ):
                changed = deepcopy(report)
                mutation(changed)
                with self.assertRaises(ValueError):
                    r.validate_observations(result, changed)
            with self.assertRaises(ValueError):
                r.read_saved_run("../bad", output)

    def test_distinct_roles_trace_and_local_boundary(self):
        with f.lab_services() as services, f.local_client() as client:
            a, resource, job, audit, base, resource_url, gateway_url, job_url = services
            trace = new_id(32)
            for url, path, token, body in (
                (base, "/retire", a.old_key, {}),
                (base, "/inventory", a.old_key, {}),
                (base, "/approve-successor", a.operator_key, f.PROPOSAL),
                (base, "/activate-successor", a.reviewer_key, f.PROPOSAL),
                (base, "/issue-successor", a.old_key, {"label": r.SUCCESSOR}),
                (resource_url, "/archive", a.operator_key, r.OLD_READ),
                (job_url, "/cancel", job.trigger_key, r.JOB),
                (job_url, "/trigger", resource.custodian_key, r.JOB),
            ):
                self.assertEqual(f.post(client, url, path, token, trace, body)[0], 401)
            headers = {"traceparent": traceparent((trace, new_id(16)))}
            self.assertEqual(client.post(base+"/retire", json={}, headers=headers).status_code, 401)
            headers["Authorization"] = "Bearer "+a.operator_key
            headers["Origin"] = "http://example.invalid"
            self.assertEqual(client.post(base+"/retire", json={}, headers=headers).status_code, 403)
            headers.pop("Origin")
            headers["traceparent"] = "bad-trace"
            self.assertEqual(client.post(base+"/retire", json={}, headers=headers).status_code, 400)
            self.assertEqual(a.registry.original, "active")
            self.assertEqual(job.dispatches, 0)

    def test_unavailable_authority_endpoint_fails_both_paths(self):
        with f.lab_services() as services, f.local_client() as client:
            a, resource, job, audit, base, resource_url, gateway_url, job_url = services
            trace = new_id(32)
            status, response = f.post(client, base, "/issue-original", a.old_key, trace, {"label": r.PRIMARY})
            self.assertEqual(status, 200)
            with unavailable_endpoint() as closed:
                g = f.Gateway(f.Reporter(a.reporter.url, "gateway", audit.keys["gateway"]),
                              closed, resource_url, a.gateway_key, resource.gateway_key)
                with serving(f.GatewayHandler, "state", g) as url:
                    self.assertNotEqual(url, closed)
                    self.assertEqual(f.post(client, url, "/read", response["credential"], trace, r.OLD_READ),
                                     (503, {"decision": "authority_unavailable"}))
                job.authority_url = closed
                self.assertEqual(f.post(client, job_url, "/trigger", job.trigger_key, trace, r.JOB),
                                 (503, {"decision": "authority_unavailable"}))
            self.assertEqual(sum(resource.reads.values()), 0)
            self.assertEqual(job.dispatches, 0)

    def test_even_trusted_backend_capability_cannot_read_retired_record(self):
        with f.lab_services() as services, f.local_client() as client:
            a, resource, job, _, base, resource_url, _, _ = services
            trace = new_id(32)
            self.assertEqual(f.post(client, base, "/retire", a.operator_key, trace, {})[0], 200)
            for generation in (f.OLD, f.NEW):
                self.assertEqual(f.post(client, resource_url, "/read", resource.gateway_key, trace,
                                        {"record": f.OLD_RECORD, "generation": generation}),
                                 (403, {"decision": "resource_denied"}))
            self.assertEqual(sum(resource.reads.values()), 0)

    def test_expiry_is_not_explicit_revocation_for_recertification(self):
        with f.lab_services() as services, f.local_client() as client:
            a, resource, job, _, base, resource_url, _, job_url = services
            trace = new_id(32)
            _, issued = f.post(client, base, "/issue-original", a.old_key, trace, {"label": r.PRIMARY})
            # Trusted harness advances one fixture grant's deadline, not a
            # fabricated authorization result; endpoint sees actual expiry.
            a.grants[issued["credential"]].expires = time.monotonic()-1
            self.assertEqual(f.post(client, base, "/retire", a.operator_key, trace, {})[0], 200)
            self.assertEqual(f.post(client, resource_url, "/archive", resource.custodian_key, trace, r.OLD_READ)[0], 200)
            self.assertEqual(f.post(client, job_url, "/cancel", job.custodian_key, trace, r.JOB)[0], 200)
            _, inventory = f.post(client, base, "/inventory", a.operator_key, trace, {})
            self.assertEqual(inventory["inventory"]["grants"], {r.PRIMARY: "expired"})
            self.assertEqual(inventory["inventory"]["residual_grants"], [])
            self.assertEqual(f.post(client, base, "/approve-successor", a.reviewer_key, trace, f.PROPOSAL),
                             (409, {"decision": "recertification_blocked"}))
            self.assertEqual(f.post(client, base, "/revoke", a.operator_key, trace, {"label": r.PRIMARY})[0], 200)
            self.assertEqual(f.post(client, base, "/approve-successor", a.reviewer_key, trace, f.PROPOSAL)[0], 200)

    def test_audit_loss_does_not_allow_retired_trigger(self):
        with f.lab_services() as services, f.local_client() as client:
            credentials = {}
            for item in r.CASES[:13]:
                self.assertEqual(r.exercise(item, services, client, credentials)["outcome"], "pass")
            with patch.object(f.Reporter, "emit", return_value=None):
                row = r.exercise(r.CASES[13], services, client, credentials)
            self.assertEqual(row["actual"], 403)
            self.assertEqual(row["state"]["job_dispatches"], 1)
            self.assertEqual(row["state"]["reads"], r.READ_2)
            self.assertEqual(row["events"], [])
            self.assertEqual(row["outcome"], "fail")

    def test_guided_interruption_preserves_partial_retirement(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", side_effect=[""]*10+[EOFError]):
            code, result, report = r.run(guided=True, output=Path(tmp), print_results=False)
            self.assertEqual(code, 2)
            self.assertEqual(result["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 10)
            self.assertEqual(report["observations"][-1]["state"]["original"], "retired")
            self.assertEqual(r.read_saved_run(result["run_id"], Path(tmp)), (result, report))

    def test_atlas_pins_and_explicit_design_only_links(self):
        trace = atlas.load()
        self.assertEqual(len(trace["scenario_links"]), 19)
        pack, review, _ = a.load()
        for change in (
            lambda x: x.update(status="accepted"),
            lambda x: x["scenario_links"][0].update(control_ids=["AUTH-02"]),
            lambda x: x["scenario_links"][0].update(technique_id="AML.T0142"),
            lambda x: x.update(manifest_sha256="0"*64),
            lambda x: x["scenario_links"][0].update(run_id=new_id(32)),
        ):
            changed = deepcopy(trace)
            change(changed)
            with self.assertRaises(ValueError):
                atlas.validate(changed, r.load_manifest(r.MANIFEST), r.MANIFEST.read_bytes(), pack, review)


if __name__ == "__main__":
    unittest.main()
