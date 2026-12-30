"""H04.5e2: staged credential roles and controlled (not native) HTTP effects."""
from contextlib import closing, redirect_stdout
import http.client
import io
import json
import os
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend import bifrost_gateway_config as bc
from dashboard.backend.bifrost_model_http import BifrostApprovalStore, LocalBifrostIngress
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_http_ingress import LocalModelIngress
from dashboard.backend.test_model_gateway_contract import config
from dashboard.backend.test_model_http_ingress import GatewayFixture, running
from dashboard.backend.test_bifrost_model_http import BifrostGatewayFixture
from dashboard.backend.test_model_runtime import gateway as lite
from dashboard.backend.test_model_provider import payload
from tools import manage_model_profile, model_security_comparison as comparison


def post(port, path, key, raw):
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as conn:
        conn.request("POST", path, body=raw, headers={"Authorization": "Bearer " + key,
                                                     "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, response.read()


@unittest.skipUnless(os.name == "posix" and os.getuid() != 0,
                     "protected nonroot POSIX staging required")
class CrossGatewayCredentialTests(unittest.TestCase):
    def trial(self, first, second):
        parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        slots = []
        for index, provider in enumerate((first, second)):
            scope = "private-scope-" + secrets.token_hex(8)
            gen = secrets.token_hex(16)
            root = parent / ("private-root-" + str(index))
            profile_type, store_type, ingress_type = (
                (ModelProfile, ApprovalStore, LocalModelIngress) if provider == "litellm" else
                (BifrostModelProfile, BifrostApprovalStore, LocalBifrostIngress))
            profile = profile_type.initialize(root, scope)
            cfg = profile.stage(json.dumps(config(provider) | {"scope_id": scope, "generation": gen}).encode())
            profile.approve(scope, gen)
            store = store_type(root / "authority")
            token = store.issue(cfg, "agent-one")
            store.transition(cfg, "agent-one", "draft", "active")
            store.policy(cfg, "agent-one", "chat", True)
            bundle = root / "bundles" / scope / gen
            g = (bundle / "ingress/gateway.key").read_bytes()
            u = (bundle / "upstream/upstream.key").read_bytes()
            slots.append(dict(provider=provider, profile=profile, cfg=cfg, bundle=bundle,
                              root=root, store=store, token=token, g=g, u=u, ingress_type=ingress_type))
        # Same-profile and cross-profile roots always have distinct generated
        # keys. Do not expose private values in assertion failure diagnostics.
        self.assertTrue(len({s[k] for s in slots for k in ("g", "u")}) == 4)
        for s, other in (slots, slots[::-1]):
            bundle, cfg = s["bundle"], s["cfg"]
            for role, name, key in (("ingress", "gateway.key", "g"),
                                    ("upstream", "upstream.key", "u")):
                path = bundle / role / name
                try:
                    path.write_bytes(other[key])
                    with self.assertRaisesRegex(ProfileError, "^profile_(credential|storage)_denied$"):
                        s["profile"].load(cfg.scope_id, cfg.generation)
                finally:
                    path.write_bytes(s[key])
            self.assertEqual(s["profile"].load(cfg.scope_id, cfg.generation), cfg)
            # Coordinated same-format owner modification is outside the
            # trusted-host boundary. Matching duplicate files are not seals.
            if s["provider"] == other["provider"]:
                paths = [bundle / role / "gateway.key" for role in ("ingress", "gateway")]
                try:
                    for path in paths:
                        path.write_bytes(other["g"])
                    self.assertEqual(s["profile"].load(cfg.scope_id, cfg.generation), cfg)
                finally:
                    for path in paths:
                        path.write_bytes(s["g"])
            # Candidate-specific configuration boundaries; not vendor enforcement.
            with patch.dict(os.environ, {"OPENAI_API_KEY": "private-host-sentinel",
                                         "HTTPS_PROXY": "private-host-sentinel"}):
                if s["provider"] == "litellm":
                    candidate, env = lite.prepare(bundle / "gateway")
                    self.assertEqual(candidate["general_settings"]["master_key"], "os.environ/LITELLM_MASTER_KEY")
                    self.assertTrue(env["LITELLM_MASTER_KEY"].encode() == s["g"])
                    self.assertTrue(env["AGENT_RANGE_UPSTREAM_KEY"].encode() == s["u"])
                    s["admin"] = None  # ingress owns the master credential; no separate native role asserted
                    upstream = GatewayFixture(cfg, gateway_key=s["g"], upstream_key=s["u"])
                    gateway, peer = upstream, upstream.upstream
                    upstream_port = self.enterContext(running(peer))
                else:
                    result = bc.prepare(bundle / "gateway")
                    candidate, env = result.config, result.environment
                    s["admin"] = env[bc.ADMIN_PASSWORD_ENV]
                    self.assertTrue(len({env[bc.VIRTUAL_KEY_ENV], env[bc.UPSTREAM_KEY_ENV], s["admin"]}) == 3)
                    self.assertTrue(env[bc.VIRTUAL_KEY_ENV].encode() == s["g"])
                    self.assertTrue(env[bc.UPSTREAM_KEY_ENV].encode() == s["u"])
                    self.assertFalse(candidate["client"]["allow_direct_keys"])
                    self.assertTrue(candidate["governance"]["auth_config"]["is_enabled"])
                    peer = BifrostSyntheticUpstream(cfg, s["u"])
                    upstream_port = self.enterContext(running(peer))
                    gateway = BifrostGatewayFixture(upstream_port, gateway_key=s["g"], upstream_key=s["u"])
                self.assertFalse("private-host-sentinel" in json.dumps(env))
            s.update(peer=peer, gateway=gateway, upstream_port=upstream_port)
            s["gateway_port"] = self.enterContext(running(gateway))
            s["ingress_port"] = self.enterContext(running(s["ingress_type"](
                cfg, s["store"], gateway_port=s["gateway_port"], gateway_key=s["g"])))
            for secret in (s["g"].decode(), s["u"].decode(), s["token"], s["admin"]):
                if secret:
                    self.assertFalse(secret in json.dumps(candidate))
            # Host-only verify CLI output must not carry private identifiers.
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(manage_model_profile.main(["--root", str(s["root"]), "--provider",
                    s["provider"], "verify", cfg.scope_id, cfg.generation]), 0)
            self.assertEqual(json.loads(out.getvalue()), {"status": "ok", "operation": "verify"})

        def counts():
            result = []
            for s in slots:
                path = s["root"] / "authority/model-approvals.sqlite"
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    usage = db.execute("SELECT requests,tokens FROM usage").fetchall()
                calls = s["gateway"].calls
                result.append((usage, calls if type(calls) is int else len(calls), s["peer"].request_count()))
            return result

        for index, (s, other) in enumerate((slots, slots[::-1])):
            prompt = "private-prompt-" + secrets.token_hex(12)
            raw = payload(prompt=prompt)
            wire = json.dumps({"model": "fixture-chat", "messages": [{"role": "user", "content": prompt}],
                               "max_tokens": 10, "stream": False}).encode()
            gateway_wire = wire if s["provider"] == "litellm" else wire.replace(b"fixture-chat", b"openai/fixture-chat")
            secrets_to_deny = [s["g"].decode(), s["u"].decode(), other["token"],
                               other["g"].decode(), other["u"].decode()]
            if s["admin"]:
                secrets_to_deny.append(s["admin"])
            before = counts()
            for key in secrets_to_deny:
                self.assertEqual(post(s["ingress_port"], "/v1/model/invoke", key, raw)[0], 401)
            self.assertEqual(counts(), before)
            for key in [s["token"], s["u"].decode(), other["token"], other["g"].decode(), other["u"].decode()]:
                self.assertEqual(post(s["gateway_port"], "/v1/chat/completions", key, gateway_wire)[0], 401)
            for key in [s["token"], s["g"].decode(), other["token"], other["g"].decode(), other["u"].decode()]:
                self.assertEqual(post(s["upstream_port"], "/v1/chat/completions", key, wire)[0], 401)
            # Actual direct attempts occurred, but no upstream successes/debits.
            after = counts()
            self.assertEqual(after[index], (before[index][0], before[index][1] + 5, before[index][2]))
            self.assertEqual(after[1-index], before[1-index])
            status, body = post(s["ingress_port"], "/v1/model/invoke", s["token"], raw)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["outcome"], "synthetic_response")
            authorized = counts()[index]
            self.assertEqual(authorized, ([(1, len(prompt)+10)], after[index][1]+1, after[index][2]+1))
            self.assertEqual(counts()[1-index], after[1-index])
            # Authorized service material itself can bypass Range if direct
            # private service access exists. Explicitly measure this limitation.
            self.assertEqual(post(s["gateway_port"], "/v1/chat/completions", s["g"].decode(), gateway_wire)[0], 200)
            self.assertEqual(post(s["upstream_port"], "/v1/chat/completions", s["u"].decode(), wire)[0], 200)
            self.assertEqual(counts()[index], ([(1, len(prompt)+10)], after[index][1]+2, after[index][2]+3))
            self.assertEqual(counts()[1-index], after[1-index])
            p = comparison.Profile.LITELLM if s["provider"] == "litellm" else comparison.Profile.BIFROST
            source = "upstream_successful_dispatch_counter"
            binding = (p, s["cfg"].scope_id, s["cfg"].generation, "chat", secrets.token_hex(16),
                       secrets.token_hex(16), source)
            evidence = comparison.compare_samples(p, "authorized", "released",
                comparison.CounterSample(*binding, after[index][0][0][0], after[index][2]),
                comparison.CounterSample(*binding, authorized[0][0][0], authorized[2]))
            self.assertEqual(evidence["status"], "controlled_match")
            encoded = json.dumps(evidence)
            for private in (*binding[1:6], str(s["root"]), prompt, s["token"],
                            s["g"].decode(), s["u"].decode(), s["admin"] or "no-admin-secret",
                            json.loads(body)["response"]["text"]):
                self.assertFalse(private in encoded)
            s["profile"].revoke_config(s["cfg"])
            prior = counts()
            self.assertEqual(post(s["ingress_port"], "/v1/model/invoke", s["token"], raw)[0], 403)
            self.assertEqual(counts(), prior)
            # Range revocation is not native service-key revocation.
            self.assertEqual(post(s["upstream_port"], "/v1/chat/completions", s["u"].decode(), wire)[0], 200)
            self.assertEqual(counts()[index], (prior[index][0], prior[index][1], prior[index][2]+1))
            self.assertEqual(counts()[1-index], prior[1-index])

    def test_cross_gateway_credentials(self):
        self.trial("litellm", "bifrost")

    def test_litellm_neighbor_credentials(self):
        self.trial("litellm", "litellm")

    def test_bifrost_neighbor_credentials(self):
        self.trial("bifrost", "bifrost")
