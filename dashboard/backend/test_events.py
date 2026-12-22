import asyncio
import json
import socket
import threading
import time

import httpx
import uvicorn
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.events import Journal, JournalResponse
from dashboard.backend.test_native_adapters import HEADERS
from starlette.requests import ClientDisconnect
from unittest.mock import Mock
from tools.operation_events import Emitter, MAX_BYTES, MAX_EVENTS, normalize

class EventTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"events.jsonl"
        self.path.touch()
        self.j=Journal("test")

    def test_order_and_replay(self):
        self.j.append("accepted")
        Emitter(self.path).emit("provisioning")
        self.j.ingest(self.path)
        self.j.ingest(self.path)
        self.j.finish("error",True)
        rows,closed,count=self.j.read(1)
        self.assertEqual([r["sequence"] for r in rows],[2,3])
        self.assertTrue(closed)
        self.assertEqual(count,3)

    def test_partial_line(self):
        self.path.write_bytes(b'{"kind":"provision')
        self.j.ingest(self.path)
        self.assertEqual(self.j.read(0)[2],0)
        with self.path.open("ab") as f:
            f.write(b'ing"}\n')
        self.j.ingest(self.path)
        self.assertEqual(self.j.read(0)[2],1)

    def test_final_truncated_line_is_gap(self):
        self.path.write_bytes(b'{"kind":"provisioning"}\n{"kind":"assert')
        self.j.ingest(self.path)
        self.assertEqual(self.j.read(0)[2], 1)
        self.j.ingest(self.path, final=True)
        self.j.ingest(self.path, final=True)
        self.j.finish("error", True)
        self.assertEqual([r["kind"] for r in self.j.read(0)[0]],
                         ["provisioning", "observation_gap", "completed"])

    def test_response_owns_slot_even_if_send_fails(self):
        self.j.append("accepted")
        slots = threading.BoundedSemaphore(1)
        request = Mock()

        async def connected():
            return False

        request.is_disconnected = connected

        async def broken_transport(at_start):
            response = JournalResponse(self.j, 0, request, slots)
            # Construction alone must not reserve a slot.
            self.assertTrue(slots.acquire(False))
            slots.release()

            async def send(message):
                if at_start or message["type"] == "http.response.body":
                    raise OSError("test disconnect")

            async def receive():
                return {"type": "http.disconnect"}

            with self.assertRaises(ClientDisconnect):
                await response({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
            self.assertTrue(slots.acquire(False))
            slots.release()

        for at_start in (True, False):
            asyncio.run(broken_transport(at_start))

    def test_reject_secret_fields(self):
        self.path.write_text('{"kind":"provisioning","token":"secret-marker"}\n')
        self.j.ingest(self.path)
        self.assertEqual(self.j.read(0)[0][0]["kind"],"observation_gap")
        self.assertNotIn("secret-marker",str(self.j.read(0)))

    def test_oversize(self):
        self.path.write_bytes(b"x"*(MAX_BYTES+1))
        self.j.ingest(self.path)
        self.assertTrue(self.j.degraded)

    def test_emitter_bound(self):
        e=Emitter(self.path)
        for _ in range(MAX_EVENTS+10):
            e.emit("provisioning")
        self.assertEqual(len(self.path.read_bytes().splitlines()),MAX_EVENTS)

    def test_assertion_validation(self):
        row=dict(kind="assertion",scenario="active-read",outcome="pass",expected=200,actual=200)
        self.assertEqual(normalize(row),row)
        self.assertIsNone(normalize(dict(row,actual=True)))
        self.assertIsNone(normalize(dict(row,scenario="secret-marker")))

    def test_sse_replay_and_rejection(self):
        m=Manager(Path(self.tmp.name))
        m.journal=self.j
        self.j.append("accepted")
        self.j.finish("error",True)
        with patch("dashboard.backend.runs.manager",m), TestClient(app) as c:
            url="/api/v1/runs/test/events"
            response=c.get(url,headers={"Last-Event-ID":"1"})
            self.assertEqual(response.status_code,200)
            self.assertIn("id: 2",response.text)
            self.assertNotIn("id: 1",response.text)
            self.assertIn('"kind":"completed"',response.text)
            terminal = c.get(url, headers={"Last-Event-ID": "2"})
            self.assertEqual(terminal.status_code, 204)
            self.assertEqual(terminal.headers["cache-control"], "no-store")
            self.assertEqual(c.get(url,headers={"Last-Event-ID":"99"}).status_code,400)
            self.assertEqual(c.get(url,headers={"Origin":"https://example.invalid"}).status_code,403)
            self.assertEqual(c.get("/api/v1/runs/unknown/events").status_code,404)
            for _ in range(8):
                self.assertTrue(m.stream_slots.acquire(False))
            self.assertEqual(c.get(url).status_code,429)
            for _ in range(8):
                m.stream_slots.release()


    def test_live_active_disconnect_and_replay_does_not_cancel(self):
        # A real loopback ASGI server and real native child, not TestClient's
        # buffered stream or a fabricated completed journal.
        manager = Manager(Path(self.tmp.name))
        release = threading.Event()

        def gated(run):
            if not release.wait(20):
                raise RuntimeError("Test gate timed out")
            return manager.execute(run)

        manager.launch = gated

        def wait_for(predicate):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if predicate():
                    return
                time.sleep(.05)
            self.fail("Timed out waiting for event lifecycle")

        def slots_free():
            acquired = 0
            try:
                while acquired < 8 and manager.stream_slots.acquire(False):
                    acquired += 1
                return acquired == 8
            finally:
                for _ in range(acquired):
                    manager.stream_slots.release()

        with socket.socket() as sock, patch("dashboard.backend.runs.manager", manager):
            sock.bind(("127.0.0.1", 0))
            sock.listen(128)
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(app, log_level="critical", lifespan="off",
                                                   timeout_graceful_shutdown=2))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                wait_for(lambda: server.started)
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=25, trust_env=False) as client:
                    response = client.post("/api/v1/runs", json={"lab_id": "lab-05"}, headers=HEADERS)
                    self.assertEqual(response.status_code, 202, response.text)
                    ident = response.json()["run_id"]
                    url = f"/api/v1/runs/{ident}/events"
                    with client.stream("GET", url) as stream:
                        self.assertEqual(stream.status_code, 200)
                        lines = stream.iter_lines()
                        self.assertEqual(next(lines), "id: 1")
                        first = json.loads(next(lines)[6:])
                        self.assertEqual(first["kind"], "accepted")
                        self.assertFalse(slots_free())
                    wait_for(slots_free)
                    self.assertEqual(manager.snapshot().latest.status, "running")
                    self.assertTrue(manager.marker.exists())
                    self.assertFalse(manager.cancel_event.is_set())
                    release.set()
                    with client.stream("GET", url, headers={"Last-Event-ID": "1"}) as stream:
                        self.assertEqual(stream.status_code, 200)
                        rows = [json.loads(line[6:]) for line in stream.iter_lines() if line.startswith("data: ")]
                    self.assertEqual([r["sequence"] for r in rows], list(range(2, len(rows)+2)))
                    self.assertTrue(all(r["operation_id"] == ident for r in rows))
                    self.assertEqual(sum(r["kind"] == "assertion" for r in rows), 11)
                    self.assertEqual((rows[-1]["kind"], rows[-1]["outcome"]), ("completed", "pass"))
                    self.assertEqual(manager.journal.read(0)[0], [first, *rows])
                    self.assertEqual(client.get(url, headers={"Last-Event-ID": str(rows[-1]["sequence"])}).status_code, 204)
                    wait_for(slots_free)
                    self.assertFalse(manager.snapshot().blocked)
                    self.assertFalse(manager.snapshot().latest.cancel_requested)
            finally:
                release.set()
                server.should_exit = True
                thread.join(timeout=10)
                self.assertFalse(thread.is_alive())
                if manager.latest:
                    wait_for(lambda: manager.snapshot().latest.status != "running")
