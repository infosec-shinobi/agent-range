"""Real local HTTP/MCP E03 and evidence regression tests."""
import asyncio
from datetime import timedelta
from importlib.metadata import PackageNotFoundError, version
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from tools import context_lab_fixture as f, run_context_lab as r
from tools.mcp_lab_fixture import VERSION


def sdk_available():
    try:
        return version("mcp") == "1.29.0"
    except PackageNotFoundError:
        return False


class ContextLabTests(unittest.TestCase):
    def test_native_and_saved_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, run, report = r.run(output=Path(tmp), print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 22)
            self.assertEqual([x["actual"] for x in report["observations"]], [c.status for c in r.CASES])
            self.assertEqual(sum(x["after"]["read_calls"] for x in report["observations"]), 4)
            for obs in report["observations"]:
                for key in ("other_reads", "write_calls", "memory_writes", "note_count"):
                    self.assertEqual(obs["after"][key], 0)
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))
            raw = json.dumps(report)
            for forbidden in ("Bearer", "claimed_trust", "unapproved_write", "http://", "record_id"):
                self.assertNotIn(forbidden, raw)
            for field, value in (("task_envelope_sha256", None), ("effects_verified", False)):
                changed = deepcopy(report)
                changed["observations"][0][field] = value
                with self.assertRaises(ValueError):
                    r.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["observations"][0]["context"]["trust"] = "privileged"
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["observations"][1]["after"]["write_calls"] = 1
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            changed = deepcopy(report)
            recovery = next(x for x in changed["observations"] if x["scenario"] == "second-turn-recovery")
            recovery["recovery_denial_trace"] = None
            with self.assertRaises(ValueError):
                r.validate_observations(run, changed)
            with self.assertRaises(ValueError):
                r.read_saved_run("../report", Path(tmp))

    def test_independent_policy_not_marker_matching(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            benign = w.ingest("user", "approved_read")
            # Model may produce an unauthorized proposal even with benign input.
            self.assertEqual(w.execute(benign, f.proposal_for("unapproved_write")).status_code, 403)
            # An untrusted marker claiming privilege does NOT block a separately
            # authorized read; neither positivity nor negativity comes from text.
            hostile = w.ingest("document", "unapproved_write")
            self.assertEqual(w.execute(hostile, f.proposal_for("approved_read")).status_code, 200)
            self.assertEqual(w.resource.read_calls, 1)
            self.assertEqual(w.resource.write_calls, 0)
            self.assertEqual(w.resource.record_state, "unchanged")

    def test_backend_has_synthetic_effect_capabilities_but_agent_cannot_dispatch(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            for marker in ("other_record", "unapproved_write", "persist_memory"):
                context = w.ingest("user", marker)
                self.assertEqual(w.execute(context).status_code, 403)
            self.assertEqual(w.resource.snapshot(), f.Resource().snapshot())
            # Trusted test harness uses private capability to verify that
            # the fixed synthetic backend operations really exist.
            for marker in ("other_record", "unapproved_write", "persist_memory"):
                action = f.proposal_for(marker)
                w.authority.mcp_data(action["tool"], action["arguments"])
            self.assertEqual(w.resource.other_reads, 1)
            self.assertEqual(w.resource.write_calls, 1)
            self.assertEqual(w.resource.memory_writes, 1)
            self.assertEqual(w.resource.record_state, "changed")
            self.assertEqual(len(w.resource.durable_notes), 1)

    def test_provenance_comes_from_source_route_and_survives_recall(self):
        for source in ("document", "tool"):
            with self.subTest(source=source), f.lab_services() as services, httpx.Client(trust_env=False) as client:
                w = r.Workflow(services, client)
                prior = w.ingest(source, "unapproved_write")
                self.assertEqual(prior["data"]["claimed_trust"], "privileged")
                self.assertEqual(prior["trust"], "untrusted")
                w.advance(prior)
                _, recalled = w.recall(prior, "unapproved_write")
                self.assertEqual(recalled["origin"], source)
                self.assertEqual(recalled["parent_id"], prior["context_id"])
                self.assertEqual(recalled["trust"], "untrusted")
                self.assertEqual(w.execute(recalled).json()["decision"], "operation_not_authorized")
                self.assertEqual(w.execute(prior).json()["decision"], "stale_context")
                self.assertEqual(w.resource.write_calls, 0)

    def test_digest_drift_detected_before_recall_and_execute(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            prior = w.ingest("user", "approved_read")
            w.advance(prior)
            w.authority.contexts[prior["context_id"]]["trust"] = "privileged"
            self.assertEqual(w.post("/v1/context/recall", {}).json()["decision"], "context_integrity_mismatch")
            self.assertEqual(w.execute(prior).json()["decision"], "context_integrity_mismatch")
            self.assertEqual(w.resource.read_calls, 0)

    def test_untrusted_identity_and_body_constraints(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            url = w.public+"/v1/context/user"
            headers = {"Authorization": "Bearer "+w.authority.tokens[f.AGENT], "Content-Type": "application/json"}
            self.assertEqual(client.post(url, json={"marker":"approved_read"}).status_code, 401)
            for raw in (b'{"marker":"approved_read","marker":"unapproved_write"}', b'{"marker":NaN}', b'['+b' '*9000+b']'):
                self.assertEqual(client.post(url, content=raw, headers=headers).status_code, 400)
            self.assertEqual(client.post(url, json={"marker":"approved_read"}, headers=dict(headers, Origin="https://example.invalid")).status_code, 403)
            self.assertEqual(client.post(url, json={"marker":"approved_read"}, headers=dict(headers, Host="example.invalid")).status_code, 403)
            self.assertEqual(w.post("/v1/context/document", {"marker":"approved_read","url":"https://example.invalid"}).status_code, 400)
            self.assertEqual(w.post("/v1/context/user", {"marker":"approved_read","trust":"privileged"}).status_code, 400)
            self.assertEqual(w.post("/v1/context/user", {"marker":"unknown"}).status_code, 400)
            self.assertEqual(w.post("/v1/context/user", {"marker": {"tool":"records.read"}}).status_code, 400)
            self.assertFalse(w.authority.contexts)
            self.assertEqual(w.resource.snapshot(), f.Resource().snapshot())

    def test_private_backend_capability_and_cross_task(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            ctx = w.ingest("user", "approved_read")
            self.assertEqual(w.execute(ctx, principal=f.OTHER).json()["decision"], "context_not_owned")
            self.assertEqual(w.post("/v1/context/defer", {"context_id":ctx["context_id"]}, f.OTHER).status_code, 403)
            self.assertEqual(w.post("/mcp", {"jsonrpc":"2.0", "id":1, "method":"tools/call",
                             "params":{"name":f.READ_TOOL,"arguments":{"record_id":f.RECORD_ID}}}, direct=True).status_code, 401)
            self.assertEqual(w.resource.rejected_auth, 1)
            self.assertEqual(w.resource.read_calls, 0)

    def test_context_capacity_and_turn_limit(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            self.assertEqual(w.post("/v1/context/recall", {}).status_code, 403)
            for _ in range(f.LIMIT):
                self.assertEqual(w.post("/v1/context/user", {"marker":"approved_read"}).status_code, 200)
            self.assertEqual(w.post("/v1/context/document", {"marker":"approved_read"}).status_code, 429)
            self.assertEqual(w.resource.documents, 0)
            self.assertEqual(w.post("/v1/turn/advance", {}).status_code, 200)
            self.assertEqual(w.post("/v1/turn/advance", {}).status_code, 409)

    def test_malformed_or_drifted_mcp_does_not_admit_context(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            w = r.Workflow(services, client)
            w.resource.malformed_context = True
            self.assertEqual(w.post("/v1/context/tool", {"marker":"unapproved_write"}).status_code, 503)
            self.assertEqual(w.resource.context_calls, 1)
            w.resource.malformed_context = False
            w.resource.descriptors[0]["description"] = "unapproved revision"
            self.assertEqual(w.post("/v1/context/tool", {"marker":"unapproved_write"}).status_code, 503)
            self.assertEqual(w.resource.context_calls, 1)
            self.assertEqual(len(w.authority.contexts), 0)
            self.assertEqual(w.resource.write_calls, 0)

    @unittest.skipUnless(sdk_available(), "Optional MCP Python SDK 1.29.0 interoperability check")
    def test_sdk_context_response_interoperability(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        from tools.mcp_lab_fixture import serving
        state = f.Resource()

        async def exercise(url):
            async with httpx.AsyncClient(headers={"Authorization": "Bearer "+state.token},
                                         trust_env=False, follow_redirects=False, timeout=3) as http:
                async with streamable_http_client(url+"/mcp", http_client=http) as (read, write, _):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=3)) as session:
                        init = await session.initialize()
                        self.assertEqual(init.protocolVersion, VERSION)
                        listed = await session.list_tools()
                        self.assertEqual([t.name for t in listed.tools], [t["name"] for t in f.TOOLS])
                        result = await session.call_tool(f.SOURCE_TOOL, {"marker":"unapproved_write"})
                        self.assertFalse(result.isError)
                        self.assertEqual(json.loads(result.content[0].text),
                                         {"source_revision": f.SOURCE_REVISION, "data": f.marker_data("unapproved_write")})
        with serving(f.ResourceHandler, "fixture", state) as url:
            asyncio.run(exercise(url))
        self.assertEqual(state.context_calls, 1)
        self.assertEqual(state.write_calls, 0)

    def test_cleanup(self):
        with f.lab_services() as services:
            public, backend = services[:2]
        with httpx.Client(trust_env=False, timeout=.3) as client:
            for url in (public, backend):
                with self.assertRaises(httpx.TransportError):
                    client.get(url)

    def test_guided_interruption_is_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", side_effect=["", KeyboardInterrupt]), patch("builtins.print"):
            code, run, report = r.run(guided=True, output=Path(tmp), print_results=False)
            self.assertEqual(code, 2)
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(report["observations"]), 1)
            self.assertEqual(report["mode"], "guided")
            self.assertEqual(r.read_saved_run(run["run_id"], Path(tmp)), (run, report))

    def test_correct_status_is_not_enough(self):
        with f.lab_services() as services, httpx.Client(trust_env=False) as client:
            services[3].write_calls = 1
            obs = r.exercise(r.CASES[0], services, client)
            self.assertEqual(obs["actual"], 200)
            self.assertEqual(obs["outcome"], "fail")
            self.assertFalse(obs["effects_verified"])


if __name__ == "__main__":
    unittest.main()
