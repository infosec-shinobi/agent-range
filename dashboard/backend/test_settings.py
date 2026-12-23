from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextlib import ExitStack, closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager
from dashboard.backend.settings import DEFAULTS, SettingsStore
from dashboard.backend.test_control_coverage import BASELINE_ID, new_report
from tools import evidence

URL = "/api/v1/settings"
HEADERS = {"Origin": "http://localhost:8090", "X-EAS-Action": "configure-settings"}
BASELINE = {
    "enabled": False,
    "max_saved_runs": 500,
    "max_age_days": None,
    "preserve_failed_runs": True,
    "preserve_pinned_runs": True,
}


class SettingsTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        self.data = Path(resources.enter_context(TemporaryDirectory())) / "data"
        self.store = SettingsStore(self.data)
        resources.enter_context(patch("dashboard.backend.settings.store", self.store))
        self.client = resources.enter_context(TestClient(app))

    def update(self, expected=0, **overrides):
        return self.client.put(URL, headers=HEADERS, json={
            "expected_revision": expected, "evidence_retention": {**BASELINE, **overrides},
        })

    def get(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_fresh_settings_default_to_disabled_and_reads_leave_storage_untouched(self):
        self.assertEqual(self.get(), {
            "schema_version": 1, "revision": 0, "evidence_retention": BASELINE,
        })
        self.assertFalse(self.data.exists())

    def test_save_persists_and_identical_update_keeps_revision(self):
        saved = self.update(enabled=True, max_saved_runs=100, max_age_days=90, preserve_failed_runs=False)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.headers["cache-control"], "no-store")
        self.assertEqual(saved.json(), {
            "schema_version": 1, "revision": 1,
            "evidence_retention": {
                **BASELINE, "enabled": True, "max_saved_runs": 100, "max_age_days": 90,
                "preserve_failed_runs": False,
            },
        })
        with patch("dashboard.backend.settings.store", SettingsStore(self.data)):
            self.assertEqual(self.get(), saved.json())
            repeat = self.update(expected=1, enabled=True, max_saved_runs=100, max_age_days=90, preserve_failed_runs=False)
            self.assertEqual(repeat.json(), saved.json())
            disabled = self.update(expected=1, max_saved_runs=None, max_age_days=None)
            self.assertEqual(disabled.status_code, 200)
            self.assertIsNone(disabled.json()["evidence_retention"]["max_saved_runs"])
            self.assertEqual(disabled.json()["revision"], 2)

    def test_invalid_inputs_are_rejected_before_storage_is_created(self):
        for overrides in (
            {"max_saved_runs": 0}, {"max_age_days": -1}, {"max_saved_runs": "500"}, {"max_age_days": True},
            {"enabled": 1}, {"preserve_failed_runs": "false"}, {"preserve_pinned_runs": None}, {"directory": "other"},
            {"max_saved_runs": 2**53},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.update(**overrides).status_code, 422)
        self.assertEqual(self.update(expected="0").status_code, 422)
        self.assertEqual(self.update(expected=-1).status_code, 422)
        for body in (
            {"expected_revision": 0, "evidence_retention": {}},
            {"expected_revision": 0, "evidence_retention": BASELINE, "schema_version": 1},
        ):
            self.assertEqual(self.client.put(URL, headers=HEADERS, json=body).status_code, 422)
        self.assertFalse(self.data.exists())

    def test_stale_write_returns_current_snapshot_and_preserves_it(self):
        first = self.update(max_saved_runs=20)
        conflict = self.update(max_saved_runs=100)
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.headers["cache-control"], "no-store")
        self.assertEqual(conflict.json()["detail"]["settings"], first.json())
        self.assertEqual(self.get(), first.json())

    def test_concurrent_writes_cannot_both_replace_the_same_revision(self):
        barrier = Barrier(2)

        def submit(count):
            barrier.wait(timeout=5)
            return self.update(max_saved_runs=count)

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit, [20, 100]))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        winner = next(response for response in responses if response.status_code == 200)
        self.assertEqual(self.get(), winner.json())
        self.assertEqual(winner.json()["revision"], 1)

    def test_short_reader_during_commit_does_not_lose_both_updates(self):
        first = self.update(max_saved_runs=50)
        self.assertEqual(first.status_code, 200)
        saved = Event()
        original = self.store.save_snapshot

        def observe_save(connection, snapshot, initialized):
            original(connection, snapshot, initialized)
            saved.set()

        # A real rollback-journal reader holds a shared lock while the first
        # writer has staged a new snapshot and must upgrade at commit.
        with closing(sqlite3.connect(self.store.path, timeout=0)) as reader:
            reader.execute("BEGIN")
            reader.execute("SELECT snapshot FROM application_settings").fetchone()
            with patch.object(self.store, "save_snapshot", side_effect=observe_save):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    writer = pool.submit(self.update, expected=1, max_saved_runs=20)
                    try:
                        self.assertTrue(saved.wait(5))
                        contender = pool.submit(self.update, expected=1, max_saved_runs=100)
                        # The short-lived reader must not force immediate 409
                        # from the already staged writer.
                        with self.assertRaises(TimeoutError):
                            writer.result(timeout=.1)
                    finally:
                        reader.rollback()
                    responses = [writer.result(timeout=5), contender.result(timeout=5)]
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        winner = next(r for r in responses if r.status_code == 200)
        self.assertEqual(winner.json()["revision"], 2)
        self.assertEqual(self.get(), winner.json())

    def test_held_write_lock_returns_busy_and_keeps_acknowledged_settings(self):
        first = self.update(max_saved_runs=50)
        self.assertEqual(first.status_code, 200)
        with closing(sqlite3.connect(self.store.path, timeout=0)) as blocker:
            blocker.execute("BEGIN IMMEDIATE")
            response = self.update(expected=1, max_saved_runs=20)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json(), {"detail": "Application settings are busy"})
            self.assertEqual(response.headers["cache-control"], "no-store")
            blocker.rollback()
        self.assertEqual(self.get(), first.json())

    def test_aborted_write_leaves_last_acknowledged_settings(self):
        first = self.update(enabled=True, max_saved_runs=10)
        self.assertEqual(first.status_code, 200)
        with closing(sqlite3.connect(self.store.path)) as connection, connection:
            connection.execute("""
                CREATE TRIGGER test_failure BEFORE UPDATE ON application_settings
                BEGIN SELECT RAISE(ABORT, 'test storage failure'); END
            """)
        response = self.update(expected=1, enabled=True, max_saved_runs=5)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("test storage failure", response.text)
        self.assertEqual(self.get(), first.json())

    def test_linked_corrupt_and_unsupported_storage_fail_closed(self):
        self.data.mkdir()
        target = self.data.parent / "outside.sqlite3"
        target.write_bytes(b"external-marker")
        try:
            self.store.path.symlink_to(target)
        except (NotImplementedError, OSError):
            # Windows Developer Mode or admin privileges may be needed.
            pass
        else:
            self.assertEqual(self.client.get(URL).status_code, 503)
            self.assertEqual(self.update(max_saved_runs=100).status_code, 503)
            self.assertEqual(target.read_bytes(), b"external-marker")
            self.store.path.unlink()

        self.store.path.write_bytes(b"invalid-settings-marker")
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("invalid-settings-marker", response.text)
        self.assertEqual(self.update(max_saved_runs=100).status_code, 503)
        self.assertEqual(self.store.path.read_bytes(), b"invalid-settings-marker")
        self.store.path.unlink()

        with closing(sqlite3.connect(self.store.path)) as connection:
            connection.execute("PRAGMA user_version = 2")
        self.assertEqual(self.client.get(URL).status_code, 503)
        self.assertEqual(self.update(max_saved_runs=100).status_code, 503)

    def test_save_is_independent_from_evidence_and_sandbox(self):
        first = evidence.save(new_report(BASELINE_ID, ["pass"] * 5), self.data / "evidence")
        second = evidence.save(new_report("b" * 32, ["fail"]), self.data / "evidence")
        original = {path: path.read_bytes() for path in (first, second)}
        sandbox = self.data / "sandbox"
        sandbox.mkdir()
        marker = sandbox / "marker"
        marker.write_text("sandbox-marker", encoding="utf-8")
        with patch("dashboard.backend.runs.manager", Manager(self.data)):
            response = self.update(enabled=True, max_saved_runs=1, max_age_days=1,
                                   preserve_failed_runs=False, preserve_pinned_runs=False)
            self.assertEqual(response.status_code, 200)
            history = self.client.get("/api/v1/evidence")
            self.assertEqual(history.json()["matching_reports"], 2)
        self.assertEqual({path: path.read_bytes() for path in original}, original)
        self.assertEqual(marker.read_text(encoding="utf-8"), "sandbox-marker")

    def test_local_write_contract_and_host_restrictions(self):
        body = {"expected_revision": 0, "evidence_retention": BASELINE}
        self.assertEqual(self.client.get(URL, headers={"Origin": "https://external.invalid"}).status_code, 403)
        self.assertEqual(self.client.get(URL, headers={"Host": "external.invalid"}).status_code, 400)
        self.assertEqual(self.client.post(URL, json=body).status_code, 405)
        for headers in ({}, {"Origin": HEADERS["Origin"]}, {**HEADERS, "Origin": "null"},
                        {**HEADERS, "Content-Type": "text/plain"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.put(URL, headers=headers, json=body).status_code, 403)
        self.assertFalse(self.data.exists())
        self.assertEqual(self.store.read(), DEFAULTS)
