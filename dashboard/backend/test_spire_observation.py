"""Pinned SPIRE readiness response, scoped batch, and overlay regressions."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
import yaml

from dashboard.backend import observation_collector as collector
from dashboard.backend.service_observation import (
    FILENAME, ObservationError, ObservationReader, Sample, decode,
)
from dashboard.backend.test_observation_collector import reply

ROOT = Path(__file__).resolve().parents[2]


class SpireProbeTests(unittest.IsolatedAsyncioTestCase):
    async def run_reply(self, role, response):
        seen = []

        def handle(request):
            seen.append(request)
            return response

        probe = {"server": collector.probe_spire_server, "agent": collector.probe_spire_agent}[role]
        sample = await probe(transport=httpx.MockTransport(handle))
        self.assertEqual(len(seen), 1)
        self.assertEqual((seen[0].method, str(seen[0].url)),
                         ("GET", f"http://spire-{role}:8082/ready"))
        self.assertEqual(sample.service_id, f"spire-{role}")
        self.assertNotIn("authorization", seen[0].headers)
        self.assertNotIn("cookie", seen[0].headers)
        self.assertTrue(0 <= sample.duration_ms <= 3000)
        return sample

    async def test_native_role_markers_and_aggregate_status(self):
        for role, error in (("server", "get_bundle_err"), ("agent", "make_new_x509_err")):
            with self.subTest(role=role):
                healthy = await self.run_reply(role, reply(body=f'{{"{role}":{{}}}}'.encode()))
                self.assertEqual((healthy.state, healthy.reason, healthy.http_status),
                                 ("available", "expected_response", 200))
                for body in (f'{{"{role}":null}}', f'{{"{role}":{{"{error}":"private detail"}}}}'):
                    failed = await self.run_reply(role, reply(500, body.encode()))
                    self.assertEqual((failed.state, failed.reason, failed.http_status),
                                     ("unavailable", "not_ready", 500))
                    self.assertNotIn("private detail", str(failed.wire()))
        # A separate subsystem may fail while the server's own top-level check passes.
        failed = await self.run_reply("server", reply(500, b'{"server":{},"ca":{"detail":"opaque"}}'))
        self.assertEqual(failed.state, "unavailable")

    async def test_wrong_role_malformed_and_unknown(self):
        cases = (reply(body=b'{"agent":{}}'), reply(body=b'{}'),
                 reply(body=b'{"server":null}'), reply(body=b'{"server":{"get_bundle_err":"x"}}'),
                 reply(body=b'{"server":{},"agent":{}}'),
                 reply(500, b'{"server":{"wrong":"secret"}}'),
                 reply(body=b'{"server":{},"server":{}}'),
                 reply(body=b'{"server":{},"ca":NaN}'), reply(503, b'{"server":{}}'),
                 reply(302, headers={"Location": "http://other.invalid"}),
                 reply(200, b'{"server":{}}', {"Content-Encoding": "gzip"}),
                 reply(200, [b" "*4096]*17))
        for response in cases:
            with self.subTest(status=response.status_code):
                sample = await self.run_reply("server", response)
                self.assertEqual((sample.state, sample.reason), ("unknown", "invalid_response"))
        sample = await self.run_reply("agent", reply(body=b'{"server":{}}'))
        self.assertEqual(sample.state, "unknown")

    async def test_independent_real_loopback_http(self):
        # Actual loopback responses, not a live SPIRE process.
        async def handler(reader, writer):
            try:
                request = await reader.readuntil(b"\r\n\r\n")
                is_server = request.startswith(b"GET /server/ready ")
                body = b'{"server":{}}' if is_server else b'{"agent":null}'
                status = b"200 OK" if is_server else b"500 Internal Server Error"
                writer.write(b"HTTP/1.1 "+status+b"\r\nContent-Type: application/json\r\nContent-Length: "
                             +str(len(body)).encode()+b"\r\nConnection: close\r\n\r\n"+body)
                await writer.drain()
            finally:
                writer.close()
                await writer.wait_closed()
        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        async with server:
            base = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            with patch.object(collector, "SPIRE_SERVER_URL", base+"/server/ready"), \
                 patch.object(collector, "SPIRE_AGENT_URL", base+"/agent/ready"):
                a = await collector.probe_spire_server()
                b = await collector.probe_spire_agent()
        self.assertEqual((a.state, b.state), ("available", "unavailable"))


class SpireBatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_batch_atomic_and_scope_bound(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            env = {"EAS_OBSERVATION_SCOPE": "h023", "EAS_OBSERVATION_GENERATION": "b"*32,
                   "EAS_OBSERVATION_MODE": "new", "EAS_OBSERVATION_PROFILE": "opa-spire"}
            writer = collector.configured_writer(env, directory)
            reg = collector.identity_registration("h023", "b"*32)
            reader = ObservationReader(directory, reg)
            seen = []

            async def fake(service, state):
                seen.append(service)
                self.assertFalse((directory/FILENAME).exists())
                return Sample(service, datetime.now(timezone.utc), state,
                              "expected_response" if state == "available" else "not_ready",
                              1, 200 if state == "available" else 500)

            async def finish(delay):
                self.assertEqual(delay, 10)
                self.assertEqual(reader.refresh(), "accepted")
                raise asyncio.CancelledError

            with self.assertRaises(asyncio.CancelledError):
                await collector.collect(writer, probe=lambda: fake("opa", "available"),
                                        server_probe=lambda: fake("spire-server", "available"),
                                        agent_probe=lambda: fake("spire-agent", "unavailable"),
                                        sleep=finish, monotonic=lambda: 1)
            self.assertEqual(seen, ["opa", "spire-server", "spire-agent"])
            rows = {row["service_id"]: row for row in reader.observations()}
            self.assertEqual(rows["spire-agent"]["health"]["state"], "unavailable")
            self.assertEqual(rows["spire-server"]["health"]["state"], "available")
            self.assertEqual(rows["spire-agent"]["control_effectiveness"], "not_assessed")
            self.assertEqual(rows["spire-server"]["deployment"]["state"], "unknown")
            snapshot = decode((directory/FILENAME).read_bytes(), reg, collector.utc_now())
            self.assertEqual(snapshot.sequence, 1)
            env["EAS_OBSERVATION_MODE"] = "resume"
            env["EAS_OBSERVATION_PROFILE"] = "opa"
            with self.assertRaises(ObservationError):
                collector.configured_writer(env, directory)
            env["EAS_OBSERVATION_PROFILE"] = "http://other.invalid"
            with self.assertRaises(ObservationError):
                collector.configured_writer(env, directory)


class SpireOverlayTests(unittest.TestCase):
    def test_opt_in_config_and_no_socket_sharing(self):
        identity = yaml.safe_load((ROOT/"compose.identity.yaml").read_text(encoding="utf-8"))
        overlay = yaml.safe_load((ROOT/"compose.observation.identity.yaml").read_text(encoding="utf-8"))
        self.assertEqual(overlay["networks"], {"identity-observation": {"internal": True}})
        services = overlay["services"]
        self.assertEqual(set(services), {"spire-server", "spire-bootstrap", "spire-agent", "observation-collector"})
        for role in ("server", "agent"):
            self.assertEqual(services[f"spire-{role}"]["networks"], ["identity", "identity-observation"])
            self.assertNotIn("ports", services[f"spire-{role}"])
            self.assertNotIn("ports", identity["services"][f"spire-{role}"])
            baseline = (ROOT/f"infrastructure/spire/{role}.conf").read_text(encoding="utf-8")
            enabled = (ROOT/f"infrastructure/spire/{role}.observation.conf").read_text(encoding="utf-8")
            self.assertNotIn("health_checks", baseline)
            self.assertTrue(enabled.startswith(baseline))
            self.assertIn('listener_enabled = true', enabled)
            self.assertIn('bind_port = "8082"', enabled)
            self.assertIn('ready_path = "/ready"', enabled)
        self.assertEqual(identity["services"]["spire-bootstrap"]["network_mode"], "none")
        self.assertNotIn("networks", services["spire-bootstrap"])
        self.assertEqual(services["spire-bootstrap"]["volumes"],
                         ["./infrastructure/spire/agent.observation.conf:/opt/spire/bootstrap/agent.conf:ro"])
        self.assertEqual(services["spire-server"]["volumes"],
                         ["./infrastructure/spire/server.observation.conf:/etc/spire/server/server.conf:ro"])
        self.assertEqual(services["observation-collector"], {
            "networks": ["observation", "identity-observation"],
            "environment": {"EAS_OBSERVATION_PROFILE": "opa-spire"},
        })


if __name__ == "__main__":
    unittest.main()
