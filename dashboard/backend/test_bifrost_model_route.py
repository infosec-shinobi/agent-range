"""Independent H04.3a metadata and Bifrost private upstream fixtures."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream, bifrost_synthetic_route
from dashboard.backend.model_approval import _valid_config
from dashboard.backend.model_provider import FixtureError
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream
from dashboard.backend.test_model_gateway_contract import config, parse
from dashboard.backend import test_synthetic_model_upstream as shared


class BifrostSyntheticHTTPTests(shared.SyntheticUpstreamHTTPTests):
    upstream_factory = BifrostSyntheticUpstream
    gateway = "bifrost"

    def test_provider_prefix_only_at_gateway_boundary(self):
        route = bifrost_synthetic_route(parse(config(gateway=self.gateway)))
        before = self.app.request_count()
        self.denied(400, shared.body(model=route.gateway_model))
        self.denied(400, shared.body(model="anthropic/fixture-chat"))
        status, result = self.call(shared.body(model=route.upstream_model))
        self.assertEqual(status, 200)
        self.assertEqual(result["model"], route.upstream_model)
        self.assertEqual(self.app.request_count(), before + 1)

    def test_vendor_health_is_not_the_private_upstream_probe(self):
        self.denied(404, path="/health", method="GET")


class BifrostRouteTests(unittest.TestCase):
    def test_host_mapping_and_no_network(self):
        raw = config(gateway="bifrost")
        raw["routes"][0]["model"] = "fixture.v2_1-chat"
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            route = bifrost_synthetic_route(parse(raw))
            self.assertEqual(route.upstream_model, "fixture.v2_1-chat")
            self.assertEqual(route.gateway_model, "openai/fixture.v2_1-chat")
            self.assertNotIn(route.upstream_model, repr(route))
            self.assertEqual(BifrostSyntheticUpstream(parse(raw), shared.KEY).request_count(), 0)

    def test_explicit_synthetic_only_and_narrow_alias(self):
        for raw in (config("none"), config(), config("bifrost", "commercial"),
                    config("bifrost", "self_hosted"),
                    config("bifrost") | {"generation": "0" * 32}):
            with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
                BifrostSyntheticUpstream(parse(raw), shared.KEY)
        for alias in ("openai/fixture-chat", "anthropic/fixture-chat", "fixture:latest", "a/b"):
            raw = config("bifrost")
            raw["routes"][0]["model"] = alias
            with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
                bifrost_synthetic_route(parse(raw))
        raw = config("bifrost")
        raw["routes"].append(dict(raw["routes"][0], route_id="other"))
        with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
            BifrostSyntheticUpstream(parse(raw), shared.KEY)

    def test_existing_litellm_ingress_remains_closed_to_bifrost(self):
        cfg = parse(config("bifrost"))
        self.assertFalse(_valid_config(cfg))
        with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
            SyntheticUpstream(cfg, shared.KEY)
        for key in (b"", b"short", b"\n" * 32, "not-bytes", b"x" * 129):
            with self.assertRaisesRegex(FixtureError, "^invalid_service_credential$"):
                BifrostSyntheticUpstream(cfg, key)

    def test_pinned_metadata_does_not_claim_provenance_or_runtime_qualification(self):
        pin = json.loads((Path(__file__).resolve().parents[2] /
                          "infrastructure/model-gateway/bifrost.release.json").read_text())
        self.assertEqual(pin["version"], "2.9.2")
        self.assertEqual(pin["image"], f"docker.io/maximhq/bifrost:v{pin['version']}@{pin['index_digest']}")
        self.assertRegex(pin["source_commit"], r"^[a-f0-9]{40}$")
        self.assertRegex(pin["index_digest"], r"^sha256:[a-f0-9]{64}$")
        self.assertEqual(set(pin["platforms"]), {"linux/amd64", "linux/arm64"})
        for platform in pin["platforms"].values():
            self.assertEqual(set(platform), {"manifest_digest", "config_digest"})
            for digest in platform.values():
                self.assertRegex(digest, r"^sha256:[a-f0-9]{64}$")
        self.assertEqual(pin["declared_user"], "1000:0")
        self.assertEqual(pin["declared_ports_tcp"], [8080])
        self.assertEqual(pin["declared_volumes"], ["/app/data"])
        self.assertEqual(pin["declared_health_path"], "/health")
        self.assertEqual(pin["qualification"], "metadata_only")
        self.assertEqual(pin["signature_verification"], {"status": "not_verified"})


if __name__ == "__main__":
    unittest.main()
