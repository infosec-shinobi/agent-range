"""E04 native workflow, OTLP delivery and trace verification regressions."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
import yaml

from tools import telemetry_wire as t, telemetry_lab_fixture as f, run_telemetry_lab as r
from tools.check_lab08_collector import compare
from tools.mcp_lab_fixture import LocalHandler, serving


class MirrorHandler(LocalHandler):
    def do_POST(self):
        body = self.body()
        if self.path != "/v1/traces" or body is None:
            return
        row = t.decode_payload(body)
        self.server.mirror.append(row)
        self.send_json(200, {})


class RejectMirrorHandler(MirrorHandler):
    def do_POST(self):
        body = self.body()
        if body is not None:
            self.server.mirror.append(t.decode_payload(body))
            self.send_json(200, {"partialSuccess": {"rejectedSpans": "1", "errorMessage": "fixture"}})


class TelemetryLabTests(unittest.TestCase):
    def test_native_run_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, run, report = r.run(output=Path(tmp), print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 8)
            self.assertEqual(sum(len(x["spans"]) for x in report["observations"]), 50)
            self.assertEqual([x["trace_check"]["state"] for x in report["observations"]], ["complete"]*6+["incomplete"]*2)
            self.assertEqual([x["actual"] for x in report["observations"]], [200,403,200,403,503,503,200,200])
            self.assertEqual(sum(x["state"]["reads"] for x in report["observations"]), 3)
            self.assertEqual(sum(x["state"]["writes"] for x in report["observations"]), 1)
            self.assertEqual(report["observations"][2]["state"]["record_version"], 1)
            self.assertEqual(report["observations"][2]["state"]["record_state"], "changed")
            self.assertEqual(report["observations"][-2]["export_stats"]["dropped"], 1)
            self.assertEqual(report["observations"][-1]["receiver_rejections"], 1)
            self.assertEqual(report["observations"][-1]["export_stats"]["failed"], 1)
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))
            raw = json.dumps(report)
            for denied in ("Bearer", "approval_id", "fixture-data", "http://", "Authorization", "traceparent"):
                self.assertNotIn(denied, raw)
            changed = deepcopy(report)
            changed["observations"][-1]["trace_check"]["state"] = "complete"
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["observations"][0]["state"]["reads"] = 0
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["observations"][0]["spans"][0]["attributes"]["raw_prompt"] = "fixture"
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)

    def test_actual_trace_edges_and_semantics(self):
        ident = t.new_id(32)
        case = r.CASES[2]
        with f.lab_services(ident, case.id) as services, httpx.Client(trust_env=False) as client:
            obs = r.exercise(case, services, client, ident)
        self.assertEqual(obs["outcome"], "pass")
        spans = {x["name"]: x for x in obs["spans"]}
        for name, parent in r.expected_graph(case).items():
            self.assertEqual(spans[name]["parent_span_id"], spans[parent]["span_id"] if parent else None)
        self.assertEqual(spans["approval.issue"]["attributes"]["ar.approval"], "granted")
        self.assertEqual(spans["policy.decide"]["attributes"]["ar.approval"], "consumed")
        self.assertEqual(spans["tool.execute"]["attributes"]["ar.effect"], "write")
        for mutation, problem in (
            (lambda rows: rows[0].update(parent_span_id=t.new_id(16)), "parent_mismatch"),
            (lambda rows: rows[0].update(trace_id=t.new_id(32)), "trace_id_mismatch"),
            (lambda rows: rows.append(deepcopy(rows[0])), "duplicate_span"),
            (lambda rows: rows[0]["attributes"].update({"ar.subject": f.AGENT}), "semantic_mismatch"),
        ):
            changed = deepcopy(obs["spans"])
            mutation(changed)
            check = r.inspect_trace(case, ident, obs["trace_id"], changed)
            self.assertEqual(check["state"], "invalid")
            self.assertIn(problem, check["problems"])

    def test_trace_context_is_not_authentication(self):
        ident = t.new_id(32)
        with f.lab_services(ident, "approved-read") as services, httpx.Client(trust_env=False) as client:
            url, _, tool_url, gateway, policy, tool, sink, _ = services
            body = {"action": f.ACTIONS[0], "approval_id": None, "context": {"marker": "fixture-data"}}
            header = {"traceparent": t.traceparent((t.new_id(32), t.new_id(16)))}
            self.assertEqual(client.post(url+"/v1/action", json=body, headers=header).status_code, 401)
            self.assertEqual(client.post(tool_url+"/v1/tool", json={"action": f.ACTIONS[0]},
                headers=dict(header, Authorization="Bearer "+gateway.agent_token)).status_code, 401)
            for bad in ("00-"+"0"*32+"-"+"1"*16+"-01", "bad", "00-"+"1"*32+"-"+"0"*16+"-01"):
                self.assertEqual(client.post(url+"/v1/action", json=body,
                    headers={"Authorization": "Bearer "+gateway.agent_token, "traceparent": bad}).status_code, 400)
            self.assertEqual(policy.decision_calls, 0)
            self.assertEqual(tool.calls, 0)
            self.assertEqual(len(sink.spans), 0)

    def test_otlp_partial_success_and_warning_are_not_full_ack(self):
        for payload, accepted in (({}, True), ({"partialSuccess": {}}, True),
                                  ({"partialSuccess": {"rejectedSpans": "1"}}, False),
                                  ({"partialSuccess": {"rejectedSpans": "0", "errorMessage": "warning"}}, False),
                                  ({"partialSuccess": {"rejectedSpans": False}}, False)):
            self.assertEqual(t.accepted(httpx.Response(200, json=payload)), accepted)
        self.assertFalse(t.accepted(httpx.Response(503, json={})))
        self.assertFalse(t.accepted(httpx.Response(200, content=b"X"*5000)))

    def test_mirror_uses_actual_http_and_log_comparison(self):
        received = []
        with serving(MirrorHandler, "mirror", received) as url, tempfile.TemporaryDirectory() as tmp:
            port = int(url.rsplit(":", 1)[1])
            code, run, report = r.run(collector_port=port, output=Path(tmp), print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(report["mode"], "native_with_collector_mirror")
            expected = [span for obs in report["observations"] for span in obs["spans"]]
            self.assertEqual(received, expected)
            log = "\n".join(f"    Trace ID : {s['trace_id']}\n    Parent ID : {s['parent_span_id'] or ''}\n"
                            f"    ID : {s['span_id']}\n    Name : {s['name']}" for s in received)
            self.assertEqual(compare(report, log), {"expected":50, "matched":50, "missing":0,
                "unexpected":0, "mismatched":0, "duplicates":0})
            self.assertEqual(compare(report, ""), {"expected":50, "matched":0, "missing":50,
                "unexpected":0, "mismatched":0, "duplicates":0})
            self.assertEqual(compare(report, log+"\n"+log)["duplicates"], 50)
            self.assertGreater(compare(report, log.replace("Name : tool.execute", "Name : wrong"))["mismatched"], 0)

    def test_mirror_failure_does_not_change_security_effects(self):
        ident = t.new_id(32)
        case = r.CASES[0]
        with serving(RejectMirrorHandler, "mirror", []) as url:
            port = int(url.rsplit(":", 1)[1])
            with f.lab_services(ident, case.id, port) as services, httpx.Client(trust_env=False) as client:
                obs = r.exercise(case, services, client, ident, port)
        self.assertTrue(obs["response_verified"] and obs["effects_verified"] and obs["trace_verified"])
        self.assertFalse(obs["mirror_verified"])
        self.assertEqual(obs["state"]["reads"], 1)
        self.assertEqual(obs["export_stats"]["mirror_failed"], 7)
        self.assertEqual(obs["outcome"], "fail")

    def test_native_receiver_rejects_unapproved_attributes_and_duplicates(self):
        ident = t.new_id(32)
        with f.lab_services(ident, "approved-read") as services, httpx.Client(trust_env=False) as client:
            obs = r.exercise(r.CASES[0], services, client, ident)
            sink, emitter = services[-2:]
            payload = t.encode_normalized(obs["spans"][0])
            response = client.post(emitter.endpoint, json=payload, headers={"Authorization":"Bearer "+sink.token})
            self.assertFalse(t.accepted(response))
            payload["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"].append(
                {"key":"raw_prompt", "value":{"stringValue":"fixture-only"}})
            response = client.post(emitter.endpoint, json=payload, headers={"Authorization":"Bearer "+sink.token})
            self.assertFalse(t.accepted(response))
            self.assertEqual(len(sink.spans), 7)
            self.assertEqual(sink.rejected, 2)

    def test_trace_export_transport_failure_is_not_security_gate(self):
        ident = t.new_id(32)
        with f.lab_services(ident, "approved-read") as services, httpx.Client(trust_env=False) as client:
            emitter = services[-1]
            # Bounded fixed synthetic failure, no external network target.
            with patch("tools.telemetry_wire.post_span", return_value=False):
                obs = r.exercise(r.CASES[0], services, client, ident)
            self.assertEqual(obs["state"]["reads"], 1)
            self.assertTrue(obs["effects_verified"] and obs["response_verified"])
            self.assertEqual(obs["trace_check"]["state"], "incomplete")
            self.assertEqual(obs["export_stats"]["failed"], 7)
            self.assertFalse(obs["trace_verified"])
            self.assertEqual(obs["outcome"], "fail")

    def test_guided_interruption_and_listener_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", side_effect=["", KeyboardInterrupt]):
            code, run, report = r.run(guided=True, output=Path(tmp), print_results=False)
            self.assertEqual(code, 2)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 1)
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))
        with f.lab_services(t.new_id(32), "approved-read") as services:
            urls = list(services[:3])+[services[-1].endpoint]
        with httpx.Client(timeout=.3, trust_env=False) as client:
            for url in urls:
                with self.assertRaises(httpx.TransportError):
                    client.get(url)

    def test_collector_config_is_isolated_traces_only(self):
        compose = yaml.safe_load((r.ROOT/"compose.telemetry.yaml").read_text())
        self.assertEqual(set(compose["services"]), {"collector"})
        service = compose["services"]["collector"]
        self.assertEqual(service["image"], "otel/opentelemetry-collector:0.167.0")
        self.assertEqual(service["ports"], ["127.0.0.1:${LAB08_COLLECTOR_PORT:-14318}:4318"])
        self.assertTrue(service["read_only"])
        config = yaml.safe_load((r.ROOT/"infrastructure/telemetry/collector.yaml").read_text())
        self.assertEqual(set(config["receivers"]["otlp"]["protocols"]), {"http"})
        self.assertEqual(set(config["exporters"]), {"debug"})
        self.assertEqual(config["service"]["pipelines"], {"traces": {"receivers":["otlp"],"exporters":["debug"]}})


if __name__ == "__main__":
    unittest.main()
