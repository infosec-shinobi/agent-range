"""Controlled byte-unit budget trials, not native metering or vendor qualification."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_gateway_contract import RoutePolicyDecision, TrustedAgent
from dashboard.backend.model_provider import FIXTURE_TEXT, FixtureError, SyntheticBudget, SyntheticModelRunner
from dashboard.backend.test_model_gateway_contract import config, parse
from dashboard.backend.test_model_http_ingress import running
from dashboard.backend.test_model_provider import payload
from tools import test_cross_gateway_authority as gateway


# 10 multibyte codepoints = 20 UTF-8 bytes, plus 40 reserved output
# bytes. Actual fixed response is shorter, but no refund is permitted.
RAW = payload(prompt="é" * 10, limit=40)
DEBIT = 60
REQUEST_LIMIT = dict(max_input_tokens=80, max_output_tokens=40,
                     max_requests=2, max_total_tokens=360)
BYTE_LIMIT = dict(max_input_tokens=80, max_output_tokens=40,
                  max_requests=8, max_total_tokens=120)


def parallel(operations):
    """Release all callers together without serializing admission in the test."""
    barrier = Barrier(len(operations), timeout=10)

    def invoke(operation):
        barrier.wait()
        return operation()

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        return list(pool.map(invoke, operations))


def read(path, sql):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(sql).fetchall()


class CrossSyntheticBudgetTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.db = self.directory / "model-approvals.sqlite"

    def gateway_trial(self, request_provider, byte_provider):
        ApprovalStore.initialize(self.directory)
        request = gateway.Slot(self, request_provider, "request-window", "a" * 32,
                               limits=REQUEST_LIMIT)
        byte = gateway.Slot(self, byte_provider, "byte-window", "a" * 32,
                            limits=BYTE_LIMIT)
        for slot in (request, byte):
            slot.activate()

        def usage():
            return read(self.db, "SELECT scope, requests, tokens FROM usage ORDER BY scope")

        def effects():
            return tuple((s.calls(), s.upstream.request_count()) for s in (request, byte))

        self.assertEqual(usage(), [("byte-window", 0, 0), ("request-window", 0, 0)])
        self.assertEqual(effects(), ((0, 0), (0, 0)))
        # A real SQLite writer lock prevents admission, not only dispatch.
        with closing(sqlite3.connect(self.db)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            status, body = request.invoke(request.auth, RAW)
            self.assertEqual((status, json.loads(body)), (503, {"outcome": "authority_unavailable"}))
            lock.rollback()
        self.assertEqual(usage(), [("byte-window", 0, 0), ("request-window", 0, 0)])
        self.assertEqual(effects(), ((0, 0), (0, 0)))

        calls = [lambda s=s: s.invoke(s.auth, RAW) for s in (request, byte) for _ in range(4)]
        results = parallel(calls)
        for batch in (results[:4], results[4:]):
            self.assertEqual(Counter(status for status, _ in batch), {200: 2, 429: 2})
            for status, body in batch:
                doc = json.loads(body)
                if status == 200:
                    self.assertEqual(doc["outcome"], "synthetic_response")
                    self.assertEqual(doc["response"]["input_units"], 20)
                    self.assertEqual(doc["response"]["output_units"], len(FIXTURE_TEXT))
                else:
                    self.assertEqual(doc, {"outcome": "budget_denied"})
        self.assertEqual(usage(), [("byte-window", 2, 2 * DEBIT), ("request-window", 2, 2 * DEBIT)])
        self.assertEqual(effects(), ((2, 2), (2, 2)))

        # Fresh ingress and store instances use the exact existing generation
        # and surviving fixture counters. Even a minimum-size request denies.
        for slot in (request, byte):
            store_type, ingress_type, key, _ = gateway.PROVIDERS[slot.provider]
            reopened = self.enterContext(running(ingress_type(
                slot.cfg, store_type(self.directory), gateway_port=slot.gateway_port, gateway_key=key)))
            status, body = slot.post(reopened, "/v1/model/invoke", slot.auth, payload(prompt="a", limit=1))
            self.assertEqual((status, json.loads(body)), (429, {"outcome": "budget_denied"}))
        self.assertEqual(usage(), [("byte-window", 2, 2 * DEBIT), ("request-window", 2, 2 * DEBIT)])
        self.assertEqual(effects(), ((2, 2), (2, 2)))

    def test_litellm_request_bifrost_bytes(self):
        self.gateway_trial("litellm", "bifrost")

    def test_bifrost_request_litellm_bytes(self):
        self.gateway_trial("bifrost", "litellm")

    def test_offline_fixture_same_byte_and_request_bounds(self):
        with (patch("socket.socket", side_effect=AssertionError("unexpected network")),
              patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS"))):
            for limits, name in ((REQUEST_LIMIT, "requests"), (BYTE_LIMIT, "bytes")):
                raw = config()
                raw["routes"][0]["limits"].update(limits)
                cfg = parse(raw)
                path = self.directory / (name + ".sqlite")
                SyntheticBudget.provision(path, cfg)
                agent = TrustedAgent(cfg.scope_id, cfg.generation, "agent-one", True)
                decision = RoutePolicyDecision(cfg.scope_id, cfg.generation, "agent-one", "chat", True)
                runners = [SyntheticModelRunner(cfg, path) for _ in range(4)]

                def invoke(runner):
                    return runner.invoke(RAW, agent=agent, decision=decision)

                results = parallel([lambda r=r: invoke(r) for r in runners])
                self.assertEqual(Counter(result.outcome for result in results),
                                 {"synthetic_response": 2, "budget_denied": 2})
                for result in results:
                    if result.response is not None:
                        self.assertEqual((result.response.input_tokens, result.response.output_tokens),
                                         (20, len(FIXTURE_TEXT)))
                self.assertEqual(sum(r.request_count("chat") for r in runners), 2)
                self.assertEqual(read(path, "SELECT requests,tokens FROM usage"), [(2, 2 * DEBIT)])
                reopened = SyntheticModelRunner(cfg, path)
                self.assertEqual(reopened.invoke(payload(prompt="a", limit=1), agent=agent,
                                                 decision=decision).outcome, "budget_denied")
                self.assertEqual(reopened.request_count("chat"), 0)
                with self.assertRaises(FixtureError):
                    SyntheticBudget.provision(path, cfg)
                self.assertEqual(read(path, "SELECT requests,tokens FROM usage"), [(2, 2 * DEBIT)])
