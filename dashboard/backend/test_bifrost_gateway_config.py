"""Host-only exact candidate config rendering; no vendor or model execution."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_gateway_config import (
    ADMIN_PASSWORD_ENV, PROVIDER_KEY_ID, UPSTREAM_KEY_ENV, VIRTUAL_KEY_ENV,
    VIRTUAL_KEY_ID, _render, prepare,
)
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools.check_bifrost_vendor_schema import check, main


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0,
                     "non-root private POSIX role storage required")
class BifrostGatewayConfigTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.parent / "profile"
        self.profile = BifrostModelProfile.initialize(self.root, "lab-one")
        self.profile.stage(json.dumps(config("bifrost")).encode())
        self.role = self.root/"bundles"/"lab-one"/GEN/"gateway"
        for target in ("socket.socket", "socket.getaddrinfo"):
            self.enterContext(patch(target, side_effect=AssertionError("network forbidden")))

    def test_exact_synthetic_route_and_scoped_keys(self):
        candidate = prepare(self.role)
        cfg = candidate.config
        self.assertEqual(cfg["version"], 2)
        self.assertEqual(cfg["source_of_truth"], "config.json")
        self.assertEqual(set(cfg["providers"]), {"openai"})
        provider = cfg["providers"]["openai"]
        self.assertEqual(provider["keys"], [{"id":PROVIDER_KEY_ID, "name":"synthetic-upstream",
            "value":"env."+UPSTREAM_KEY_ENV, "models":["fixture-chat"],
            "weight":1, "enabled":True, "use_for_batch_api":False}])
        self.assertEqual(provider["network_config"], {"base_url":"http://172.29.252.19:8000",
            "allow_private_network":True,"max_retries":0,"default_request_timeout_in_seconds":15,
            "insecure_skip_verify":False})
        self.assertEqual(provider["on_client_disconnect"], {"unary":"cancel","stream":"cancel"})
        governance = cfg["governance"]
        self.assertEqual(governance["virtual_keys"], [{"id":VIRTUAL_KEY_ID,
            "name":"synthetic-ingress","value":"env."+VIRTUAL_KEY_ENV,
            "is_active":True,"allow_all_providers":False,"disable_content_logging":True,
            "provider_configs":[{"provider":"openai","allowed_models":["fixture-chat"],
                                 "key_ids":[PROVIDER_KEY_ID],"weight":1}]}])
        self.assertNotEqual(PROVIDER_KEY_ID,VIRTUAL_KEY_ID)
        self.assertTrue(cfg["client"]["enforce_auth_on_inference"])
        self.assertFalse(cfg["client"]["allow_direct_keys"])
        self.assertEqual(governance["routing_rules"], [])
        self.assertEqual(governance["auth_config"], {"admin_username":"agentrange-admin",
            "admin_password":"env."+ADMIN_PASSWORD_ENV,"is_enabled":True,
            "disable_auth_on_inference":False})
        self.assertEqual(candidate.environment[VIRTUAL_KEY_ENV],(self.role/"gateway.key").read_text())
        self.assertEqual(candidate.environment[UPSTREAM_KEY_ENV],(self.role/"upstream.key").read_text())

    def test_ephemeral_storage_and_no_external_catalog_or_log_config(self):
        cfg = prepare(self.role).config
        self.assertEqual(cfg["config_store"], {"enabled":True,"type":"sqlite",
                                                "config":{"path":"/app/data/config.db"}})
        self.assertEqual(cfg["logs_store"], {"enabled":False})
        self.assertEqual(cfg["vector_store"], {"enabled":False})
        self.assertEqual(cfg["plugins"], [])
        self.assertEqual(cfg["mcp"], {"client_configs":[],"virtual_mcps":[],"tool_groups":[]})
        client = cfg["client"]
        for key in ("enable_logging","retain_content_in_object_storage",
                    "allow_per_request_content_storage_override","allow_per_request_raw_override",
                    "dump_errors_in_console_logs","disable_db_pings_in_health","bifrost_mcp_allow_writes"):
            self.assertIs(client[key],False)
        self.assertTrue(client["disable_content_logging"])
        self.assertTrue(client["mcp_disable_auto_tool_inject"])
        self.assertEqual(client["logging_headers"], [])
        for key in ("store_raw_request_response","send_back_raw_request","send_back_raw_response"):
            self.assertFalse(cfg["providers"]["openai"][key])
        self.assertEqual(cfg["framework"]["pricing"], {"pricing_url":"file:///app/data/pricing.json",
            "model_parameters_url":"file:///app/data/model-parameters.json",
            "mcp_library_url":"file:///app/data/mcp-library.json","mcp_library_sync_interval":0,
            "live_models_sync_interval":0,"openapi_url":"openapi.json"})

    def test_distinct_secret_material_no_inheritance_or_persistence(self):
        before = {p.name:p.read_bytes() for p in self.role.iterdir()}
        with patch.dict(os.environ, {"OPENAI_API_KEY":"private-sentinel","HTTPS_PROXY":"private-sentinel",
                      ADMIN_PASSWORD_ENV:"private-sentinel","BIFROST_SETUP_TOKEN":"private-sentinel",
                      "DATABASE_URL":"private-sentinel"}):
            first, second = prepare(self.role), prepare(self.role)
        self.assertEqual(set(first.environment), {VIRTUAL_KEY_ENV,UPSTREAM_KEY_ENV,ADMIN_PASSWORD_ENV,
                                                 "HOME","TMPDIR"})
        self.assertRegex(first.environment[ADMIN_PASSWORD_ENV],r"^[A-Za-z0-9_-]{43}$")
        self.assertNotEqual(first.environment[ADMIN_PASSWORD_ENV],second.environment[ADMIN_PASSWORD_ENV])
        self.assertEqual(len({first.environment[k] for k in
                             (VIRTUAL_KEY_ENV,UPSTREAM_KEY_ENV,ADMIN_PASSWORD_ENV)}),3)
        rendered = json.dumps(first.config)
        for k in (VIRTUAL_KEY_ENV,UPSTREAM_KEY_ENV,ADMIN_PASSWORD_ENV):
            self.assertNotIn(first.environment[k],rendered)
            self.assertNotIn(first.environment[k],repr(first))
        self.assertNotIn("private-sentinel",repr(first))
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.role.iterdir()})
        with patch("dashboard.backend.bifrost_gateway_config.secrets.token_urlsafe",
                   return_value=first.environment[UPSTREAM_KEY_ENV]):
            with self.assertRaisesRegex(ProfileError,"runtime_credential_denied"):
                prepare(self.role)

    def test_tampered_descriptor_denied_without_input_disclosure(self):
        path=self.role/"model.json"
        original=path.read_bytes()
        for raw in (original+b" ",b'{"gateway":"bifrost","model":"openai/private-sentinel","upstream_model":"fixture-chat"}',
                    b'{"gateway":"bifrost","model":"openai/a/b","upstream_model":"a/b"}',
                    b'{"gateway":"bifrost","gateway":"bifrost","model":"openai/fixture-chat","upstream_model":"fixture-chat"}',
                    b'{"gateway":"litellm","model":"fixture-chat","upstream_model":"fixture-chat"}',
                    b'{"gateway":"bifrost","model":"openai/fixture-chat","upstream_model":"fixture-chat","url":"https://example.invalid"}'):
            path.write_bytes(raw)
            with self.assertRaisesRegex(ProfileError,"^runtime_model_denied$"):
                prepare(self.role)
        path.write_bytes(original)
        self.assertEqual(prepare(self.role).config["providers"]["openai"]["keys"][0]["models"],["fixture-chat"])

    def test_wrong_provider_role_extra_material_and_credentials_denied(self):
        newer="b"*32
        ModelProfile(self.root).stage(json.dumps(config() | {"generation":newer}).encode())
        for role in (self.role.parent/"ingress",self.role.parent/"upstream",
                     self.role.parent.parent/newer/"gateway"):
            with self.assertRaises(ProfileError):
                prepare(role)
        extra=self.role/"extra"
        extra.write_text("private-sentinel")
        with self.assertRaisesRegex(ProfileError,"runtime_role_denied"):
            prepare(self.role)
        extra.unlink()
        (self.role/"gateway.key").write_bytes(b"sk-"+b"a"*43)
        with self.assertRaisesRegex(ProfileError,"runtime_credential_denied"):
            prepare(self.role)

    def test_insecure_symlink_and_hardlink_denied(self):
        key=self.role/"upstream.key"
        key.chmod(0o644)
        with self.assertRaises(ProfileError):
            prepare(self.role)
        key.chmod(0o600)
        external=self.parent/"external"
        key.rename(external)
        key.symlink_to(external)
        with self.assertRaises(ProfileError):
            prepare(self.role)
        key.unlink()
        os.link(external,key)
        with self.assertRaises(ProfileError):
            prepare(self.role)

    def test_maximum_alias_accepted_without_truncation(self):
        obj=config("bifrost")
        obj["generation"]="c"*32
        alias="a"*128
        obj["routes"][0]["model"]=alias
        self.profile.stage(json.dumps(obj).encode())
        cfg=prepare(self.role.parent.parent/("c"*32)/"gateway").config
        self.assertEqual(cfg["providers"]["openai"]["keys"][0]["models"],[alias])
        self.assertEqual(cfg["governance"]["virtual_keys"][0]["provider_configs"][0]["allowed_models"],[alias])


class BifrostSchemaCheckTests(unittest.TestCase):
    def test_wrong_schema_digest_and_sanitized_cli(self):
        path=Path(self.enterContext(TemporaryDirectory()))/"private-sentinel.json"
        path.write_text('{"type":"object"}')
        self.assertFalse(check(path))
        out=StringIO()
        with redirect_stdout(out):
            self.assertEqual(main([str(path)]),1)
        self.assertEqual(json.loads(out.getvalue()),{"status":"denied","check":"pinned_bifrost_config_schema"})
        self.assertNotIn("private-sentinel",out.getvalue())

    def test_offline_schema_validation_not_only_hash(self):
        path=Path(self.enterContext(TemporaryDirectory()))/"schema.json"
        for obj,expected in (({"type":"object","required":["providers"]},True),
                             ({"type":"object","required":["missing"]},False)):
            data=json.dumps(obj).encode()
            path.write_bytes(data)
            with patch("tools.check_bifrost_vendor_schema.SCHEMA_SHA256",
                       hashlib.sha256(data).hexdigest()):
                self.assertEqual(check(path),expected)

    def test_native_windows_denied(self):
        for alias in ("openai/fixture-chat", "*", "https://example.invalid", None):
            with self.assertRaisesRegex(ProfileError, "runtime_model_denied"):
                _render(alias)
        with patch("dashboard.backend.bifrost_gateway_config.os.name","nt"):
            with self.assertRaisesRegex(ProfileError,"private_nonroot_required"):
                prepare(None)
