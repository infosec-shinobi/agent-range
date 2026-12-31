"""H05a3a local canonical binding, actual H04 ledgers, no Docker execution."""
from contextlib import closing, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools.manage_model_binding import ManagementBindingError, main, review
from tools.manage_model_deployment import Registry
from tools.test_manage_model_deployment import FakeEngine


def _edit(scope, revision, provider):
    return json.dumps({
        "schema_version": 1, "scope_id": scope, "expected_revision": revision,
        "gateway": provider, "upstream": None if provider == "none" else "synthetic",
        "opt_in": provider != "none",
    }).encode()


class PlatformTests(unittest.TestCase):
    def test_windows_denies_before_provisioning(self):
        with TemporaryDirectory() as tmp:
            parent = Path(tmp)
            registry, selection = parent/"registry", parent/"selection"
            with patch("tools.manage_model_deployment.os.name", "nt"):
                for enroll in (False, True):
                    with self.assertRaisesRegex(ManagementBindingError, "^management_binding_denied$"):
                        review(registry, selection, scope="lab-one", enroll=enroll)
            self.assertFalse(registry.exists())
            self.assertFalse(selection.exists())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX authority required")
class CanonicalBindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry = Registry(self.tmp/"registry")
        self.registry.initialize()
        self.engine = FakeEngine()

    def setup_scope(self, scope="lab-one", provider="litellm", name="first"):
        root, desired = self.tmp/f"profile-{name}", self.tmp/f"desired-{name}"
        profile_type = ModelProfile if provider == "litellm" else BifrostModelProfile
        profile = profile_type.initialize(root, scope)
        cfg = profile.stage(json.dumps(config(provider) | {"scope_id": scope}).encode())
        profile.approve(scope, GEN)
        self.registry.register(self.engine, root, scope, GEN, provider=provider)
        selection = OwnerSelectionStore.initialize(desired, expected_scope=scope)
        selection.edit(_edit(scope, 0, provider))
        return root, desired, profile, cfg, selection

    def join(self, desired, scope="lab-one", *, enroll=False):
        return review(self.registry.path, desired, scope=scope, enroll=enroll)

    def test_both_registered_providers_read_only_join_and_redaction(self):
        for scope, provider, name in (("lab-one", "litellm", "first"),
                                      ("lab-two", "bifrost", "second")):
            with self.subTest(provider=provider):
                root, desired, _, _, _ = self.setup_scope(scope, provider, name)
                authority = root/"authority"/"model-approvals.sqlite"
                files = [authority, self.registry.db, desired/"desired.sqlite",
                         *[p for p in (root/"bundles").rglob("*") if p.is_file()]]
                before = {p: p.read_bytes() for p in files}
                calls = list(self.engine.calls)
                with patch("socket.socket", side_effect=AssertionError("network forbidden")), \
                        patch("subprocess.Popen", side_effect=AssertionError("process forbidden")):
                    with self.assertRaises(ManagementBindingError):
                        self.join(desired, scope)
                    result = self.join(desired, scope, enroll=True)
                    reopened = self.join(desired, scope)
                self.assertEqual(result, reopened)
                self.assertEqual(result.summary(), {
                    "schema_version": 1, "revision": 1, "gateway": provider,
                    "state_kind": "registered_candidate_join", "lease": "unreserved",
                    "managed_apply": "blocked_unsealed", "runtime_qualification": "not_assessed",
                })
                self.assertEqual(self.engine.calls, calls)
                self.assertEqual(before, {p: p.read_bytes() for p in files})
                text = json.dumps(result.summary()) + repr(result)
                for private in (scope, GEN, str(root), str(desired),
                                (root/"bundles"/scope/GEN/"gateway"/"gateway.key").read_text()):
                    self.assertNotIn(private, text)
                marker = self.registry.path/f"management-{scope}.json"
                self.assertEqual(marker.stat().st_mode & 0o077, 0)

    def test_canonical_store_cannot_be_adopted_or_reenrolled(self):
        _, desired, _, _, _ = self.setup_scope()
        self.join(desired, enroll=True)
        alternative = self.tmp/"other"
        store = OwnerSelectionStore.initialize(alternative, expected_scope="lab-one")
        store.edit(_edit("lab-one", 0, "litellm"))
        marker = self.registry.path/"management-lab-one.json"
        before = marker.read_bytes()
        for candidate in (desired, alternative):
            with self.assertRaises(ManagementBindingError):
                self.join(candidate, enroll=True)
        with self.assertRaises(ManagementBindingError):
            self.join(alternative)
        self.assertEqual(marker.read_bytes(), before)
        self.assertEqual(self.join(desired).revision, 1)

    def test_disabled_provider_conflict_and_revision_join(self):
        _, desired, _, _, store = self.setup_scope()
        self.join(desired, enroll=True)
        store.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(ManagementBindingError, "^selection_disabled$"):
            self.join(desired)
        store.edit(_edit("lab-one", 2, "bifrost"))
        with self.assertRaisesRegex(ManagementBindingError, "^selection_provider_conflict$"):
            self.join(desired)
        store.edit(_edit("lab-one", 3, "litellm"))
        self.assertEqual(self.join(desired).revision, 4)
        with self.assertRaises(ManagementBindingError):
            self.join(desired, "lab-two")

    def test_revocation_and_stale_registry_generation_denied(self):
        root, desired, profile, cfg, _ = self.setup_scope()
        authority = ApprovalStore(root/"authority")
        token = authority.issue(cfg, "agent-one")
        authority.transition(cfg, "agent-one", "draft", "active")
        authority.policy(cfg, "agent-one", "chat", True)
        ingress = AuthorizedSyntheticIngress(cfg, authority)
        self.assertEqual(ingress.invoke(payload(), authorization="Bearer "+token).outcome,
                         "synthetic_response")
        self.join(desired, enroll=True)
        new = "d"*32
        profile.stage(json.dumps(config() | {"generation": new}).encode())
        profile.approve("lab-one", new, previous=GEN)
        with self.assertRaises(ManagementBindingError):
            self.join(desired)
        # Explicit existing H04 controlled registration update by start, not H05.
        self.registry.start(self.engine, "lab-one", new)
        calls = list(self.engine.calls)
        self.assertEqual(self.join(desired).summary()["lease"], "reserved")
        self.assertEqual(self.engine.calls, calls)
        self.registry.stop(self.engine, "lab-one", new)
        profile.revoke("lab-one", new)
        with self.assertRaises(ManagementBindingError):
            self.join(desired)
        with closing(sqlite3.connect(root/"authority"/"model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT generation,active FROM approvals ORDER BY generation").fetchall(),
                             [(GEN, 0), (new, 0)])
            self.assertEqual(db.execute("SELECT generation,requests,tokens FROM usage ORDER BY generation").fetchall(),
                             [(GEN, 1, 15), (new, 0, 0)])

    def test_lease_prevents_enrollment_not_existing_join(self):
        _, desired, _, _, _ = self.setup_scope()
        self.registry.start(self.engine, "lab-one", GEN)
        with self.assertRaisesRegex(ManagementBindingError, "^management_enrollment_lease_reserved$"):
            self.join(desired, enroll=True)
        self.assertFalse((self.registry.path/"management-lab-one.json").exists())
        self.registry.stop(self.engine, "lab-one", GEN)
        self.join(desired, enroll=True)
        self.registry.start(self.engine, "lab-one", GEN)
        self.assertEqual(self.join(desired).summary()["lease"], "reserved")
        self.assertEqual(self.join(desired).summary()["managed_apply"], "blocked_unsealed")

    def test_copied_registry_and_replaced_authority_db_denied(self):
        root, desired, _, _, _ = self.setup_scope()
        self.join(desired, enroll=True)
        copied = self.tmp/"copied-registry"
        shutil.copytree(self.registry.path, copied)
        with self.assertRaises(ManagementBindingError):
            review(copied, desired, scope="lab-one")
        authority = root/"authority"/"model-approvals.sqlite"
        original = self.tmp/"original-db"
        authority.rename(original)
        shutil.copy2(original, authority)
        with self.assertRaises(ManagementBindingError):
            self.join(desired)
        authority.unlink()
        original.rename(authority)
        self.assertEqual(self.join(desired).revision, 1)

    def test_malformed_linked_or_incomplete_record_denied(self):
        _, desired, _, _, _ = self.setup_scope()
        self.join(desired, enroll=True)
        marker = self.registry.path/"management-lab-one.json"
        before = marker.read_bytes()
        marker.write_bytes(b"{}")
        with self.assertRaises(ManagementBindingError):
            self.join(desired)
        with self.assertRaises(ManagementBindingError):
            self.join(desired, enroll=True)
        marker.write_bytes(before)
        other = self.tmp/"copy"
        marker.rename(other)
        marker.symlink_to(other)
        with self.assertRaises(ManagementBindingError):
            self.join(desired)

    def test_matching_key_substitution_still_never_apply_eligible(self):
        root, desired, _, _, _ = self.setup_scope()
        self.join(desired, enroll=True)
        bundle = root/"bundles"/"lab-one"/GEN
        key = bundle/"ingress"/"gateway.key"
        new_key = ("sk-"+secrets.token_urlsafe(32)).encode()
        key.write_bytes(new_key)
        with self.assertRaises(ManagementBindingError):
            self.join(desired)
        (bundle/"gateway"/"gateway.key").write_bytes(new_key)
        # ADR-088: coordinated copies pass legacy consistency. Never claim seal.
        self.assertEqual(self.join(desired).summary()["managed_apply"], "blocked_unsealed")

    def test_cli_sanitizes_and_does_not_authorize(self):
        _, desired, _, _, _ = self.setup_scope()
        for action, expected in (("inspect", 1), ("enroll", 0), ("inspect", 0)):
            with redirect_stdout(StringIO()) as out:
                status = main(["--registry", str(self.registry.path), "--selection",
                               str(desired), "--scope", "lab-one", action])
            self.assertEqual(status, expected)
            self.assertNotIn("lab-one", out.getvalue())
            self.assertNotIn(str(self.tmp), out.getvalue())
            self.assertNotIn(GEN, out.getvalue())


if __name__ == "__main__":
    unittest.main()
