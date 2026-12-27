"""Protected provider-specific role staging, with no network or Docker."""
from contextlib import closing, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_http import BifrostApprovalStore, LocalBifrostTransport
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream
from dashboard.backend.model_approval import ApprovalError, ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.test_model_gateway_contract import GEN, config
from dashboard.backend.test_model_provider import payload
from tools.manage_model_profile import main


def raw(**overrides):
    return json.dumps(config("bifrost") | overrides).encode()


@unittest.skipUnless(os.name == "posix", "private POSIX staging required; Windows ACL not qualified")
class BifrostProfileTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.parent / "private"
        self.profile = BifrostModelProfile.initialize(self.root, "lab-one")
        self.lite = ModelProfile(self.root)
        self.bundle = self.root / "bundles" / "lab-one" / GEN
        self.store = BifrostApprovalStore(self.root / "authority")
        for target in ("socket.socket", "socket.getaddrinfo"):
            self.enterContext(patch(target, side_effect=AssertionError("network forbidden")))

    def stage(self):
        return self.profile.stage(raw())

    def test_private_exact_roles_and_transport_key_compatibility(self):
        cfg = self.stage()
        self.assertEqual(self.profile.load("lab-one", GEN), cfg)
        names = {p.name: {f.name for f in p.iterdir()} for p in self.bundle.iterdir() if p.is_dir()}
        self.assertEqual(names, {"ingress": {"route.json", "gateway.key"},
                                 "gateway": {"model.json", "gateway.key", "upstream.key"},
                                 "upstream": {"route.json", "upstream.key"}})
        g = (self.bundle / "ingress/gateway.key").read_bytes()
        u = (self.bundle / "upstream/upstream.key").read_bytes()
        self.assertRegex(g, rb"^sk-bf-[a-f0-9]{48}$")
        self.assertRegex(u, rb"^[A-Za-z0-9_-]{43}$")
        self.assertEqual(g, (self.bundle / "gateway/gateway.key").read_bytes())
        self.assertEqual(u, (self.bundle / "gateway/upstream.key").read_bytes())
        self.assertEqual(json.loads((self.bundle / "gateway/model.json").read_bytes()),
                         {"gateway": "bifrost", "model": "openai/fixture-chat",
                          "upstream_model": "fixture-chat"})
        LocalBifrostTransport(cfg, 12345, g)
        BifrostSyntheticUpstream(cfg, u)
        for path in [self.root, *self.root.rglob("*")]:
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            if path.is_file() and path.name not in ("gateway.key", "upstream.key"):
                self.assertNotIn(g, path.read_bytes())
                self.assertNotIn(u, path.read_bytes())

    def test_stage_is_not_approval_and_explicit_cas_and_shared_history(self):
        # First approve LiteLLM under the root initialized through Bifrost.
        old = self.lite.stage(json.dumps(config()).encode())
        self.lite.approve("lab-one", GEN)
        store = ApprovalStore(self.root / "authority")
        token = store.issue(old, "agent-one")
        store.transition(old, "agent-one", "draft", "active")
        store.policy(old, "agent-one", "chat", True)
        ingress = AuthorizedSyntheticIngress(old, store)
        self.assertEqual(ingress.invoke(payload(), authorization="Bearer " + token).outcome,
                         "synthetic_response")
        new = "b" * 32
        cfg = self.profile.stage(raw(generation=new))
        with self.assertRaisesRegex(ApprovalError, "generation_denied"):
            self.store.issue(cfg, "agent-one")
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.profile.approve("lab-one", new)
        self.profile.approve("lab-one", new, previous=GEN)
        self.assertEqual(ingress.invoke(payload(), authorization="Bearer " + token).outcome,
                         "generation_denied")
        t = self.store.issue(cfg, "agent-one")
        self.store.transition(cfg, "agent-one", "draft", "active")
        self.store.policy(cfg, "agent-one", "chat", True)
        self.store._prepare(cfg, payload(), "Bearer " + t)
        with closing(sqlite3.connect(self.root / "authority/model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT generation,requests,tokens FROM usage ORDER BY generation").fetchall(),
                             [(GEN, 1, 15), (new, 1, 15)])
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.lite.approve("lab-one", GEN, previous=new)
        self.profile.revoke_config(cfg)
        shutil.rmtree(self.bundle.parent / new)
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.profile.stage(raw(generation=new))
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            self.lite.stage(json.dumps(config() | {"generation": new}).encode())

    def test_wrong_provider_same_generation_and_root_reinit_denied(self):
        cfg = self.stage()
        for attempt in (lambda: self.lite.load("lab-one", GEN),
                        lambda: self.lite.approve("lab-one", GEN),
                        lambda: self.lite.stage(json.dumps(config()).encode()),
                        lambda: ModelProfile.initialize(self.root, "lab-one")):
            with self.assertRaises(ProfileError):
                attempt()
        self.profile.approve("lab-one", GEN)
        with self.assertRaises(ProfileError):
            self.lite.revoke_config(cfg)
        self.store.issue(cfg, "agent-one")

    def test_wrong_scope_real_or_qualified_model_denied(self):
        bad = config("bifrost")
        bad["routes"][0]["model"] = "openai/fixture-chat"
        for data in (raw(scope_id="lab-two"), raw(generation="0"*32), raw(gateway="litellm"),
                     json.dumps(bad).encode(), json.dumps(config("bifrost", "commercial")).encode(),
                     json.dumps(config("bifrost", "self_hosted")).encode()):
            with self.assertRaisesRegex(ProfileError, "profile_config_denied"):
                self.profile.stage(data)
        self.assertEqual(list((self.root / "bundles").iterdir()), [])

    def test_corrupted_keys_and_descriptor_emergency_revocation(self):
        cfg = self.stage()
        self.profile.approve("lab-one", GEN)
        key = self.bundle / "ingress/gateway.key"
        original = key.read_bytes()
        for invalid in (b"sk-" + b"a"*43, b"sk-bf-" + b"z"*48, b"sk-bf-" + b"0"*48):
            key.write_bytes(invalid)
            with self.assertRaisesRegex(ProfileError, "profile_credential_denied"):
                self.profile.load("lab-one", GEN)
        key.write_bytes(original)
        (self.bundle / "gateway/model.json").write_bytes(b'{"model":"fixture-chat"}')
        with self.assertRaisesRegex(ProfileError, "profile_config_denied"):
            self.profile.load("lab-one", GEN)
        self.profile.revoke_config(cfg)
        with self.assertRaisesRegex(ApprovalError, "generation_denied"):
            self.store.issue(cfg, "agent-one")

    def test_partial_never_reused(self):
        with patch("dashboard.backend.model_profile._write", side_effect=OSError("private-sentinel")):
            with self.assertRaisesRegex(ProfileError, "^profile_storage_denied$"):
                self.stage()
        self.assertFalse((self.bundle / "complete").exists())
        for attempt in (self.stage, lambda: self.profile.load("lab-one", GEN),
                        lambda: self.lite.stage(json.dumps(config()).encode())):
            with self.assertRaises(ProfileError):
                attempt()

    def test_insecure_files_and_swapped_authority_denied(self):
        self.stage()
        key = self.bundle / "gateway/gateway.key"
        key.chmod(0o644)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.chmod(0o600)
        external = self.parent / "external"
        key.rename(external)
        key.symlink_to(external)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.unlink()
        os.link(external, key)
        with self.assertRaises(ProfileError):
            self.profile.load("lab-one", GEN)
        key.unlink()
        external.rename(key)
        other = self.parent / "other"
        ModelProfile.initialize(other, "lab-one")
        db = self.root / "authority/model-approvals.sqlite"
        db.write_bytes((other / "authority/model-approvals.sqlite").read_bytes())
        with self.assertRaisesRegex(ProfileError, "profile_storage_denied"):
            self.profile.load("lab-one", GEN)

    def test_cli_explicit_selection_and_sanitized_result(self):
        source = self.parent / "input.json"
        source.write_bytes(raw())
        base = ["--root", str(self.root)]
        bf = base + ["--provider", "bifrost"]
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(base + ["stage", str(source)]), 1)
            self.assertEqual(main(bf + ["stage", str(source)]), 0)
            self.assertEqual(main(bf + ["verify", "lab-one", GEN]), 0)
            self.assertEqual(main(base + ["approve", "lab-one", GEN]), 1)
            self.assertEqual(main(bf + ["approve", "lab-one", GEN]), 0)
            self.assertEqual(main(bf + ["revoke-config", str(source)]), 0)
        self.assertEqual([json.loads(s)["status"] for s in out.getvalue().splitlines()],
                         ["denied", "ok", "ok", "denied", "ok", "ok"])
        self.assertNotIn(str(self.root), out.getvalue())
        for key in ("gateway.key", "upstream.key"):
            self.assertNotIn((self.bundle / "gateway" / key).read_text(), out.getvalue())


class BifrostPlatformTests(unittest.TestCase):
    def test_unqualified_acl_fails_closed(self):
        with patch("dashboard.backend.model_profile.os.name", "nt"):
            with self.assertRaisesRegex(ProfileError, "^private_posix_required$"):
                BifrostModelProfile.initialize(None, "lab-one")
