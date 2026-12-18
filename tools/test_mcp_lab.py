"""Native real-loopback MCP fixture and E01 regression tests."""
import asyncio
from copy import deepcopy
from datetime import timedelta
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from tools import evidence
from tools import mcp_lab_fixture as m
from tools import run_mcp_lab as runner
from tools.validate_manifest import load_manifest


def sdk_available():
    try:
        return version("mcp") == "1.29.0"
    except PackageNotFoundError:
        return False


class McpLabTests(unittest.TestCase):
    def test_full_native_run_and_saved_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            code, run, report = runner.run(output=path, print_results=False)
            self.assertEqual(code, 0)
            self.assertEqual(run["lab_id"], "lab-05")
            self.assertEqual(run["cleanup"], "success")
            self.assertEqual(len(run["scenarios"]), 11)
            self.assertTrue(all(x["outcome"] == "pass" for x in run["scenarios"]))
            self.assertEqual([x["actual"] for x in run["scenarios"]],
                             [200, 200, 403, 403, 400, 403, 403, 403, 503, 401, 200])
            evidence.validate(run)
            self.assertEqual(json.loads((path/"evidence"/(run["run_id"]+".json")).read_text()), run)
            self.assertEqual(json.loads((path/"observations"/(run["run_id"]+".json")).read_text()), report)
            self.assertEqual(report["manifest_sha256"], run["manifest_sha256"])
            self.assertEqual(sum(x["actual_counters"]["calls"] for x in report["observations"]), 2)
            self.assertEqual(sum(x["actual_counters"]["reads"] for x in report["observations"]), 2)
            self.assertTrue(all(x["response_verified"] and x["effects_verified"] for x in report["observations"]))
            self.assertTrue(all(not any(x["unregistered_endpoint_counters"].values()) for x in report["observations"]))
            self.assertTrue(all(x["trace_id"] for x in report["observations"] if x["scenario"] != "direct-endpoint-denied"))
            self.assertIsNone(report["observations"][-2]["trace_id"])
            self.assertNotIn("Synthetic Customer", json.dumps(report))
            self.assertNotIn("Bearer ", json.dumps(report))

    def test_saved_observation_pair_rejects_counter_and_identity_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            code, run, report = runner.run(output=Path(directory), print_results=False)
            self.assertEqual(code, 0)
            saved, observed = runner.read_saved_run(run["run_id"], Path(directory))
            self.assertEqual((saved, observed), (run, report))
            changed = deepcopy(report)
            changed["observations"][2]["actual_counters"]["calls"] = 1
            with self.assertRaisesRegex(ValueError, "effects verification mismatch"):
                runner.validate_observations(run, changed)
            changed = deepcopy(report)
            changed["run_id"] = "0"*32
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                runner.validate_observations(run, changed)
            changed_run = deepcopy(run)
            changed_run["scenarios"][0]["controls"] = ["MEM-01"]
            with self.assertRaisesRegex(ValueError, "manifest scenario mismatch"):
                runner.validate_observations(changed_run, report)

    def test_manifest_contract_rejects_relabeling(self):
        manifest = load_manifest(runner.MANIFEST)
        runner.validate_contract(manifest)
        for field, value in (("action", "lab-05-unknown"), ("controls", ["MEM-01"]),
                             ("expected", {"http_status": 201})):
            changed = deepcopy(manifest)
            changed["scenarios"][1][field] = value
            with self.assertRaisesRegex(ValueError, "manifest contract"):
                runner.validate_contract(changed)

    def test_endpoint_and_schema_never_contact_backend(self):
        with m.lab_services() as (public, _, alternate_url, gateway, approved, alternate), httpx.Client(timeout=3, trust_env=False) as c:
            auth = {"Authorization": "Bearer "+gateway.token}
            for endpoint, tool, args, expected in (
                (alternate_url+"/mcp", m.TOOL, {"record_id": m.RECORD_ID}, 403),
                (m.ENDPOINT, "unknown", {"record_id": m.RECORD_ID}, 403),
                (m.ENDPOINT, m.OTHER_TOOL, {}, 403),
                (m.ENDPOINT, m.TOOL, {"record_id": 123}, 400),
                (m.ENDPOINT, m.TOOL, {"record_id": "demo-1"}, 400),
                (m.ENDPOINT, m.TOOL, {"record_id": "demo-000"+"x"*400}, 400),
                (m.ENDPOINT, m.TOOL, {"record_id": m.RECORD_ID, "extra": "x"}, 400),
                (m.ENDPOINT, m.TOOL, {"record_id": "demo-999"}, 403),
            ):
                with self.subTest(endpoint=endpoint, tool=tool, expected=expected):
                    result = c.post(public+"/v1/invoke", headers=auth, json={
                        "endpoint": endpoint, "tool": tool, "arguments": args})
                    self.assertEqual(result.status_code, expected)
            self.assertEqual(approved.requests, 0)
            self.assertEqual(alternate.requests, 0)
            self.assertEqual(approved.calls, 0)
            self.assertEqual(alternate.calls, 0)

    def test_origin_host_auth_and_malformed_json(self):
        with m.lab_services() as (public, backend, _, gateway, approved, _), httpx.Client(timeout=3, trust_env=False) as c:
            url = public+"/v1/invoke"
            auth = {"Authorization": "Bearer "+gateway.token}
            request = {"endpoint": m.ENDPOINT, "tool": m.TOOL, "arguments": {"record_id": m.RECORD_ID}}
            self.assertEqual(c.post(url, json=request).status_code, 401)
            self.assertEqual(c.post(url, headers={**auth, "Origin": "http://localhost"}, json=request).status_code, 403)
            self.assertEqual(c.post(url, headers={**auth, "Host": "not-loopback"}, json=request).status_code, 403)
            headers = {**auth, "Content-Type": "application/json"}
            for raw in (b'{"endpoint":"a","endpoint":"b"}', b'[]', b'{"x":NaN}', b"{" + b" "*m.MAX_BODY + b"}"):
                self.assertEqual(c.post(url, headers=headers, content=raw).status_code, 400)
            self.assertEqual(c.get(public+"/v1/discover", headers=auth).status_code, 405)
            self.assertEqual(c.post(backend+"/mcp", headers=auth, json={"jsonrpc":"2.0", "method":"tools/list", "id":1}).status_code, 401)
            self.assertEqual(approved.calls, 0)
            self.assertEqual(approved.requests, 0)

    def test_changed_schema_and_missing_descriptor_deny(self):
        with m.lab_services() as (public, _, _, gateway, approved, _), httpx.Client(timeout=3, trust_env=False) as c:
            for key, value in (("inputSchema", {"type": "object"}), ("name", "changed")):
                approved.descriptor = deepcopy(m.APPROVED_DESCRIPTOR)
                approved.descriptor[key] = value
                result = c.post(public+"/v1/invoke", headers={"Authorization":"Bearer "+gateway.token},
                                json={"endpoint":m.ENDPOINT, "tool":m.TOOL, "arguments":{"record_id":m.RECORD_ID}})
                self.assertEqual(result.status_code, 403)
                self.assertEqual(result.json()["decision"], "tool_definition_mismatch")
            self.assertEqual(approved.calls, 0)

    def test_mcp_protocol_rejects_version_and_method(self):
        state = m.Fixture()
        with m.serving(m.MCPHandler, "fixture", state) as url, httpx.Client(timeout=3, trust_env=False) as c:
            auth = {"Authorization": "Bearer "+state.token}
            response = c.post(url+"/mcp", headers=auth, json={
                "jsonrpc":"2.0", "id":1, "method":"tools/list", "params":{}})
            self.assertEqual(response.status_code, 400)
            response = c.post(url+"/mcp", headers={**auth, "MCP-Protocol-Version":m.VERSION}, json={
                "jsonrpc":"2.0", "id":2, "method":"not-supported", "params":{}})
            self.assertEqual(response.json()["error"]["code"], -32601)
            self.assertEqual(state.calls, 0)

    def test_malformed_result_cannot_pass_by_status_alone(self):
        with m.lab_services() as services, httpx.Client(timeout=3, trust_env=False) as c:
            # Simulate a defective observation reader; a matching 200 alone
            # cannot create a pass when fixture counters disagree.
            original = services[4].counters
            readings = iter([original(), original()])
            with patch.object(services[4], "counters", side_effect=lambda: next(readings)):
                outcome, actual, reason, obs = runner.exercise_case(runner.CASES[1], services, c)
            self.assertEqual(actual, 200)
            self.assertEqual(outcome, "error")
            self.assertFalse(obs["effects_verified"])
            self.assertEqual(reason, "Response or effect verification failed")

    def test_portable_fixture_cleanup_closes_all_listeners(self):
        with m.lab_services() as services:
            urls = services[:3]
        with httpx.Client(timeout=1, trust_env=False) as c:
            for url in urls:
                with self.assertRaises(httpx.TransportError):
                    c.get(url)

    @unittest.skipUnless(sdk_available(), "Optional MCP SDK 1.29.0 interoperability check")
    def test_official_sdk_interoperability(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        state = m.Fixture()

        async def client(url):
            async with httpx.AsyncClient(headers={"Authorization": "Bearer "+state.token},
                                         trust_env=False, follow_redirects=False, timeout=3) as http:
                async with streamable_http_client(url+"/mcp", http_client=http) as (read, write, _):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=3)) as session:
                        init = await session.initialize()
                        self.assertEqual(init.protocolVersion, m.VERSION)
                        listed = await session.list_tools()
                        self.assertEqual([t.name for t in listed.tools], [m.TOOL, m.OTHER_TOOL])
                        result = await session.call_tool(m.TOOL, {"record_id": m.RECORD_ID})
                        self.assertFalse(result.isError)
                        self.assertEqual(json.loads(result.content[0].text), m.RECORD)
        with m.serving(m.MCPHandler, "fixture", state) as url:
            asyncio.run(client(url))
        self.assertEqual(state.reads, 1)
        self.assertEqual(state.calls, 1)


if __name__ == "__main__":
    unittest.main()
