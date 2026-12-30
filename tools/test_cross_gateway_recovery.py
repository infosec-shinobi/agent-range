"""H04.5d1: independently observed controlled gateway outage/recovery.

HTTP stand-ins only; not actual vendor process, Docker or host egress tests.
"""
from contextlib import closing
import json
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.test_model_http_ingress import running
from dashboard.backend.test_model_provider import payload
from tools import model_security_comparison as comparison
from tools import test_cross_gateway_authority as gateway


class CrossGatewayRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.db = self.directory / "model-approvals.sqlite"
        self.authority_epoch = secrets.token_hex(16)
        ApprovalStore.initialize(self.directory)

    def read(self, sql, args=()):
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True)) as db:
            return db.execute(sql,args).fetchall()

    def trial(self, failed_provider, healthy_provider):
        affected = gateway.Slot(self,failed_provider,"affected","a"*32,
                                limits={"max_requests":6,"timeout_seconds":1})
        neighbor = gateway.Slot(self,healthy_provider,"neighbor","a"*32,
                                limits={"max_requests":6})
        slots = (affected,neighbor)
        for slot in slots:
            slot.activate()

        def snapshot():
            with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True)) as db:
                db.execute("BEGIN")
                rows = tuple(tuple(db.execute("SELECT * FROM "+table+" ORDER BY 1,2,3").fetchall())
                             for table in ("approvals","identities","policies","usage"))
            effects = tuple((slot.calls(),slot.upstream.request_count()) for slot in slots)
            return rows,effects

        def operation(slot, *, status, reason, dispatch, attempt=1, port=None, scenario=None):
            before = snapshot()
            sample = slot.sample()
            if port is None:
                result_status,raw = slot.invoke(slot.auth)
            else:
                result_status,raw = slot.post(port,"/v1/model/invoke",slot.auth,payload())
            self.assertEqual(result_status,status)
            body = json.loads(raw)
            if status==200:
                self.assertEqual(body["outcome"],"synthetic_response")
                self.assertEqual((body["response"]["input_units"],body["response"]["output_units"]),(5,10))
            else:
                self.assertEqual(body,{"outcome":reason})
            after = snapshot()
            debit = 0 if reason=="budget_denied" else 1
            key=(slot.cfg.scope_id,slot.cfg.generation,"chat")
            expected=tuple(row[:3]+(row[3]+debit,row[4]+15*debit) if row[:3]==key else row
                           for row in before[0][3])
            self.assertTrue(after[0][:3]==before[0][:3] and after[0][3]==expected,
                            "operation changed unrelated authority")
            index=slots.index(slot)
            self.assertEqual(after[1],tuple((a+attempt,b+dispatch) if i==index else (a,b)
                                            for i,(a,b) in enumerate(before[1])))
            if scenario:
                outcome="released" if status==200 else "denied" if debit==0 else "withheld"
                self.assertEqual(comparison.compare_samples(slot.profile,scenario,outcome,sample,
                                                           slot.sample())["status"],"controlled_match")

        # First observe ordinary authorization for both same-generation scopes.
        for slot in slots:
            operation(slot,status=200,reason="synthetic_response",dispatch=1,scenario="authorized")
        failure_mode="error" if failed_provider=="litellm" else "outage"
        invalid_usage="usage" if failed_provider=="litellm" else "wrong_usage"
        # For the first three failures the gateway sees exactly one HTTP
        # attempt, while its independent upstream dispatch count stays fixed.
        # Invalid usage is different: actual work already occurred and must
        # not be misclassified as a zero-work outage or refunded.
        for mode,status,reason,dispatch,case in (
            (failure_mode,502,"gateway_response_denied",0,"outage"),
            ("redirect",502,"gateway_response_denied",0,None),
            ("timeout",504,"gateway_timeout",0,None),
            (invalid_usage,502,"gateway_response_denied",1,None),
        ):
            affected.gateway.mode=mode
            operation(affected,status=status,reason=reason,dispatch=dispatch,scenario=case)
            operation(neighbor,status=200,reason="synthetic_response",dispatch=1,scenario="authorized")

        # Explicit recovery in the same approved generation. Reopen both the
        # store and ingress; the surviving gateway/peer counters are the same
        # instances. The original retained debits still consume the window.
        affected.gateway.mode="normal"
        store,ingress,key,_=gateway.PROVIDERS[failed_provider]
        recovered_port=self.enterContext(running(ingress(
            affected.cfg,store(self.directory),gateway_port=affected.gateway_port,gateway_key=key)))
        operation(affected,status=200,reason="synthetic_response",dispatch=1,
                  port=recovered_port,scenario="recovery")
        operation(neighbor,status=200,reason="synthetic_response",dispatch=1,scenario="authorized")
        operation(affected,status=429,reason="budget_denied",dispatch=0,attempt=0,
                  port=recovered_port,scenario="budget_denied")
        operation(neighbor,status=429,reason="budget_denied",dispatch=0,attempt=0,
                  scenario="budget_denied")
        self.assertEqual(self.read("SELECT scope,generation,requests,tokens FROM usage ORDER BY scope"),
                         [("affected","a"*32,6,90),("neighbor","a"*32,6,90)])
        self.assertEqual(snapshot()[1],((6,3),(6,6)))

    def test_litellm_failure_bifrost_remains_available(self):
        self.trial("litellm","bifrost")

    def test_bifrost_failure_litellm_remains_available(self):
        self.trial("bifrost","litellm")
