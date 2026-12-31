"""H05a3 local canonical binding, actual H04 ledgers, no Docker execution."""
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

    def setup_scope(self, scope="lab-one", provider="litellm", name="first", *, sealed=False):
        root, desired = self.tmp/f"profile-{name}", self.tmp/f"desired-{name}"
        profile_type = ModelProfile if provider == "litellm" else BifrostModelProfile
        profile = profile_type.initialize(root, scope)
        stage = profile.stage_sealed if sealed else profile.stage
        cfg = stage(json.dumps(config(provider) | {"scope_id": scope}).encode())
        profile.approve(scope, GEN)
        self.registry.register(self.engine, root, scope, GEN, provider=provider)
        selection = OwnerSelectionStore.initialize(desired, expected_scope=scope)
        selection.edit(_edit(scope, 0, provider))
        return root, desired, profile, cfg, selection

    def join(self, desired, scope="lab-one", *, enroll=False, expected_revision=None):
        return review(self.registry.path, desired, scope=scope, enroll=enroll,
                      expected_revision=expected_revision)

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
                    "schema_version": 2, "revision": 1, "gateway": provider,
                    "state_kind": "registered_candidate_join", "lease": "unreserved",
                    "bundle_integrity": "unsealed",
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


    def test_both_sealed_current_joins_closed_read_only(self):
        for scope, provider, name in (("lab-one", "litellm", "first"),
                                      ("lab-two", "bifrost", "second")):
            with self.subTest(provider=provider):
                root, desired, profile, _, _ = self.setup_scope(scope, provider, name, sealed=True)
                self.join(desired, scope, enroll=True)
                files = [profile._authority / "model-approvals.sqlite", self.registry.db,
                         desired/"desired.sqlite", self.registry.path/f"management-{scope}.json",
                         *[p for p in (root/"bundles").rglob("*") if p.is_file()]]
                before = {p: p.read_bytes() for p in files}
                calls = list(self.engine.calls)
                with closing(sqlite3.connect(files[0])) as db:
                    commitment = db.execute("SELECT commitment FROM profile_bundle_seals").fetchone()[0]
                with patch("socket.socket", side_effect=AssertionError("network forbidden")), \
                        patch("subprocess.Popen", side_effect=AssertionError("process forbidden")):
                    result = self.join(desired, scope, expected_revision=1)
                    self.assertEqual(result, self.join(desired, scope))
                self.assertEqual(result.summary(), {
                    "schema_version": 2, "revision": 1, "gateway": provider,
                    "state_kind": "registered_candidate_join", "lease": "unreserved",
                    "bundle_integrity": "verified", "managed_apply": "blocked_lifecycle",
                    "runtime_qualification": "not_assessed",
                })
                self.assertEqual(before, {p: p.read_bytes() for p in files})
                self.assertEqual(calls, self.engine.calls)
                text = json.dumps(result.summary()) + repr(result)
                for private in (scope, GEN, str(root), str(desired), commitment,
                                (profile._path(scope, GEN)/"gateway/gateway.key").read_text(),
                                (profile._path(scope, GEN)/"gateway/upstream.key").read_text()):
                    self.assertNotIn(private, text)

    def test_strict_verification_denies_legacy_missing_and_invalid_seal(self):
        root, desired, _, _, _ = self.setup_scope()
        self.join(desired, enroll=True)
        with self.assertRaisesRegex(ManagementBindingError, "^bundle_unsealed$"):
            self.join(desired, expected_revision=1)
        root, desired, _, _, _ = self.setup_scope("lab-two", "bifrost", "second", sealed=True)
        self.join(desired, "lab-two", enroll=True)
        authority = root/"authority/model-approvals.sqlite"
        with closing(sqlite3.connect(authority)) as db, db:
            db.execute("UPDATE profile_bundle_seals SET commitment=NULL")
        for expected in (None, 1):
            with self.assertRaises(ManagementBindingError):
                self.join(desired, "lab-two", expected_revision=expected)
        with closing(sqlite3.connect(authority)) as db, db:
            db.execute("DROP TABLE profile_bundle_seals")
        self.assertEqual(self.join(desired, "lab-two").summary()["bundle_integrity"], "unsealed")
        with self.assertRaisesRegex(ManagementBindingError, "^bundle_unsealed$"):
            self.join(desired, "lab-two", expected_revision=1)

    def test_sealed_paired_key_and_foreign_generation_denied(self):
        for scope, provider, name in (("lab-one", "litellm", "first"),
                                      ("lab-two", "bifrost", "second")):
            _, desired, profile, _, _ = self.setup_scope(scope, provider, name, sealed=True)
            self.join(desired, scope, enroll=True)
            bundle = profile._path(scope, GEN)
            for filename, roles, replacement in (
                    ("gateway.key", ("ingress", "gateway"), profile._new_gateway_key()),
                    ("upstream.key", ("gateway", "upstream"), b"Z"*43)):
                original = (bundle/roles[0]/filename).read_bytes()
                for role in roles:
                    (bundle/role/filename).write_bytes(replacement)
                profile.load(scope, GEN)  # matched legacy copies still pass
                for expected in (None, 1):
                    with self.assertRaises(ManagementBindingError):
                        self.join(desired, scope, expected_revision=expected)
                for role in roles:
                    (bundle/role/filename).write_bytes(original)
                self.assertTrue(self.join(desired, scope, expected_revision=1).sealed)
            peer = type(profile).initialize(self.tmp/f"foreign-{name}", scope)
            peer.stage_sealed(json.dumps(config(provider) | {"scope_id": scope}).encode())
            shutil.rmtree(bundle)
            shutil.copytree(peer._path(scope, GEN), bundle)
            profile.load(scope, GEN)
            with self.assertRaises(ManagementBindingError):
                self.join(desired, scope, expected_revision=1)

    def test_cross_provider_fresh_rotation_retains_authority_and_debits(self):
        for scope, first, second, name in (("lab-one", "litellm", "bifrost", "first"),
                                           ("lab-two", "bifrost", "litellm", "second")):
            root, desired, profile, old, selection = self.setup_scope(scope, first, name, sealed=True)
            self.join(desired, scope, enroll=True)
            self.assertTrue(self.join(desired, scope, expected_revision=1).sealed)
            marker = self.registry.path/f"management-{scope}.json"
            before = marker.read_bytes()
            authority = profile._store(profile._authority)
            token = authority.issue(old, "agent-one")
            authority.transition(old, "agent-one", "draft", "active")
            authority.policy(old, "agent-one", "chat", True)
            self.assertIsNotNone(authority._prepare(old, payload(), "Bearer "+token).request)
            latest = "d"*32
            new_profile = (BifrostModelProfile if second == "bifrost" else ModelProfile)(root)
            new = new_profile.stage_sealed(json.dumps(config(second) |
                                           {"scope_id": scope, "generation": latest}).encode())
            new_profile.approve(scope, latest, previous=GEN)
            self.assertEqual(authority._prepare(old, payload(), "Bearer "+token).outcome, "generation_denied")
            with self.assertRaises(ManagementBindingError):
                self.join(desired, scope, expected_revision=1)
            selection.edit(_edit(scope, 1, second))
            with self.assertRaisesRegex(ManagementBindingError, "^selection_provider_conflict$"):
                self.join(desired, scope, expected_revision=2)
            # Existing H04 owner start/stop against FakeEngine updates the registry;
            # the H05 verification itself never starts or stops services.
            self.registry.start(self.engine, scope, latest, provider=second)
            with self.assertRaisesRegex(ManagementBindingError, "^selection_revision_conflict$"):
                self.join(desired, scope, expected_revision=1)
            result = self.join(desired, scope, expected_revision=2)
            self.assertEqual(result.summary()["lease"], "reserved")
            self.assertEqual(result.summary()["managed_apply"], "blocked_lifecycle")
            self.registry.stop(self.engine, scope, latest, provider=second)
            self.assertTrue(self.join(desired, scope, expected_revision=2).sealed)
            store = new_profile._store(new_profile._authority)
            fresh = store.issue(new, "agent-one")
            store.transition(new, "agent-one", "draft", "active")
            store.policy(new, "agent-one", "chat", True)
            self.assertIsNotNone(store._prepare(new, payload(), "Bearer "+fresh).request)
            new_profile.revoke_config(new)
            with self.assertRaises(ManagementBindingError):
                self.join(desired, scope, expected_revision=2)
            self.assertEqual(store._prepare(new, payload(), "Bearer "+fresh).outcome, "generation_denied")
            authority_db = new_profile._authority/"model-approvals.sqlite"
            with closing(sqlite3.connect(authority_db)) as db:
                self.assertEqual(db.execute("SELECT generation,active FROM approvals ORDER BY generation").fetchall(),
                                 [(GEN, 0), (latest, 0)])
                self.assertEqual(db.execute("SELECT generation,requests,tokens FROM usage ORDER BY generation").fetchall(),
                                 [(GEN, 1, 15), (latest, 1, 15)])
                self.assertEqual(db.execute("SELECT generation,provider FROM profile_bundle_seals ORDER BY generation").fetchall(),
                                 [(GEN, first), (latest, second)])
                self.assertEqual(db.execute("SELECT COUNT(*) FROM identities").fetchone(), (2,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM policies").fetchone(), (2,))
            self.assertEqual(marker.read_bytes(), before)

    def test_approval_and_desired_transactions_held_through_canonical_check(self):
        root, desired, _, _, selection = self.setup_scope(sealed=True)
        self.join(desired, enroll=True)
        from tools import manage_model_binding
        original = manage_model_binding._read
        checked = []
        def witness(path, maximum):
            with closing(sqlite3.connect(root/"authority/model-approvals.sqlite", timeout=0)) as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("BEGIN IMMEDIATE")
            with closing(sqlite3.connect(desired/"desired.sqlite", timeout=0)) as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("BEGIN EXCLUSIVE")
            from tools.manage_model_deployment import DeploymentError
            with self.assertRaises(DeploymentError):
                with self.registry.locked():
                    self.fail("registry unlocked during review")
            checked.append(True)
            return original(path, maximum)
        with patch.object(manage_model_binding, "_read", side_effect=witness):
            self.assertTrue(self.join(desired, expected_revision=1).sealed)
        self.assertEqual(checked, [True])
        selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(ManagementBindingError, "^selection_revision_conflict$"):
            self.join(desired, expected_revision=1)

    def test_verify_cli_requires_exact_revision_and_never_authorizes(self):
        _, desired, _, _, _ = self.setup_scope(sealed=True)
        self.join(desired, enroll=True)
        base = ["--registry", str(self.registry.path), "--selection", str(desired), "--scope", "lab-one"]
        cases = [
            (["verify"], 1, "verification_revision_required"),
            (["inspect", "--expected-revision", "1"], 1, "verification_revision_required"),
            (["verify", "--expected-revision", "0"], 1, "selection_revision_conflict"),
            (["verify", "--expected-revision", "1"], 0, None),
        ]
        for args, expected, reason in cases:
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(base + args), expected)
            report = json.loads(out.getvalue())
            if reason:
                self.assertEqual(report, {"status": "denied", "reason": reason})
            else:
                self.assertEqual(report["selection"]["managed_apply"], "blocked_lifecycle")
        for invalid in (True, -1, 1.0, 2**53):
            with self.assertRaises(ManagementBindingError):
                self.join(desired, expected_revision=invalid)


if __name__ == "__main__":
    unittest.main()
