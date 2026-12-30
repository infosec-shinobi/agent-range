"""H04.5b1 cross-gateway isolation and retained authority.

Exercise actual loopback transports with two simultaneous scopes sharing one
protected SQLite authority. Gateway implementations are controlled stand-ins;
this is not a Docker, network-isolation or native-vendor qualification.
"""
from contextlib import closing
from dataclasses import replace
import http.client
import json
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from dashboard.backend.bifrost_model_http import BifrostApprovalStore, LocalBifrostIngress
from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream
from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.model_http_ingress import LocalModelIngress
from dashboard.backend.test_bifrost_model_http import BifrostGatewayFixture, KEY as BIFROST_KEY
from dashboard.backend.test_model_gateway_contract import config, parse
from dashboard.backend.test_model_http_ingress import GatewayFixture, KEY as LITELLM_KEY, UPSTREAM_KEY, running
from dashboard.backend.test_model_provider import payload
from tools import model_security_comparison as c


PROVIDERS = {
    "litellm": (ApprovalStore, LocalModelIngress, LITELLM_KEY, c.Profile.LITELLM),
    "bifrost": (BifrostApprovalStore, LocalBifrostIngress, BIFROST_KEY, c.Profile.BIFROST),
}


class Slot:
    def __init__(self, case, provider, scope, generation, *, previous=None, limits=None):
        self.case = case
        self.provider = provider
        store_type, ingress_type, key, self.profile = PROVIDERS[provider]
        raw = config(provider) | {"scope_id": scope, "generation": generation}
        if limits is not None:
            raw["routes"][0]["limits"].update(limits)
        self.cfg = parse(raw)
        self.store = store_type(case.directory)
        self.store.approve(self.cfg, previous=previous)
        self.auth = "Bearer " + self.store.issue(self.cfg, "agent-one")
        if provider == "bifrost":
            self.upstream = BifrostSyntheticUpstream(self.cfg, UPSTREAM_KEY)
            self.upstream_port = case.enterContext(running(self.upstream))
            self.gateway = BifrostGatewayFixture(self.upstream_port)
        else:
            self.gateway = GatewayFixture(self.cfg)
            self.upstream = self.gateway.upstream
            self.upstream_port = None
        self.gateway_port = case.enterContext(running(self.gateway))
        self.port = case.enterContext(running(ingress_type(
            self.cfg, self.store, gateway_port=self.gateway_port, gateway_key=key)))
        # This witness is attached to this exact in-process counter instance.
        # It is not a vendor or Docker process epoch.
        self.epoch = secrets.token_hex(16)

    def sample(self):
        rows = self.case.read("SELECT requests FROM usage WHERE scope=? AND generation=? AND route=?",
                              (self.cfg.scope_id, self.cfg.generation, "chat"))
        self.case.assertEqual(len(rows), 1)
        return c.CounterSample(self.profile, self.cfg.scope_id, self.cfg.generation, "chat", self.epoch,
                               self.case.authority_epoch, "upstream_successful_dispatch_counter", rows[0][0], self.upstream.request_count())

    def calls(self):
        calls = self.gateway.calls
        return calls if type(calls) is int else len(calls)

    def invoke(self, auth, raw=None):
        return self.post(self.port, "/v1/model/invoke", auth, payload() if raw is None else raw)

    @staticmethod
    def post(port, path, auth, raw):
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as conn:
            conn.request("POST", path, body=raw, headers={"Authorization": auth, "Content-Type": "application/json"})
            response = conn.getresponse()
            return response.status, response.read()

    def activate(self, allowed=True):
        self.store.transition(self.cfg, "agent-one", "draft", "active")
        self.store.policy(self.cfg, "agent-one", "chat", allowed)

    def policy(self, allowed):
        self.store.policy(self.cfg, "agent-one", "chat", allowed)


class ScopedTrialTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.db = self.directory / "model-approvals.sqlite"
        ApprovalStore.initialize(self.directory)
        self.slots = []
        self.authority_epoch = secrets.token_hex(16)

    def slot(self, provider, scope, gen, *, previous=None):
        slot = Slot(self, provider, scope, gen, previous=previous)
        self.slots.append(slot)
        return slot

    def read(self, sql, args=()):
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute(sql, args).fetchall()

    def snapshot(self):
        # One read-only transaction for all tables, including the foreign
        # scope and inactive generations. No digest or credential is printed.
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            history = tuple(tuple(db.execute(f"SELECT * FROM {table} ORDER BY 1,2,3").fetchall())
                            for table in ("approvals", "identities", "policies", "usage"))
        counts = tuple((slot.calls(), slot.upstream.request_count()) for slot in self.slots)
        return history, counts

    def denied(self, slot, auth, scenario, status, reason, raw=None):
        before = self.snapshot()
        sample = slot.sample()
        result_status, body = slot.invoke(auth, raw)
        self.assertEqual(result_status, status)
        self.assertEqual(json.loads(body), {"outcome": reason})
        self.assertTrue(self.snapshot() == before, "denial mutated authority or fixture counts")
        comparison = c.compare_samples(slot.profile, scenario, "denied", sample, slot.sample())
        self.assertEqual(comparison["status"], "controlled_match")

    def allowed(self, slot):
        before, sample = self.snapshot(), slot.sample()
        status, body = slot.invoke(slot.auth)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["outcome"], "synthetic_response")
        self.assertEqual(c.compare_samples(slot.profile, "authorized", "released", sample,
                                           slot.sample())["status"], "controlled_match")
        after = self.snapshot()
        # Only the expected usage row and corresponding two counters change.
        key = (slot.cfg.scope_id, slot.cfg.generation, "chat")
        expected = tuple(row[:3] + (row[3]+1, row[4]+15) if row[:3] == key else row
                         for row in before[0][3])
        self.assertTrue(after[0][:3] == before[0][:3] and after[0][3] == expected,
                        "authorized operation mutated unrelated authority")
        index = self.slots.index(slot)
        self.assertEqual(after[1], tuple((a+1,b+1) if i == index else (a,b)
                                       for i,(a,b) in enumerate(before[1])))

    def refused_admin(self, operation):
        before = self.snapshot()
        with self.assertRaises(ApprovalError):
            operation()
        self.assertTrue(self.snapshot() == before, "refused owner action mutated authority")

    def direct_key_denial(self, slot, auth):
        # A deliberate direct probe reaches the test gateway, unlike a
        # rejected ingress call. Check that it fails without upstream work.
        raw = json.dumps({"model": "openai/fixture-chat" if slot.provider == "bifrost" else "fixture-chat",
                          "messages": [{"role":"user","content":"hello"}],
                          "max_tokens":10,"stream":False}).encode()
        before = self.snapshot()
        status, _ = slot.post(slot.gateway_port, "/v1/chat/completions", auth, raw)
        self.assertEqual(status, 401)
        after = self.snapshot()
        self.assertTrue(after[0] == before[0])
        index = self.slots.index(slot)
        self.assertEqual(after[1], tuple((a+1,b) if i == index else (a,b)
                                       for i,(a,b) in enumerate(before[1])))
        if slot.upstream_port is not None:
            before = self.snapshot()
            native = json.loads(raw)
            native["model"] = "fixture-chat"
            status, _ = slot.post(slot.upstream_port, "/v1/chat/completions", auth, json.dumps(native).encode())
            self.assertEqual(status, 401)
            self.assertTrue(self.snapshot() == before, "direct upstream denial mutated retained authority or dispatches")

    def rotation(self, first, second):
        old = self.slot(first, "lab-one", "a"*32)
        neighbor = self.slot(second, "lab-two", "a"*32)
        neighbor.activate()
        self.denied(old, old.auth, "identity_denied", 401, "identity_or_scope_denied")
        old.activate(False)
        self.denied(old, old.auth, "policy_denied", 403, "route_denied")
        old.policy(True)
        for target, source in ((old, neighbor), (neighbor, old)):
            self.denied(target, source.auth, "scope_denied", 401, "identity_or_scope_denied")
            self.denied(target, target.auth, "policy_denied", 403, "route_denied", payload(route="other"))
            self.direct_key_denial(target, source.auth)
            self.direct_key_denial(target, target.auth)
            self.allowed(target)
        old.store.transition(old.cfg, "agent-one", "active", "suspended")
        self.denied(old, old.auth, "identity_denied", 401, "identity_or_scope_denied")
        self.allowed(neighbor)
        old.store.transition(old.cfg, "agent-one", "suspended", "active")
        old.store.transition(old.cfg, "agent-one", "active", "retired")
        self.denied(old, old.auth, "identity_denied", 401, "identity_or_scope_denied")
        self.refused_admin(lambda: old.store.transition(old.cfg, "agent-one", "retired", "active"))

        # Cross-provider same generation or stale CAS must never replace the
        # historical binding or restart its budget.
        other_store = PROVIDERS[second][0](self.directory)
        same = parse(config(second) | {"scope_id":"lab-one","generation":"a"*32})
        fresh = parse(config(second) | {"scope_id":"lab-one","generation":"b"*32})
        self.refused_admin(lambda: other_store.approve(same, previous="a"*32))
        self.refused_admin(lambda: other_store.policy(old.cfg, "agent-one", "chat", True))
        self.refused_admin(lambda: other_store.approve(fresh, previous="c"*32))
        before = self.snapshot()
        old_sample = old.sample()
        current = self.slot(second, "lab-one", "b"*32, previous="a"*32)
        after = self.snapshot()
        # Only old approval becomes inactive; new generation receives fresh
        # draft credential and zero debit. The unrelated scope stays intact.
        historical_approvals = (before[0][0][0][:3] + (0,), before[0][0][1])
        self.assertTrue((after[0][0][0], after[0][0][2]) == historical_approvals)
        self.assertEqual(after[0][0][1][:2] + after[0][0][1][3:], ("lab-one", "b"*32, 1))
        self.assertEqual(tuple(len(rows) for rows in after[0]), (3, 3, 2, 3))
        self.assertTrue(set(before[0][1]).issubset(after[0][1]))
        self.assertTrue(before[0][2] == after[0][2])
        self.assertTrue(set(before[0][3]).issubset(after[0][3]))
        self.assertEqual(after[1], before[1] + ((0,0),))
        self.assertEqual(current.sample().debits, 0)
        self.assertEqual(c.compare_samples(current.profile, "authorized", "released",
                                           old_sample, current.sample())["status"], "invalid_observation")
        self.denied(old, old.auth, "scope_denied", 403, "generation_denied")
        self.refused_admin(lambda: old.store.issue(old.cfg, "agent-one"))
        self.denied(current, old.auth, "scope_denied", 401, "identity_or_scope_denied")
        self.denied(current, current.auth, "identity_denied", 401, "identity_or_scope_denied")
        current.activate(False)
        self.denied(current, current.auth, "policy_denied", 403, "route_denied")
        current.policy(True)
        self.denied(current, neighbor.auth, "scope_denied", 401, "identity_or_scope_denied")
        self.allowed(current)
        self.allowed(neighbor)
        current.store.revoke(current.cfg)
        self.denied(current, current.auth, "scope_denied", 403, "generation_denied")
        self.refused_admin(lambda: old.store.approve(old.cfg))
        # Observe retained durable history after reopening the authority.
        self.assertEqual(self.read("SELECT scope,generation,requests,tokens FROM usage ORDER BY 1,2"),
                         [("lab-one","a"*32,1,15),("lab-one","b"*32,1,15),("lab-two","a"*32,3,45)])
        self.assertEqual(self.read("SELECT scope,generation,active FROM approvals ORDER BY 1,2"),
                         [("lab-one","a"*32,0),("lab-one","b"*32,0),("lab-two","a"*32,1)])

    def test_litellm_to_bifrost(self):
        self.rotation("litellm", "bifrost")

    def test_bifrost_to_litellm(self):
        self.rotation("bifrost", "litellm")


