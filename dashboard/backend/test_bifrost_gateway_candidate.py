"""Offline static checks; native launcher and real Docker are separate gates."""
import copy
import json
from pathlib import Path
import unittest

import yaml

from dashboard.backend.bifrost_gateway_config import _render
from dashboard.backend.bifrost_model_http import HEALTH_BYTES, HEALTH_SECONDS
from dashboard.backend.bifrost_model_runtime import GATEWAY_PORT
from dashboard.backend.model_runtime import GATEWAY_IP
from tools import manage_model_deployment

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "services/bifrost-model-gateway"
PLACEHOLDER = "agent-range-fixture-alias-placeholder"


class BifrostCandidateTests(unittest.TestCase):
    def setUp(self):
        self.bifrost = yaml.safe_load((ROOT/"compose.bifrost-model-gateway.candidate.yaml").read_text())
        self.litellm = yaml.safe_load((ROOT/"compose.model-gateway.candidate.yaml").read_text())

    def test_template_parity_with_source_qualified_renderer(self):
        raw = (SERVICE/"config.template.json").read_text()
        self.assertEqual(raw.count(json.dumps(PLACEHOLDER)), 2)
        for alias in (PLACEHOLDER, "fixture-chat", "a"*128, "A0._-"):
            self.assertEqual(json.loads(raw.replace(json.dumps(PLACEHOLDER), json.dumps(alias))),
                             _render(alias))

    def test_same_fixed_network_slots_and_security_boundary(self):
        self.assertEqual(self.bifrost["networks"], self.litellm["networks"])
        self.assertEqual(set(self.bifrost["services"]), set(self.litellm["services"]))
        for name, service in self.bifrost["services"].items():
            # The provider-specific image/health/profile and gateway storage
            # are the only permitted changes from the existing candidate.
            expected = copy.deepcopy(self.litellm["services"][name])
            expected["profiles"] = ["bifrost-model-candidate"]
            if name == "model-gateway":
                expected["build"]["dockerfile"] = "services/bifrost-model-gateway/Dockerfile"
                expected["healthcheck"]["test"] = ["CMD","/agent-range-bifrost","probe"]
                expected["tmpfs"].append(
                    "/app/data:rw,noexec,nosuid,nodev,size=128m,mode=0700,"
                    "uid=${EAS_MODEL_UID:?non-root staged owner required},"
                    "gid=${EAS_MODEL_GID:?staged group required}"
                )
            else:
                expected["build"]["dockerfile"] = "services/bifrost-model-runtime/Dockerfile"
                expected["healthcheck"]["test"][3] = "dashboard.backend.bifrost_model_runtime"
            self.assertEqual(service, expected, name)

    def test_no_default_bifrost_launch_and_fixed_registered_candidate(self):
        default = yaml.safe_load((ROOT/"compose.yaml").read_text())
        self.assertFalse(set(default["services"]) & self.bifrost["services"].keys())
        self.assertEqual(manage_model_deployment.PROFILE, "synthetic-model-candidate")
        self.assertEqual(manage_model_deployment.BIFROST_SPEC, ROOT/"compose.bifrost-model-gateway.candidate.yaml")
        self.assertEqual(manage_model_deployment.BIFROST_PROFILE, "bifrost-model-candidate")
        self.assertNotIn("volumes", self.bifrost)

    def test_immutable_vendor_and_dependency_free_native_launcher(self):
        dockerfile = (SERVICE/"Dockerfile").read_text()
        release = json.loads((ROOT/"infrastructure/model-gateway/bifrost.release.json").read_text())
        self.assertIn("FROM "+release["image"]+"\n", dockerfile)
        self.assertIn("FROM golang:1.27.4-alpine3.24@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS launcher", dockerfile)
        self.assertIn("RUN --network=none CGO_ENABLED=0 GO111MODULE=off GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go build",dockerfile)
        self.assertIn('ENTRYPOINT ["/agent-range-bifrost"]\nCMD []',dockerfile)
        self.assertIn("USER 65532:65532",dockerfile)
        self.assertNotIn("apk add",dockerfile)
        includes = (ROOT/".dockerignore").read_text().splitlines()
        for file in ("Dockerfile","main.go","config.template.json"):
            self.assertIn("!services/bifrost-model-gateway/"+file,includes)
        self.assertNotIn("!services/bifrost-model-gateway/**",includes)

    def test_vendor_listener_and_probe_match_private_transport(self):
        source = (SERVICE/"main.go").read_text()
        self.assertIn(f'http://{GATEWAY_IP}:{GATEWAY_PORT}/health',source)
        self.assertIn(f'"-port", "{GATEWAY_PORT}", "-host", "{GATEWAY_IP}"',source)
        self.assertIn(f'Timeout: {HEALTH_SECONDS} * time.Second',source)
        self.assertIn(f'len(raw) <= {HEALTH_BYTES}',source)
        self.assertIn('syscall.Exec("/app/main"',source)
