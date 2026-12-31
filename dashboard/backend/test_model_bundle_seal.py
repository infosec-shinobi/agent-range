"""Explicit generation-bound staging; no deployment or provider effects."""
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

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools.manage_model_profile import main


def raw(provider, generation=GEN):
    return json.dumps(config(provider) | {"generation": generation}).encode()


@unittest.skipUnless(os.name == "posix", "private POSIX staging required")
class BundleSealTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        for target in ("socket.socket", "socket.getaddrinfo"):
            self.enterContext(patch(target, side_effect=AssertionError("network forbidden")))

    def profile(self, provider, name=None):
        cls = ModelProfile if provider == "litellm" else BifrostModelProfile
        root = self.parent / (name or provider)
        return cls.initialize(root, "lab-one")

    def test_fresh_both_providers_and_no_approval(self):
        for provider in ("litellm", "bifrost"):
            with self.subTest(provider=provider):
                p = self.profile(provider)
                cfg = p.stage_sealed(raw(provider))
                self.assertEqual(type(p)(p._root).load_sealed("lab-one", GEN), cfg)
                self.assertEqual(p.load("lab-one", GEN), cfg)
                with self.assertRaisesRegex(ValueError, "generation_denied"):
                    p._store(p._authority).issue(cfg, "agent-one")
                bundle = p._path("lab-one", GEN)
                with closing(sqlite3.connect(p._authority / "model-approvals.sqlite")) as db:
                    row = db.execute("SELECT version,provider,commitment FROM profile_bundle_seals").fetchone()
                    self.assertEqual(row[:2], (1, provider))
                    self.assertRegex(row[2], r"^[0-9a-f]{64}$")
                    self.assertEqual(db.execute("SELECT * FROM usage").fetchall(), [])
                for filename in ("gateway.key", "upstream.key"):
                    self.assertNotIn((bundle / "gateway" / filename).read_bytes(),
                                     (p._authority / "model-approvals.sqlite").read_bytes())
                self.assertEqual({x.name for x in p._authority.iterdir()}, {"model-approvals.sqlite"})
                self.assertEqual({x.name for x in bundle.iterdir()},
                                 {"ingress", "gateway", "upstream", "complete"})

    def test_paired_substitution_denied_both_providers(self):
        for provider in ("litellm", "bifrost"):
            p = self.profile(provider)
            p.stage_sealed(raw(provider))
            bundle = p._path("lab-one", GEN)
            for file, roles, replacement in (
                ("gateway.key", ("ingress", "gateway"), p._new_gateway_key()),
                ("upstream.key", ("gateway", "upstream"), b"Z" * 43),
            ):
                original = (bundle / roles[0] / file).read_bytes()
                for role in roles:
                    (bundle / role / file).write_bytes(replacement)
                p.load("lab-one", GEN)  # legacy consistency alone still passes
                with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
                    p.load_sealed("lab-one", GEN)
                for role in roles:
                    (bundle / role / file).write_bytes(original)
                p.load_sealed("lab-one", GEN)

    def test_legacy_not_adopted_and_approved_history_not_restaged(self):
        p = self.profile("litellm")
        p.stage(raw("litellm"))
        with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
            p.load_sealed("lab-one", GEN)
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            p.stage_sealed(raw("litellm"))
        p.approve("lab-one", GEN)
        shutil.rmtree(p._path("lab-one", GEN))
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            p.stage_sealed(raw("litellm"))

    def test_interruption_reservation_blocks_both_staging_paths(self):
        p = self.profile("litellm")
        with patch.object(p, "_write_material", side_effect=OSError("interrupted")):
            with self.assertRaises(ProfileError):
                p.stage_sealed(raw("litellm"))
        p = ModelProfile(p._root)
        with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
            p.load_sealed("lab-one", GEN)
        for stage in (p.stage, p.stage_sealed):
            with self.assertRaisesRegex(ProfileError, "generation_conflict"):
                stage(raw("litellm"))
        with closing(sqlite3.connect(p._authority / "model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT commitment FROM profile_bundle_seals").fetchall(), [(None,)])

    def test_no_completion_marker_on_interrupted_publish(self):
        p = self.profile("litellm")
        from dashboard.backend import model_profile
        original = model_profile._write
        def fail_marker(path, data):
            if path.name == "complete":
                raise OSError("interrupted")
            original(path, data)
        with patch.object(model_profile, "_write", side_effect=fail_marker):
            with self.assertRaises(ProfileError):
                p.stage_sealed(raw("litellm"))
        for load in (p.load, p.load_sealed):
            with self.assertRaises(ProfileError):
                load("lab-one", GEN)
        shutil.rmtree(p._path("lab-one", GEN))
        with self.assertRaisesRegex(ProfileError, "generation_conflict"):
            p.stage_sealed(raw("litellm"))

    def test_foreign_same_generation_bundle_and_new_generation_keys(self):
        p = self.profile("litellm")
        peer = self.profile("litellm", "peer")
        p.stage_sealed(raw("litellm"))
        peer.stage_sealed(raw("litellm"))
        bundle = p._path("lab-one", GEN)
        shutil.rmtree(bundle)
        shutil.copytree(peer._path("lab-one", GEN), bundle)
        p.load("lab-one", GEN)
        with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
            p.load_sealed("lab-one", GEN)
        new = "b" * 32
        p.stage_sealed(raw("litellm", new))
        p.load_sealed("lab-one", new)
        self.assertNotEqual((bundle / "gateway/gateway.key").read_bytes(),
                            (p._path("lab-one", new) / "gateway/gateway.key").read_bytes())

    def test_invalid_or_missing_commitment_denies(self):
        p = self.profile("litellm")
        p.stage_sealed(raw("litellm"))
        with closing(sqlite3.connect(p._authority / "model-approvals.sqlite")) as db, db:
            db.execute("UPDATE profile_bundle_seals SET version=2")
        with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
            p.load_sealed("lab-one", GEN)
        with closing(sqlite3.connect(p._authority / "model-approvals.sqlite")) as db, db:
            db.execute("DELETE FROM profile_bundle_seals")
        with self.assertRaisesRegex(ProfileError, "profile_seal_denied"):
            p.load_sealed("lab-one", GEN)

    def test_cli_closed_output(self):
        p = self.profile("bifrost")
        source = self.parent / "config.json"
        source.write_bytes(raw("bifrost"))
        args = ["--root", str(p._root), "--provider", "bifrost"]
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(args + ["stage-sealed", str(source)]), 0)
            self.assertEqual(main(args + ["verify-sealed", "lab-one", GEN]), 0)
            self.assertEqual(main(args + ["stage-sealed", str(source)]), 1)
        self.assertEqual([json.loads(line) for line in output.getvalue().splitlines()], [
            {"status": "ok", "operation": "stage-sealed"},
            {"status": "ok", "operation": "verify-sealed"},
            {"status": "denied", "reason": "generation_conflict"},
        ])


class BundleSealPlatformTests(unittest.TestCase):
    def test_unsupported_platform_denies_before_io(self):
        for cls in (ModelProfile, BifrostModelProfile):
            p = cls(Path("."))
            with patch("dashboard.backend.model_profile.os.name", "nt"):
                with self.assertRaisesRegex(ProfileError, "private_posix_required"):
                    p.stage_sealed(b"invalid")
                with self.assertRaisesRegex(ProfileError, "private_posix_required"):
                    p.load_sealed("lab-one", GEN)