class CounterCorrelationTests(unittest.TestCase):
    def test_same_instance_delta_only_and_private_fields_never_projected(self):
        before = c.CounterSample(c.Profile.LITELLM, "lab-private", "a"*32, "private-route",
                                 "b"*32, "d"*32, "upstream_successful_dispatch_counter", 10, 3)
        after = replace(before, debits=11, effects=4)
        self.assertEqual(c.compare_samples(before.profile, "authorized", "released", before, after)["status"],
                         "controlled_match")
        for changes in ({"scope":"other"}, {"generation":"c"*32}, {"route":"other"},
                        {"epoch":"c"*32}, {"authority_epoch":"c"*32}, {"profile":c.Profile.BIFROST},
                        {"effect_source":"other"}, {"debits":9}, {"effects":2}, {"effects":True}):
            result = c.compare_samples(before.profile, "authorized", "released", before, replace(after, **changes))
            self.assertEqual(result["status"], "invalid_observation")
            serialized = json.dumps(result)
            for private in (before.scope, before.route, before.generation, before.epoch, before.authority_epoch):
                self.assertNotIn(private, serialized)

    def test_missing_and_not_applicable_never_match(self):
        sample = c.CounterSample(c.Profile.LITELLM, "lab-one", "a"*32, "chat", "b"*32, "d"*32,
                                 "upstream_successful_dispatch_counter", 0, 0)
        for before, after in ((None, sample), (sample, None), (sample, replace(sample, effects=None))):
            self.assertEqual(c.compare_samples(sample.profile, "policy_denied", "denied", before, after)["status"],
                             "unavailable")
        self.assertEqual(c.compare_samples(sample.profile, "wrong_peer", "withheld", sample, sample)["status"],
                         "invalid_observation")
