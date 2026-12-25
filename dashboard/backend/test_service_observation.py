from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dashboard.backend.service_observation import (
    FILENAME, MAX_BYTES, Registration, Sample, SnapshotWriter,
    ObservationReader, ObservationError, decode, encode,
)


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        self.path = self.directory / FILENAME
        self.reg = Registration("lab-a", "a" * 32, frozenset(("opa", "spire-server")),
                                frozenset(("openbao",)), frozenset(("opa",)))
        self.now = datetime(2026, 12, 24, 15, tzinfo=timezone.utc)
        self.tick = 100.0
        self.reader = ObservationReader(self.directory, self.reg,
                                        wall=lambda: self.now, monotonic=lambda: self.tick)

    def sample(self, state="available", reason="expected_response", status=200, checked=None):
        return Sample("opa", checked or self.now, state, reason, 10, status)

    def writer(self, resume=False):
        return SnapshotWriter(self.directory, self.reg, resume=resume, now=self.now)

    def row(self, service="opa", reader=None):
        return next(row for row in (reader or self.reader).observations() if row["service_id"] == service)

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)
        self.tick += seconds

    def test_scope_and_intent_are_host_owned(self):
        self.assertEqual(self.reader.refresh(), "missing")
        self.assertEqual(self.row()["health"]["state"], "unknown")
        self.assertEqual(self.row("spire-server")["health"]["reason"], "adapter_pending")
        self.assertEqual(self.row("openbao")["health"]["state"], "disabled")
        self.assertEqual(self.row("gateway")["intent"], "unknown")
        self.writer().publish([self.sample()], self.now)
        self.assertEqual(self.reader.refresh(), "accepted")
        row = self.row()
        self.assertEqual(row["health"]["state"], "available")
        self.assertEqual(row["deployment"]["state"], "unknown")
        self.assertEqual(row["control_effectiveness"], "not_assessed")
        self.assertEqual(row["scope_id"], "lab-a")

    def test_availability_transitions_and_resume(self):
        writer = self.writer()
        self.assertEqual(writer.publish([self.sample()], self.now), 1)
        self.assertEqual(self.reader.refresh(), "accepted")
        self.advance(10)
        writer = self.writer(resume=True)
        self.assertEqual(writer.publish([self.sample("unavailable", "timeout", None)], self.now), 2)
        self.assertEqual(self.reader.refresh(), "accepted")
        self.assertEqual(self.row()["health"]["state"], "unavailable")
        self.advance(10)
        writer.publish([self.sample()], self.now)
        self.assertEqual(self.reader.refresh(), "accepted")
        self.assertEqual(self.row()["health"]["state"], "available")

    def test_duplicate_and_bad_replacement_never_extend_freshness(self):
        self.writer().publish([self.sample()], self.now)
        self.reader.refresh()
        original = self.row()["health"]["checked_at"]
        self.advance(29)
        self.assertEqual(self.reader.refresh(), "duplicate")
        self.path.write_bytes(b"{")
        self.assertEqual(self.reader.refresh(), "rejected")
        self.advance(1)
        health = self.row()["health"]
        self.assertEqual((health["state"], health["last_known_state"], health["checked_at"]),
                         ("stale", "available", original))
        self.now -= timedelta(seconds=60)
        self.assertEqual(self.row()["health"]["state"], "stale")

    def test_wall_clock_jump_latches_stale(self):
        self.writer().publish([self.sample()], self.now)
        self.reader.refresh()
        self.now += timedelta(seconds=31)
        self.assertEqual(self.row()["health"]["state"], "stale")
        self.now -= timedelta(seconds=31)
        self.assertEqual(self.reader.refresh(), "duplicate")
        self.assertEqual(self.row()["health"]["state"], "stale")

    def test_old_snapshot_and_future_bound(self):
        checked = self.now - timedelta(seconds=31)
        self.writer().publish([self.sample(checked=checked)], self.now)
        self.assertEqual(self.reader.refresh(), "accepted")
        self.assertEqual(self.row()["health"]["state"], "stale")
        bad = self.sample(checked=self.now + timedelta(seconds=6))
        with self.assertRaises(ObservationError):
            encode(self.reg, 2, [bad], self.now)
        future = self.sample(checked=self.now + timedelta(seconds=5))
        self.path.write_bytes(encode(self.reg, 2, [future], self.now))
        self.assertEqual(self.reader.refresh(), "accepted")
        self.tick += 30
        self.assertEqual(self.row()["health"]["state"], "stale")

    def test_replay_and_same_sequence_conflict(self):
        writer = self.writer()
        writer.publish([self.sample()], self.now)
        first = self.path.read_bytes()
        self.reader.refresh()
        self.advance(10)
        writer.publish([self.sample()], self.now)
        self.reader.refresh()
        conflict = encode(self.reg, 2, [self.sample("unknown", "invalid_response", 200)], self.now)
        self.path.write_bytes(conflict)
        self.assertEqual(self.reader.refresh(), "rejected")
        self.path.write_bytes(first)
        self.assertEqual(self.reader.refresh(), "rejected")
        self.path.write_bytes(encode(self.reg, 3, [self.sample(checked=self.now-timedelta(seconds=1))], self.now))
        self.assertEqual(self.reader.refresh(), "rejected")
        self.assertEqual(self.row()["health"]["state"], "available")

    def test_other_scope_generation_and_host_scope(self):
        self.writer().publish([self.sample()], self.now)
        for scope, generation in (("lab-b", self.reg.generation), ("lab-a", "b"*32)):
            reg = Registration(scope, generation, self.reg.enabled, self.reg.disabled, self.reg.adapters)
            reader = ObservationReader(self.directory, reg, wall=lambda: self.now)
            self.assertEqual(reader.refresh(), "rejected")
            self.assertEqual(self.row(reader=reader)["health"]["state"], "unknown")
        with self.assertRaises(ObservationError):
            Registration("host-loopback", "a"*32, self.reg.enabled, self.reg.disabled, self.reg.adapters)

    def test_reject_malformed_and_extra_fields(self):
        payload = json.loads(encode(self.reg, 1, [self.sample()], self.now))
        mutations = [
            {"schema_version": True}, {"sequence": 0}, {"sequence": True},
            {"sequence": 2**53}, {"extra": "secret"}, {"samples": []},
            {"samples": [dict(payload["samples"][0], service_id="spire-server")]},
            {"samples": [dict(payload["samples"][0], url="http://elsewhere")]},
            {"samples": [dict(payload["samples"][0], reason="raw error")]},
            {"samples": [dict(payload["samples"][0], duration_ms=True)]},
            {"samples": [dict(payload["samples"][0], http_status=503)]},
            {"samples": [dict(payload["samples"][0], checked_at="2026-12-24T15:00:00")]},
            {"samples": [dict(payload["samples"][0], state=[])]},
            {"samples": [dict(payload["samples"][0], method="docker_exec")]},
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.assertRaises(ObservationError):
                decode(json.dumps(dict(payload, **mutation)).encode(), self.reg, self.now)
        for raw in (b'{"sequence":1,"sequence":2}', b'\xff', b' '*(MAX_BYTES+1), b'['*2000):
            with self.assertRaises(ObservationError):
                decode(raw, self.reg, self.now)

    def test_linked_and_oversized_files(self):
        self.path.write_bytes(b"x"*(MAX_BYTES+1))
        self.assertEqual(self.reader.refresh(), "rejected")
        self.path.unlink()
        other = self.directory / "other"
        other.write_bytes(encode(self.reg, 1, [self.sample()], self.now))
        os.link(other, self.path)
        self.assertEqual(self.reader.refresh(), "rejected")
        self.path.unlink()
        try:
            self.path.symlink_to(other)
        except OSError:
            self.skipTest("symlink creation unavailable")
        self.assertEqual(self.reader.refresh(), "rejected")
        with self.assertRaises(ObservationError):
            self.writer(resume=True)

    def test_linked_directory_rejected(self):
        real = self.directory / "real"
        real.mkdir()
        alias = self.directory / "alias"
        try:
            alias.symlink_to(real, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlink creation unavailable")
        reader = ObservationReader(alias, self.reg, wall=lambda: self.now)
        self.assertEqual(reader.refresh(), "rejected")

    def test_directory_instead_of_file(self):
        self.path.mkdir()
        self.assertEqual(self.reader.refresh(), "rejected")

    def test_atomic_failure_preserves_old_snapshot(self):
        writer = self.writer()
        writer.publish([self.sample()], self.now)
        original = self.path.read_bytes()
        self.advance(10)
        with patch("dashboard.backend.service_observation.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                writer.publish([self.sample()], self.now)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.directory.iterdir()), [self.path])
        self.assertEqual(writer.publish([self.sample()], self.now), 2)

    def test_restart_requires_valid_previous_and_new_writer_empty_directory(self):
        with self.assertRaises(ObservationError):
            self.writer(resume=True)
        self.writer().publish([self.sample()], self.now)
        with self.assertRaises(ObservationError):
            self.writer()
        self.path.write_bytes(b"broken")
        with self.assertRaises(ObservationError):
            self.writer(resume=True)

    def test_no_sequence_advance_on_duplicate_capture(self):
        writer = self.writer()
        writer.publish([self.sample()], self.now)
        with self.assertRaises(ObservationError):
            writer.publish([self.sample()], self.now)
        self.assertEqual(decode(self.path.read_bytes(), self.reg, self.now).sequence, 1)


if __name__ == "__main__":
    unittest.main()
