from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend import retention
from dashboard.backend.main import app
from dashboard.backend.runs import Busy, Manager
from dashboard.backend.settings import DEFAULTS, SettingsStore
from dashboard.backend.test_control_coverage import new_report
from tools import evidence

URL = "/api/v1/retention"
SETTINGS = "/api/v1/settings"
OLDER = "a" * 32
NEWER = "b" * 32
OLDER_TIME = "2026-11-25T10:00:00Z"
NEWER_TIME = "2026-11-26T10:00:00Z"


def headers(action):
    return {"Origin": "http://localhost:8090", "X-EAS-Action": action}


class RetentionTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        self.data = Path(resources.enter_context(TemporaryDirectory())) / "data"
        self.manager = Manager(self.data)
        resources.enter_context(patch("dashboard.backend.runs.manager", self.manager))
        resources.enter_context(patch("dashboard.backend.settings.store", SettingsStore(self.data)))
        self.client = resources.enter_context(TestClient(app))

    def save(self, run_id=OLDER, outcomes=None, at=OLDER_TIME, **overrides):
        report = new_report(run_id, outcomes if outcomes is not None else ["pass"] * 5, recorded_at=at)
        report.update(overrides)
        return evidence.save(report, self.data / "evidence")

    def policy(self, **overrides):
        current = self.client.get(SETTINGS).json()
        response = self.client.put(SETTINGS, headers=headers("configure-settings"), json={
            "expected_revision": current["revision"],
            "evidence_retention": {**DEFAULTS.evidence_retention.model_dump(), "max_saved_runs": 1, **overrides},
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def preview(self):
        response = self.client.get(f"{URL}/preview")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def confirm(self, token, operation="cleanup"):
        action = {"cleanup": "cleanup-evidence", "activate": "activate-retention"}[operation]
        return self.client.post(f"{URL}/{operation}", headers=headers(action), json={"preview_token": token})

    def pin(self, run_id=OLDER, pinned=True):
        return self.client.put(f"{URL}/pins/{run_id}", headers=headers("pin-evidence"), json={"pinned": pinned})

    def audit(self):
        path = self.data / "retention-audit.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def candidates(self, preview):
        return [entry["run_id"] for entry in preview["candidates"]]

    def test_preview_is_read_only_and_cleanup_removes_only_reviewed_report(self):
        self.assertEqual(self.preview()["saved_reports"], 0)
        self.assertFalse(self.data.exists())
        oldest = self.save()
        latest = self.save(NEWER, at=NEWER_TIME)
        untouched = latest.read_bytes()
        invalid = latest.with_name(f'{"c" * 32}.json')
        invalid.write_text("private-diagnostic", encoding="utf-8")
        unrelated = latest.with_name("notes.txt")
        unrelated.write_text("preserve-me", encoding="utf-8")
        self.policy()
        preview = self.preview()
        self.assertFalse(preview["automatic_active"])
        self.assertEqual(self.candidates(preview), [OLDER])
        self.assertEqual(preview["invalid_reports"], 1)
        self.assertTrue(oldest.exists())
        self.assertFalse((self.data / "retention-audit.jsonl").exists())

        response = self.confirm(preview["preview_token"])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["removed_run_ids"], [OLDER])
        self.assertFalse(oldest.exists())
        self.assertEqual(latest.read_bytes(), untouched)
        self.assertEqual(invalid.read_text(), "private-diagnostic")
        self.assertEqual(unrelated.read_text(), "preserve-me")
        self.assertEqual([event["status"] for event in self.audit()], ["started", "removed"])
        self.assertEqual([event["run_id"] for event in self.audit()], [OLDER, OLDER])
        self.assertNotIn(str(self.data), json.dumps(self.audit()))
        self.assertEqual(self.client.get(f"/api/v1/runs/{OLDER}/evidence").status_code, 404)
        self.assertEqual(self.confirm(preview["preview_token"]).status_code, 409)

    def test_pin_survives_reopen_and_blocks_a_previously_reviewed_cleanup(self):
        oldest = self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        token = self.preview()["preview_token"]
        self.assertEqual(self.pin().status_code, 200)
        self.assertEqual(self.confirm(token).status_code, 409)
        with patch("dashboard.backend.runs.manager", Manager(self.data)):
            preview = self.preview()
            self.assertEqual(preview["pinned_run_ids"], [OLDER])
            self.assertEqual(preview["protected"][0]["protections"], ["pinned"])
            self.assertEqual(preview["candidates"], [])
            self.assertTrue(oldest.is_file())
        self.assertEqual(self.pin(pinned=False).status_code, 200)
        self.assertEqual(self.candidates(self.preview()), [OLDER])
        self.assertEqual(self.pin(run_id="missing").status_code, 404)

    def test_history_reports_pins_without_requiring_a_retention_scan(self):
        self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.assertEqual(self.pin().status_code, 200)
        history = self.client.get("/api/v1/evidence")
        self.assertEqual(history.status_code, 200)
        self.assertEqual({item["run_id"]: item["pinned"] for item in history.json()["runs"]},
                         {OLDER: True, NEWER: False})

        (self.data / "settings.sqlite3").write_bytes(b"unreadable")
        history = self.client.get("/api/v1/evidence")
        self.assertEqual(history.status_code, 200)
        self.assertTrue(all(item["pinned"] is None for item in history.json()["runs"]))

    def test_age_limit_and_protections(self):
        failed = self.save(outcomes=["fail"])
        errored = self.save(NEWER, outcomes=[], at=NEWER_TIME)
        needs_recovery = self.save("c" * 32, outcomes=[], at=NEWER_TIME, cleanup="error")
        self.policy(max_saved_runs=None, max_age_days=1)
        preview = self.preview()
        self.assertEqual(preview["candidates"], [])
        self.assertEqual(len(preview["protected"]), 3)
        self.assertTrue(all(entry["reasons"] == ["past_age"] for entry in preview["protected"]))
        self.policy(max_saved_runs=None, max_age_days=1, preserve_failed_runs=False)
        preview = self.preview()
        self.assertEqual(self.candidates(preview), [OLDER, NEWER])
        self.assertEqual(preview["protected"][0]["protections"], ["cleanup_unconfirmed"])
        response = self.confirm(preview["preview_token"])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(failed.exists())
        self.assertFalse(errored.exists())
        self.assertTrue(needs_recovery.exists())

    def test_settings_change_and_file_replacement_invalidate_preview(self):
        older = self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        token = self.preview()["preview_token"]
        self.policy(max_saved_runs=2)
        self.assertEqual(self.confirm(token).status_code, 409)
        self.policy()
        token = self.preview()["preview_token"]
        replacement = json.loads(older.read_bytes())
        replacement["reason"] = "different private diagnostic"
        evidence.save(replacement, older.parent)
        self.assertEqual(self.confirm(token).status_code, 409)
        self.assertTrue(older.is_file())

    def test_hard_linked_and_symlinked_paths_are_preserved(self):
        self.save()
        self.save(NEWER, at=NEWER_TIME)
        target = self.data / "outside.json"
        alternate = new_report("c" * 32, ["pass"] * 5, recorded_at=OLDER_TIME)
        target.write_text(json.dumps(alternate), encoding="utf-8")
        tools_entry = self.data / "evidence" / f'{"c" * 32}.json'
        try:
            os.link(target, tools_entry)
        except (OSError, NotImplementedError):
            self.skipTest("Hard links unavailable on the test filesystem")
        symlink = tools_entry.with_name(f'{"d" * 32}.json')
        try:
            symlink.symlink_to(target)
        except (OSError, NotImplementedError):
            pass
        self.policy()
        preview = self.preview()
        self.assertEqual(preview["protected"][0]["run_id"], "c" * 32)
        self.assertEqual(preview["protected"][0]["protections"], ["linked"])
        self.assertEqual(self.confirm(preview["preview_token"]).status_code, 200)
        self.assertTrue(tools_entry.exists())
        self.assertTrue(target.exists())
        self.assertEqual(json.loads(target.read_bytes()), alternate)

    def test_active_run_or_recovery_marker_excludes_cleanup_across_managers(self):
        older = self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        token = self.preview()["preview_token"]
        with Manager(self.data).retention_guard():
            self.assertTrue(self.preview()["blocked"])
            self.assertIsNone(self.preview()["preview_token"])
            self.assertEqual(self.confirm(token).status_code, 409)
            self.assertTrue(older.exists())
        self.assertFalse(self.manager.marker.exists())

    def test_running_and_unverified_dashboard_evidence_stay_out_of_retention(self):
        older = self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy(enabled=True)
        response = self.confirm(self.preview()["preview_token"], "activate")
        self.assertEqual(response.status_code, 200)
        token = self.preview()["preview_token"]
        ready, release = Event(), Event()

        def launch(run):
            evidence.save(new_report(run.run_id, ["pass"] * 5, recorded_at=NEWER_TIME), self.data / "evidence")
            ready.set()
            release.wait(5)
            return 2  # The report disagrees with the adapter's exit code.

        self.manager.launch = launch
        active = self.manager.start("lab-01")
        try:
            self.assertTrue(ready.wait(5))
            self.assertEqual(self.preview()["pending_reports"], 1)
            self.assertEqual(self.pin(active.run_id).status_code, 409)
            self.assertEqual(self.confirm(token).status_code, 409)
        finally:
            release.set()

        deadline = time.monotonic() + 5
        while self.manager.snapshot().latest.status == "running" and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertTrue(self.manager.snapshot().latest.recovery_required)
        self.assertTrue(self.preview()["blocked"])
        self.assertEqual(self.confirm(token).status_code, 409)
        self.assertEqual(self.pin(active.run_id).status_code, 404)
        self.assertTrue(older.exists())
        self.assertFalse((self.data / "retention-audit.jsonl").exists())

    def test_cleanup_guard_blocks_runner_and_concurrent_policy_changes(self):
        self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        token = self.preview()["preview_token"]
        entered, release = Event(), Event()
        remove = retention.remove_report

        def held_remove(*args):
            entered.set()
            if not release.wait(5):
                raise OSError("test timeout")
            return remove(*args)

        with patch("dashboard.backend.retention.remove_report", side_effect=held_remove):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self.confirm, token)
                try:
                    self.assertTrue(entered.wait(5))
                    with self.assertRaises(Busy):
                        Manager(self.data).start("lab-01")
                    self.assertEqual(self.pin().status_code, 409)
                    response = self.client.put(SETTINGS, headers=headers("configure-settings"), json={
                        "expected_revision": 1, "evidence_retention": DEFAULTS.evidence_retention.model_dump(),
                    })
                    self.assertEqual(response.status_code, 409)
                finally:
                    release.set()
                self.assertEqual(future.result(timeout=5).status_code, 200)

    def test_changed_candidate_and_audit_failure_fail_closed(self):
        older = self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        with patch("dashboard.backend.retention.remove_report", side_effect=OSError("TAMPERED")):
            response = self.confirm(self.preview()["preview_token"])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["failed_run_ids"], [OLDER])
        self.assertTrue(older.exists())
        self.assertEqual(self.audit()[-1]["status"], "error")
        self.assertNotIn("TAMPERED", json.dumps(self.audit()))
        with patch("dashboard.backend.retention.audit", side_effect=OSError("disk full")):
            response = self.confirm(self.preview()["preview_token"])
        self.assertTrue(response.json()["audit_incomplete"])
        self.assertTrue(older.exists())
        self.assertFalse(self.manager.marker.exists())

    def test_partial_batch_preserves_unprocessed_reports_when_audit_write_fails(self):
        older = self.save()
        next_oldest = self.save(NEWER, at=NEWER_TIME)
        newest = self.save("c" * 32, at="2026-11-27T10:00:00Z")
        self.policy()
        audit = retention.audit

        def fail_after_unlink(directory, operation, trigger, status, *detail):
            if status == "removed":
                raise OSError("disk full")
            audit(directory, operation, trigger, status, *detail)

        with patch("dashboard.backend.retention.audit", side_effect=fail_after_unlink):
            response = self.confirm(self.preview()["preview_token"])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["audit_incomplete"])
        self.assertEqual(response.json()["removed_run_ids"], [OLDER])
        self.assertFalse(older.exists())
        self.assertTrue(next_oldest.exists())
        self.assertTrue(newest.exists())
        self.assertEqual([row["status"] for row in self.audit()], ["started"])
        self.assertFalse(self.manager.marker.exists())

    def test_activation_is_separate_and_runs_after_verified_completion(self):
        older = self.save()
        self.policy(enabled=True)
        self.assertFalse(self.preview()["automatic_active"])

        def launch(run):
            report = new_report(run.run_id, ["pass"] * 5, recorded_at=NEWER_TIME)
            self.assertTrue(self.manager.marker.exists())
            evidence.save(report, self.data / "evidence")
            return 0

        self.manager.launch = launch
        self.manager.start("lab-01")
        self.wait_for_run()
        self.assertTrue(older.exists())
        response = self.confirm(self.preview()["preview_token"], "activate")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["automatic_active"])
        self.assertTrue(older.exists())
        self.manager.start("lab-01")
        completed = self.wait_for_run()
        self.assertFalse(older.exists())
        self.assertTrue((self.data / "evidence" / f"{completed.run_id}.json").is_file())
        self.assertTrue(all(event["trigger"] == "automatic" for event in self.audit()))
        self.assertFalse(self.manager.marker.exists())
        self.policy(enabled=True, max_saved_runs=2)
        self.assertFalse(self.preview()["automatic_active"])

    def wait_for_run(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            latest = self.manager.snapshot().latest
            if latest and latest.status != "running":
                self.assertFalse(latest.recovery_required)
                return latest
            time.sleep(.01)
        self.fail("Run did not finalize")

    def test_retention_can_recover_the_history_report_limit_but_not_a_partial_scan(self):
        self.save()
        self.save(NEWER, at=NEWER_TIME)
        self.policy()
        with patch("dashboard.backend.evidence_archive.MAX_REPORTS", 1):
            self.assertEqual(self.client.get("/api/v1/evidence").status_code, 503)
            token = self.preview()["preview_token"]
            with patch("dashboard.backend.evidence_archive.MAX_DIRECTORY_ENTRIES", 1):
                self.assertEqual(self.client.get(f"{URL}/preview").status_code, 503)
                self.assertEqual(self.confirm(token).status_code, 503)
            self.assertEqual(self.confirm(token).status_code, 200)
            self.assertEqual(self.client.get("/api/v1/evidence").status_code, 200)

    def test_mutations_require_local_action_and_cannot_accept_paths(self):
        self.save()
        self.assertEqual(self.client.get(f"{URL}/preview", headers={"Origin": "https://external.invalid"}).status_code, 403)
        self.assertEqual(self.client.get(f"{URL}/preview", headers={"Host": "external.invalid"}).status_code, 400)
        token = self.preview()["preview_token"]
        for operation in ("cleanup", "activate"):
            self.assertEqual(self.client.post(f"{URL}/{operation}", json={"preview_token": token}).status_code, 403)
        self.assertEqual(self.client.put(f"{URL}/pins/{OLDER}", json={"pinned": True}).status_code, 403)
        self.assertEqual(self.client.post(f"{URL}/cleanup", headers=headers("cleanup-evidence"),
                                          json={"preview_token": token, "path": "../outside"}).status_code, 422)
        self.assertEqual(self.confirm(token, "activate").status_code, 409)
