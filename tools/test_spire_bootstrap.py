from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.validate_manifest import ROOT

SPIRE = ROOT / "infrastructure/spire"
BOOTSTRAP = runpy.run_path(str(SPIRE / "bootstrap.py"))["bootstrap"]
TEMPLATE = (SPIRE / "agent.conf").read_text(encoding="utf-8")
BUNDLE = b"-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n"
TOKEN = "822434c7-146a-435e-ae3e-14b8ea320fb2"


class SpireBootstrapTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def test_first_boot_uses_server_bundle_and_one_short_lived_token(self):
        cli = Mock(side_effect=[BUNDLE, b'{"agents":[]}', f'{{"value":"{TOKEN}"}}'.encode()])
        with patch.dict(BOOTSTRAP.__globals__, {"server_command": cli}):
            BOOTSTRAP(self.directory, TEMPLATE)
        self.assertEqual([command.args for command in cli.call_args_list], [
            ("bundle", "show", "-format", "pem"),
            ("agent", "list", "-attestationType", "join_token", "-output", "json"),
            ("token", "generate", "-ttl", "120", "-output", "json"),
        ])
        self.assertEqual((self.directory / "bundle.pem").read_bytes(), BUNDLE)
        config = (self.directory / "agent.conf").read_text(encoding="utf-8")
        self.assertIn(f'join_token = "{TOKEN}"', config)
        self.assertIn('trust_bundle_path = "/run/spire/bootstrap/bundle.pem"', config)
        self.assertNotIn("insecure_bootstrap", config)

    def test_enrolled_agent_reuses_state_without_minting_another_token(self):
        config = self.directory / "agent.conf"
        config.write_text(f'join_token = "{TOKEN}"', encoding="utf-8")
        cli = Mock(side_effect=[BUNDLE, b'{"agents":[{}]}'])
        with patch.dict(BOOTSTRAP.__globals__, {"server_command": cli}):
            BOOTSTRAP(self.directory, TEMPLATE)
        self.assertEqual(cli.call_count, 2)
        self.assertNotIn("join_token =", config.read_text(encoding="utf-8"))

    def test_malformed_server_output_leaves_no_configuration(self):
        for responses in ([b"unexpected bundle"], [BUNDLE, b'{"agents":null}'],
                          [BUNDLE, b'{"agents":[]}', b'{"value":"invalid-token"}']):
            with self.subTest(responses=responses):
                with patch.dict(BOOTSTRAP.__globals__, {"server_command": Mock(side_effect=responses)}):
                    with self.assertRaises(ValueError):
                        BOOTSTRAP(self.directory, TEMPLATE)
                self.assertEqual(list(self.directory.iterdir()), [])
