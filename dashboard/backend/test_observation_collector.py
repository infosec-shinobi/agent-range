"""Actual HTTP over loopback plus offline collector security regressions."""
import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import httpx
import yaml

from dashboard.backend import observation_collector as collector
from dashboard.backend.service_observation import (
    FILENAME, ObservationError, ObservationReader, Sample, decode,
)

ROOT = Path(__file__).resolve().parents[2]
SCOPE = "h02-fixture"
GENERATION = "a" * 32


class Stream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk


def reply(status=200, body=b"{}", headers=None):
    base = {"Content-Type": "application/json"}
    base.update(headers or {})
    chunks = body if isinstance(body, list) else [body]
    return httpx.Response(status, headers=base, stream=Stream(chunks))


class ProbeTests(unittest.IsolatedAsyncioTestCase):
    async def run_reply(self, response):
        seen = []

        def handle(request):
            seen.append(request)
            return response

        sample = await collector.probe_opa(transport=httpx.MockTransport(handle))
        self.assertEqual(len(seen), 1)
        request = seen[0]
        self.assertEqual((request.method, str(request.url)), ("GET", "http://opa:8181/health"))
        self.assertEqual(request.headers["accept-encoding"], "identity")
        self.assertNotIn("authorization", request.headers)
        self.assertNotIn("cookie", request.headers)
        self.assertTrue(0 <= sample.duration_ms <= 3000)
        return sample

    async def test_exact_pinned_healthy_and_unhealthy_contract(self):
        result = await self.run_reply(reply(body=b" { }\n"))
        self.assertEqual((result.state, result.reason, result.http_status),
                         ("available", "expected_response", 200))
        for message in collector.OPA_FAILURES:
            result = await self.run_reply(reply(500, ('{"error":"'+message+'"}').encode()))
            self.assertEqual((result.state, result.reason, result.http_status),
                             ("unavailable", "not_ready", 500))

    async def test_mismatched_payload_and_status_unknown(self):
        for response in (reply(200, b'{"ok":true}'), reply(200, b"[]"),
                         reply(500, b'{"error":"arbitrary secret"}'),
                         reply(500, b'{"error":[]}'), reply(503),
                         reply(401), reply(999), reply(200, b"\xff"), reply(200, b"{"),
                         reply(200, b'{"x":1,"x":2}')):
            with self.subTest(status=response.status_code):
                sample = await self.run_reply(response)
                self.assertEqual((sample.state, sample.reason), ("unknown", "invalid_response"))
                self.assertNotIn("secret", str(sample.wire()))
                if response.status_code == 999:
                    self.assertIsNone(sample.http_status)

    async def test_redirect_never_followed(self):
        sample = await self.run_reply(reply(302, headers={"Location": "http://unexpected.invalid/"}))
        self.assertEqual((sample.state, sample.http_status), ("unknown", 302))

    async def test_media_type_encoding_and_size_bound(self):
        for response in (reply(headers={"Content-Type": "text/html"}),
                         reply(headers={"Content-Encoding": "gzip"}),
                         reply(body=[b" "*4096]*17)):
            result = await self.run_reply(response)
            self.assertEqual((result.state, result.reason), ("unknown", "invalid_response"))
        result = await self.run_reply(reply(body=b"{}"+b" "*(65536-2)))
        self.assertEqual(result.state, "available")

    async def test_real_socket_proxy_ignored_and_response(self):
        seen = []

        async def handler(reader, writer):
            try:
                seen.append(await reader.readuntil(b"\r\n\r\n"))
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
                await writer.drain()
            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        async with server:
            url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/health"
            with patch.object(collector, "OPA_URL", url), patch.dict(os.environ, {
                "HTTP_PROXY": "http://127.0.0.1:1", "ALL_PROXY": "http://127.0.0.1:1",
                "NO_PROXY": "",
            }):
                sample = await collector.probe_opa()
        self.assertEqual(sample.state, "available")
        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0].startswith(b"GET /health HTTP/1.1"))

    async def test_real_connection_failure(self):
        # Reserve the port without listening, rather than race a closed ephemeral port.
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{reserved.getsockname()[1]}/health"
            with patch.object(collector, "OPA_URL", url):
                sample = await collector.probe_opa()
        self.assertEqual((sample.state, sample.reason, sample.http_status),
                         ("unavailable", "connection_failed", None))

    async def test_real_drip_obeys_total_deadline(self):
        finished = asyncio.Event()

        async def handler(reader, writer):
            try:
                await reader.readuntil(b"\r\n\r\n")
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n{")
                await writer.drain()
                # Continuous small reads cannot reset the total deadline.
                for _ in range(100):
                    await asyncio.sleep(0.05)
                    writer.write(b" ")
                    await writer.drain()
            except (OSError, asyncio.IncompleteReadError):
                pass
            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass
                finished.set()

        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        async with server:
            url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/health"
            with patch.object(collector, "OPA_URL", url), patch.object(collector, "DEADLINE", 0.4):
                start = asyncio.get_running_loop().time()
                sample = await collector.probe_opa()
                elapsed = asyncio.get_running_loop().time()-start
            await asyncio.wait_for(finished.wait(), 3)
        self.assertEqual((sample.state, sample.reason, sample.http_status),
                         ("unavailable", "timeout", None))
        self.assertLess(elapsed, 2.5)


class SamplerTests(unittest.IsolatedAsyncioTestCase):
    async def test_sampler_writes_and_reader_observes_ordered_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            env = {"EAS_OBSERVATION_SCOPE": SCOPE, "EAS_OBSERVATION_GENERATION": GENERATION,
                   "EAS_OBSERVATION_MODE": "new", "OPA_URL": "http://untrusted/"}
            writer = collector.configured_writer(env, directory)
            reg = collector.opa_registration(SCOPE, GENERATION)
            reader = ObservationReader(directory, reg)
            states = iter([("available", "expected_response", 200),
                           ("unavailable", "connection_failed", None),
                           ("available", "expected_response", 200)])
            seen = []
            delays = []

            async def probe():
                state, reason, code = next(states)
                return Sample("opa", datetime.now(timezone.utc), state, reason, 1, code)

            async def sleep(delay):
                delays.append(delay)
                self.assertEqual(reader.refresh(), "accepted")
                row = next(r for r in reader.observations() if r["service_id"] == "opa")
                seen.append(row["health"]["state"])
                self.assertEqual(row["control_effectiveness"], "not_assessed")
                self.assertEqual(row["deployment"]["state"], "unknown")
                if len(seen) == 3:
                    raise asyncio.CancelledError

            with self.assertRaises(asyncio.CancelledError):
                await collector.collect(writer, probe=probe, sleep=sleep, monotonic=lambda: 1)
            self.assertEqual(seen, ["available", "unavailable", "available"])
            self.assertEqual(delays, [10, 10, 10])
            self.assertEqual(decode((directory/FILENAME).read_bytes(), reg, collector.utc_now()).sequence, 3)
            env["EAS_OBSERVATION_MODE"] = "resume"
            resumed = collector.configured_writer(env, directory)
            self.assertEqual(resumed.previous.sequence, 3)
            env["EAS_OBSERVATION_GENERATION"] = "b"*32
            with self.assertRaises(ObservationError):
                collector.configured_writer(env, directory)

    async def test_missing_mode_invalid_scope_and_failed_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            valid = {"EAS_OBSERVATION_SCOPE": SCOPE, "EAS_OBSERVATION_GENERATION": GENERATION}
            for env in (valid, dict(valid, EAS_OBSERVATION_MODE="resume"),
                        dict(valid, EAS_OBSERVATION_MODE="new", EAS_OBSERVATION_SCOPE="../bad")):
                with self.assertRaises(ObservationError):
                    collector.configured_writer(env, directory)
            self.assertFalse((directory/FILENAME).exists())


class ComposeContractTests(unittest.TestCase):
    def test_opt_in_and_segmented_network_contract(self):
        base = yaml.safe_load((ROOT/"compose.yaml").read_text(encoding="utf-8"))
        overlay = yaml.safe_load((ROOT/"compose.observation.yaml").read_text(encoding="utf-8"))
        self.assertNotIn("observation-collector", base["services"])
        self.assertEqual(set(overlay["services"]), {"opa", "observation-collector", "keycloak", "registry", "gateway"})
        for name in ("keycloak", "registry", "gateway"):
            self.assertEqual(set(overlay["services"][name]), {"labels"})
        for service in overlay["services"].values():
            self.assertEqual(service["labels"], {"io.agentrange.observation.generation":
                                                "${EAS_OBSERVATION_GENERATION:?set generation}"})
        self.assertEqual(overlay["services"]["opa"]["networks"], ["default", "observation"])
        self.assertNotIn("ports", base["services"]["opa"])
        self.assertNotIn("ports", overlay["services"]["opa"])
        self.assertEqual(overlay["networks"]["observation"], {"internal": True})
        service = overlay["services"]["observation-collector"]
        self.assertEqual(service["networks"], ["observation"])
        self.assertTrue(service["read_only"])
        self.assertEqual(service["cap_drop"], ["ALL"])
        self.assertEqual(service["security_opt"], ["no-new-privileges:true"])
        self.assertNotIn("ports", service)
        self.assertNotIn("privileged", service)
        self.assertNotIn("network_mode", service)
        self.assertEqual(len(service["volumes"]), 1)
        mount = service["volumes"][0]
        self.assertEqual((mount["type"], mount["target"], mount["bind"]["create_host_path"]),
                         ("bind", "/observations", False))
        self.assertEqual(set(service["environment"]), {
            "EAS_OBSERVATION_SCOPE", "EAS_OBSERVATION_GENERATION", "EAS_OBSERVATION_MODE"})
        self.assertEqual(service["restart"], "no")

    def test_image_lock_and_build_context(self):
        dockerfile = (ROOT/"services/observation-collector/Dockerfile").read_text(encoding="utf-8")
        base = (ROOT/"services/control-api/Dockerfile").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(dockerfile.splitlines()[0], base)
        self.assertIn("USER 65532:65532", dockerfile)
        self.assertIn("pip check", dockerfile)
        self.assertNotIn("EXPOSE", dockerfile)
        lock = (ROOT/"services/observation-collector/requirements-lock.txt").read_text(encoding="utf-8")
        host = (ROOT/"dashboard/backend/requirements-lock.txt").read_text(encoding="utf-8").splitlines()
        pins = {line for line in lock.splitlines() if "==" in line}
        self.assertEqual(len(pins), 7)
        self.assertTrue(pins <= set(host))
        ignore = (ROOT/".dockerignore").read_text(encoding="utf-8").splitlines()
        for path in ("services/control-api/requirements-lock.txt",
                     "services/observation-collector/requirements-lock.txt",
                     "dashboard/backend/observation_collector.py", "dashboard/backend/service_observation.py"):
            self.assertIn("!"+path, ignore)


if __name__ == "__main__":
    unittest.main()
