"""Host-only generation staging; no Docker, external model or network."""
from contextlib import closing, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.test_model_gateway_contract import config, parse, GEN
from dashboard.backend.test_model_provider import payload
from tools.manage_model_profile import main


def raw(**overrides):
    return json.dumps(config() | overrides).encode()


@unittest.skipUnless(os.name == "posix", "private POSIX staging required; Windows ACL not qualified")
class ModelProfileTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.parent / "private"
        self.profile = ModelProfile.initialize(self.root, "lab-one")
        self.bundle = self.root / "bundles" / "lab-one" / GEN
        self.store = ApprovalStore(self.root / "authority")
        for target in ("socket.socket", "socket.getaddrinfo"):
            self.enterContext(patch(target, side_effect=AssertionError("network forbidden")))

    def stage(self):
        return self.profile.stage(raw())

    def test_role_material_and_permissions(self):
        cfg = self.stage()
        self.assertEqual(cfg, self.profile.load("lab-one", GEN))
        names = {p.name: {f.name for f in p.iterdir()} for p in self.bundle.iterdir() if p.is_dir()}
        self.assertEqual(names, {"ingress":{"route.json","gateway.key"},
                                 "gateway":{"model.json","gateway.key","upstream.key"},
                                 "upstream":{"route.json","upstream.key"}})
        gateway = (self.bundle/"ingress/gateway.key").read_bytes()
        upstream = (self.bundle/"upstream/upstream.key").read_bytes()
        self.assertRegex(gateway, rb"^sk-[A-Za-z0-9_-]{43}$")
        self.assertRegex(upstream, rb"^[A-Za-z0-9_-]{43}$")
        self.assertNotEqual(gateway[3:], upstream)
        self.assertEqual(gateway, (self.bundle/"gateway/gateway.key").read_bytes())
        self.assertEqual(upstream, (self.bundle/"gateway/upstream.key").read_bytes())
        self.assertEqual(json.loads((self.bundle/"gateway/model.json").read_bytes()), {"model":"fixture-chat"})
        for path in [self.root, *self.root.rglob("*")]:
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        for path in (self.bundle/"ingress/route.json", self.bundle/"upstream/route.json",
                     self.root/"authority/model-approvals.sqlite"):
            self.assertNotIn(gateway, path.read_bytes())
            self.assertNotIn(upstream, path.read_bytes())

    def test_staging_is_not_approval_and_reopen_is_not_reset(self):
        cfg = self.stage()
        with self.assertRaisesRegex(ValueError, "generation_denied"):
            self.store.issue(cfg, "agent-one")
        self.profile.approve("lab-one", GEN)
        token = self.store.issue(cfg, "agent-one")
        self.store.transition(cfg, "agent-one", "draft", "active")
        self.store.policy(cfg, "agent-one", "chat", True)
        reopened = ModelProfile(self.root)
        self.assertEqual(reopened.load("lab-one", GEN), cfg)
        runner = AuthorizedSyntheticIngress(cfg, self.store)
        for _ in range(3):
            self.assertEqual(runner.invoke(payload(), authorization="Bearer "+token).outcome,
                             "synthetic_response")
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            reopened.approve("lab-one", GEN)
        with self.assertRaises(ProfileError):
            reopened.stage(raw())
        self.assertEqual(runner.invoke(payload(), authorization="Bearer "+token).outcome, "budget_denied")
        with closing(sqlite3.connect(self.root/"authority/model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT requests,tokens FROM usage").fetchall(), [(3,45)])

    def test_new_generation_requires_explicit_compare_and_swap(self):
        old = self.stage()
        self.profile.approve("lab-one", GEN)
        token = self.store.issue(old, "agent-one")
        self.store.transition(old, "agent-one", "draft", "active")
        self.store.policy(old, "agent-one", "chat", True)
        runner = AuthorizedSyntheticIngress(old, self.store)
        self.assertEqual(runner.invoke(payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        newer = "b"*32
        self.profile.stage(raw(generation=newer))
        self.assertNotEqual((self.bundle/"gateway/gateway.key").read_bytes(),
                            (self.bundle.parent/newer/"gateway/gateway.key").read_bytes())
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.profile.approve("lab-one", newer)
        self.profile.approve("lab-one", newer, previous=GEN)
        self.assertEqual(runner.invoke(payload(), authorization="Bearer "+token).outcome, "generation_denied")
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.profile.approve("lab-one", GEN, previous=newer)

    def test_cross_scope_and_real_model_denied(self):
        for invalid in (raw(scope_id="lab-two"), raw(generation="0"*32),
                        raw(gateway="bifrost"), raw(gateway="none", routes=[]),
                        json.dumps(config(upstream="commercial")).encode(),
                        raw(scope_id="../other"), raw(extra="secret-sentinel")):
            with self.assertRaisesRegex(ProfileError, "profile_config_denied"):
                self.profile.stage(invalid)
        self.assertEqual(list((self.root/"bundles").iterdir()), [])
        with self.assertRaises(ProfileError):
            self.profile.load("lab-two", GEN)

    def test_partial_creation_never_reused(self):
        with patch("dashboard.backend.model_profile._write", side_effect=OSError("private-sentinel")):
            with self.assertRaisesRegex(ProfileError, "^profile_storage_denied$"):
                self.stage()
        self.assertTrue(self.bundle.exists())
        self.assertFalse((self.bundle/"complete").exists())
        for action in (lambda: self.profile.load("lab-one", GEN), self.stage,
                       lambda: self.profile.approve("lab-one", GEN)):
            with self.assertRaises(ProfileError):
                action()

    def test_missing_authority_never_recreated(self):
        self.stage()
        db = self.root/"authority/model-approvals.sqlite"
        db.unlink()
        with self.assertRaises(ProfileError):
            self.profile.approve("lab-one", GEN)
        with self.assertRaises(ProfileError):
            ModelProfile.initialize(self.root, "lab-one")
        self.assertFalse(db.exists())

    def test_swapped_authority_and_bound_scope_denied(self):
        self.stage()
        self.profile.approve("lab-one", GEN)
        other = self.parent/"other-root"
        ModelProfile.initialize(other, "lab-one")
        db = self.root/"authority/model-approvals.sqlite"
        db.write_bytes((other/"authority/model-approvals.sqlite").read_bytes())
        with self.assertRaisesRegex(ProfileError, "profile_storage_denied"):
            self.profile.load("lab-one", GEN)

    def test_insecure_symlink_hardlink_and_extra_material_denied(self):
        self.stage()
        key = self.bundle/"ingress/gateway.key"
        value = key.read_bytes()
        key.chmod(0o644)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.chmod(0o600)
        copy = self.parent/"external"
        copy.write_bytes(value)
        copy.chmod(0o600)
        key.unlink()
        key.symlink_to(copy)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.unlink()
        os.link(copy, key)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.unlink()
        copy.rename(key)
        self.assertEqual(self.profile.load("lab-one", GEN), parse(config()))
        (self.bundle/"ingress/unexpected.key").write_bytes(b"sentinel")
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)

    def test_tampered_credential_or_route_denies_approval_emergency_revokes(self):
        cfg = self.stage()
        self.profile.approve("lab-one", GEN)
        token = self.store.issue(cfg, "agent-one")
        key = self.bundle/"gateway/upstream.key"
        key.write_bytes(b"x"*43)
        with self.assertRaisesRegex(ProfileError, "profile_credential_denied"):
            self.profile.load("lab-one", GEN)
        self.profile.revoke_config(cfg)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, self.store).invoke(
            payload(), authorization="Bearer "+token).outcome, "generation_denied")

    def test_cli_only_fixed_status_no_material(self):
        source = self.parent/"input.json"
        source.write_bytes(raw())
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--root",str(self.root),"stage",str(source)]),0)
            self.assertEqual(main(["--root",str(self.root),"verify","lab-one",GEN]),0)
            self.assertEqual(main(["--root",str(self.root),"approve","lab-one",GEN]),0)
            self.assertEqual(main(["--root",str(self.root),"stage",str(source)]),1)
        self.assertEqual([json.loads(s)["status"] for s in out.getvalue().splitlines()],
                         ["ok","ok","ok","denied"])
        self.assertNotIn(str(self.root), out.getvalue())
        self.assertNotIn((self.bundle/"gateway/gateway.key").read_text(), out.getvalue())


class PlatformTests(unittest.TestCase):
    def test_unqualified_acl_fails_closed(self):
        with patch("dashboard.backend.model_profile.os.name", "nt"):
            with self.assertRaisesRegex(ProfileError, "^private_posix_required$"):
                ModelProfile.initialize(None, "lab-one")
