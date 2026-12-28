"""Actual local budget effects, never a real provider or dispatch."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import hashlib
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalError, ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.real_model_authority import (
    CommittedReservation, RealApprovalStore, ReservationResult, committed_reservation_evidence,
)
from dashboard.backend.real_model_contract import TrustedInputBound
from dashboard.backend.test_model_gateway_contract import GEN, config, parse as parse_config
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_model_provider import payload as synthetic_payload


class RealReservationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.path = self.directory / "model-approvals.sqlite"
        self.synthetic = ApprovalStore.initialize(self.directory)
        self.real = RealApprovalStore(self.directory)
        self.intent = parse(envelope())
        self.raw = payload()
        self.real.upgrade()
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def rows(self, query="SELECT * FROM real_reservations", params=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query, params).fetchall()

    def start(self, intent=None, agent="agent-one", previous=None):
        intent = self.intent if intent is None else intent
        self.real.approve(intent, previous=previous)
        return self.identity(intent, agent)

    def identity(self, intent, agent):
        token = self.real.issue(intent, agent)
        self.real.transition(intent, agent, "draft", "active")
        for route in intent.config.routes:
            if agent in route.agent_ids:
                self.real.policy(intent, agent, route.route_id, True)
        return "Bearer " + token

    def bound(self, intent=None, raw=None, route="chat", units=11):
        return TrustedInputBound((intent or self.intent).binding, route,
                                 hashlib.sha256(raw or self.raw).hexdigest(), "1"*64, units)

    def reserve(self, auth, *, store=None, **kwargs):
        args = dict(intent=self.intent, raw=self.raw, authorization=auth, bound=self.bound())
        return (store or self.real).reserve(**(args | kwargs))

    def test_explicit_upgrade_preserves_v2_approval_and_synthetic_usage(self):
        auth = self.start()
        old = parse_config(config() | {"scope_id":"lab-two"})
        self.synthetic.approve(old)
        token = self.synthetic.issue(old, "agent-one")
        self.synthetic.transition(old, "agent-one", "draft", "active")
        self.synthetic.policy(old, "agent-one", "chat", True)
        runner = AuthorizedSyntheticIngress(old, self.synthetic)
        self.assertEqual(runner.invoke(synthetic_payload(), authorization="Bearer "+token).outcome,
                         "synthetic_response")
        self.assertEqual(self.reserve(auth).reason, "authority_unavailable")
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(2,)])
        before = self.rows("SELECT * FROM usage"), self.rows("SELECT * FROM identities")
        self.real.upgrade_reservations()
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(3,)])
        self.assertEqual((self.rows("SELECT * FROM usage"), self.rows("SELECT * FROM identities")), before)
        self.assertEqual(self.reserve(auth).reason, "reserved")
        self.real.upgrade()
        self.real.upgrade_reservations()
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(runner.invoke(synthetic_payload(), authorization="Bearer "+token).outcome,
                         "synthetic_response")

    def test_exact_ledger_and_sanitized_commit_evidence(self):
        self.real.upgrade_reservations()
        auth = self.start()
        result = self.reserve(auth)
        self.assertEqual(result.reason, "reserved")
        item = result.reservation
        self.assertEqual(self.rows(), [(item.reservation_id,"lab-one",GEN,"chat",self.intent.binding,
            "agent-one",hashlib.sha256(self.raw).hexdigest(),11,7,120)])
        evidence = committed_reservation_evidence(result)
        self.assertEqual(evidence, {"schema_version":1,"event":"real_reservation_commit","outcome":"reserved",
            "budget_state":"reserved","dispatch_state":"not_executed","qualification":"not_assessed",
            "scope_id":"lab-one","generation":GEN,"route_id":"chat","reserved_requests":1,
            "reserved_input_tokens":11,"reserved_output_tokens":7,"reserved_cost_microusd":120})
        for private in (auth.split()[1], "private-prompt-sentinel","model.example.invalid",
                        "secret:model-test","test-chat"):
            self.assertNotIn(private.encode(), self.path.read_bytes())
            self.assertNotIn(private, repr(evidence)+repr(result))
        for private in (item.reservation_id, self.intent.binding, item.plan.request_sha256,"agent-one"):
            self.assertNotIn(private, repr(evidence)+repr(result))
        for bad in (ReservationResult("reserved"), ReservationResult("raw-private-sentinel"),
                    ReservationResult("reserved", CommittedReservation("bad",item.plan)),
                    ReservationResult("reserved", replace(item,plan=replace(item.plan,input_tokens=-1)))):
            self.assertEqual(committed_reservation_evidence(bad)["outcome"],"real_approval_denied")
        self.assertEqual(self.rows("SELECT * FROM usage"), [])

    def test_request_budget_concurrent_multiple_agents(self):
        self.real.upgrade_reservations()
        raw = envelope()
        raw["config"]["routes"][0]["agent_ids"].append("agent-two")
        self.intent = parse(raw)
        a = self.start()
        b = self.identity(self.intent, "agent-two")
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda i: self.reserve(a if i%2 else b,
                store=RealApprovalStore(self.directory)), range(12)))
        self.assertEqual(sum(r.reason=="reserved" for r in results),3)
        self.assertTrue({r.reason for r in results} <= {"reserved","budget_denied","authority_unavailable"})
        self.assertEqual(self.rows("SELECT COUNT(*),SUM(input_tokens+output_tokens),SUM(cost_microusd) FROM real_reservations"),
                         [(3,54,360)])
        self.assertEqual(len({r.reservation.reservation_id for r in results if r.reservation}),3)
        self.assertEqual(self.reserve(a).reason,"budget_denied")

    def test_aggregate_token_budget_exact_boundary_diy(self):
        self.real.upgrade_reservations()
        raw = envelope(upstream="self_hosted")
        raw["config"]["routes"][0]["limits"].update(max_input_tokens=11,max_output_tokens=7,
                                                    max_total_tokens=36,max_requests=10)
        self.intent = parse(raw)
        auth = self.start()
        self.assertEqual([self.reserve(auth).reason for _ in range(3)],
                         ["reserved","reserved","budget_denied"])
        self.assertEqual(self.rows("SELECT COUNT(*),SUM(input_tokens+output_tokens),SUM(cost_microusd) FROM real_reservations"),
                         [(2,36,0)])

    def test_aggregate_cost_exact_boundary_and_no_float(self):
        self.real.upgrade_reservations()
        raw = envelope()
        raw["config"]["routes"][0]["limits"].update(max_cost_cents=1,max_requests=10)
        raw["reviews"][0]["pricing"].update(input_microusd_per_million=0,
            output_microusd_per_million=0,fixed_microusd_per_request=5000)
        self.intent = parse(raw)
        auth = self.start()
        self.assertEqual([self.reserve(auth).reason for _ in range(3)],
                         ["reserved","reserved","budget_denied"])
        self.assertEqual(self.rows("SELECT SUM(cost_microusd) FROM real_reservations"),[(10000,)])

    def test_denied_authority_policy_and_meter_never_inserts(self):
        self.real.upgrade_reservations()
        auth = self.start()
        self.assertEqual(self.reserve(auth, bound=None).reason,"metering_denied")
        self.assertEqual(self.reserve(auth, raw=payload(prompt="changed")).reason,"metering_denied")
        self.assertEqual(self.reserve(auth, raw=payload(stream=True)).reason,"invalid_request")
        self.assertEqual(self.reserve("Bearer "+"x"*43).reason,"identity_or_scope_denied")
        self.real.policy(self.intent,"agent-one","chat",False)
        self.assertEqual(self.reserve(auth).reason,"route_denied")
        self.real.policy(self.intent,"agent-one","chat",True)
        self.real.transition(self.intent,"agent-one","active","suspended")
        self.assertEqual(self.reserve(auth).reason,"identity_or_scope_denied")
        self.real.transition(self.intent,"agent-one","suspended","active")
        with patch("dashboard.backend.model_approval.time.time",return_value=10**12):
            self.assertEqual(self.reserve(auth).reason,"identity_or_scope_denied")
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.reserve(auth).reason,"reserved")
        self.real.revoke(self.intent)
        self.assertEqual(self.reserve(auth).reason,"real_approval_denied")
        self.assertEqual(len(self.rows()),1)

    def test_route_scope_and_generation_isolation(self):
        self.real.upgrade_reservations()
        raw=envelope()
        raw["config"]["routes"].append(raw["config"]["routes"][0]|{"route_id":"other"})
        raw["reviews"].append(raw["reviews"][0]|{"route_id":"other"})
        self.intent=parse(raw)
        auth=self.start()
        for _ in range(3):
            self.assertEqual(self.reserve(auth).reason,"reserved")
        self.assertEqual(self.reserve(auth).reason,"budget_denied")
        other_raw=payload(route_id="other")
        self.assertEqual(self.reserve(auth,raw=other_raw,bound=self.bound(raw=other_raw,route="other")).reason,
                         "reserved")
        scope=envelope()
        scope["config"]["scope_id"]="lab-two"
        other=parse(scope)
        other_auth=self.start(other)
        self.assertEqual(self.reserve(auth,intent=other,bound=self.bound(other)).reason,"identity_or_scope_denied")
        self.assertEqual(self.reserve(other_auth,intent=other,bound=self.bound(other)).reason,"reserved")
        raw["config"]["generation"]="b"*32
        newer=parse(raw)
        new_auth=self.start(newer,previous=GEN)
        self.assertEqual(self.reserve(auth).reason,"real_approval_denied")
        self.assertEqual(self.reserve(auth,intent=newer,bound=self.bound(newer)).reason,"identity_or_scope_denied")
        self.assertEqual(self.reserve(new_auth,intent=newer,bound=self.bound(newer)).reason,"reserved")
        self.assertEqual(len(self.rows()),6)

    def test_insert_failure_and_id_collision_preserve_ledger(self):
        self.real.upgrade_reservations()
        auth=self.start()
        with patch("dashboard.backend.real_model_authority.secrets.token_hex",return_value="a"*32):
            self.assertEqual(self.reserve(auth).reason,"reserved")
            self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TRIGGER abort_reservation BEFORE INSERT ON real_reservations
                BEGIN SELECT RAISE(ABORT,'private-sentinel'); END""")
        self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        self.assertEqual(len(self.rows()),1)

    def test_missing_ledger_downgrade_and_binding_damage_fail_closed(self):
        self.real.upgrade_reservations()
        auth=self.start()
        self.assertEqual(self.reserve(auth).reason,"reserved")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE real_reservations SET binding=?",("f"*64,))
        self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE version SET schema_version=2")
        self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        with self.assertRaisesRegex(ApprovalError,"^authority_unavailable$"):
            self.real.upgrade_reservations()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE version SET schema_version=3")
            db.execute("DROP TABLE real_reservations")
        self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        with self.assertRaisesRegex(ApprovalError,"^authority_unavailable$"):
            self.real.upgrade_reservations()

    def test_concurrent_token_and_cost_caps_independently_limit(self):
        self.real.upgrade_reservations()
        for upstream, scope in (("self_hosted","lab-token"), ("commercial","lab-cost")):
            with self.subTest(upstream=upstream):
                raw=envelope(upstream=upstream)
                raw["config"]["scope_id"]=scope
                limits=raw["config"]["routes"][0]["limits"]
                limits["max_requests"]=20
                if upstream=="self_hosted":
                    limits.update(max_input_tokens=11,max_output_tokens=7,max_total_tokens=36)
                else:
                    limits.update(max_cost_cents=1,max_total_tokens=1000)
                    raw["reviews"][0]["pricing"].update(input_microusd_per_million=0,
                        output_microusd_per_million=0,fixed_microusd_per_request=5000)
                self.intent=parse(raw)
                auth=self.start()
                with ThreadPoolExecutor(max_workers=8) as pool:
                    results=list(pool.map(lambda _:self.reserve(auth,store=RealApprovalStore(self.directory)),range(12)))
                # Lock/sidecar contention is a permitted fail-closed result;
                # it does not guarantee that every racing caller can fill
                # the budget. Independently assert safety under concurrency
                # and exact capacity once contention has ended. Never retry
                # a possibly committed production request.
                committed = sum(r.reason=="reserved" for r in results)
                self.assertGreaterEqual(committed,1)
                self.assertLessEqual(committed,2)
                self.assertTrue({r.reason for r in results} <= {"reserved","budget_denied","authority_unavailable"})
                self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reservations WHERE scope=?",(scope,)),[(committed,)])
                for index in range(2-committed):
                    fresh = payload(prompt=f"independent-capacity-check-{index}")
                    self.assertEqual(self.reserve(auth,raw=fresh,bound=self.bound(raw=fresh)).reason,"reserved")
                extra = payload(prompt="independent-over-cap-check")
                self.assertEqual(self.reserve(auth,raw=extra,bound=self.bound(raw=extra)).reason,"budget_denied")
                self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reservations WHERE scope=?",(scope,)),[(2,)])

    def test_v1_or_missing_database_requires_explicit_upgrade(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()
            store=RealApprovalStore(path)
            with self.assertRaisesRegex(ApprovalError,"^authority_unavailable$"):
                store.upgrade_reservations()
            self.assertFalse((path/"model-approvals.sqlite").exists())
            ApprovalStore.initialize(path)
            with self.assertRaisesRegex(ApprovalError,"^authority_unavailable$"):
                store.upgrade_reservations()
            store.upgrade()
            store.upgrade_reservations()
            self.assertEqual(store.reserve(self.intent,self.raw,authorization="Bearer "+"x"*43,
                                          bound=self.bound()).reason,"real_approval_denied")

    def test_process_exit_after_commit_retains_reservation(self):
        self.real.upgrade_reservations()
        auth=self.start()
        # A separate process exits without any reconciliation or cleanup.
        script = """
import os, sys, hashlib
from pathlib import Path
from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_contract import TrustedInputBound
from dashboard.backend.test_real_model_contract import envelope, parse, payload
intent=parse(envelope())
raw=payload()
bound=TrustedInputBound(intent.binding,'chat',hashlib.sha256(raw).hexdigest(),'1'*64,11)
store=RealApprovalStore(Path(sys.argv[1]))
if sys.argv[2]=='before':
    from contextlib import contextmanager
    original=store._store._transaction
    @contextmanager
    def interrupted():
        with original() as db:
            yield db
            os._exit(0)
    store._store._transaction=interrupted
result=store.reserve(intent,raw,authorization=sys.stdin.read(),bound=bound)
os._exit(0 if result.reason=='reserved' else 1)
"""
        for phase, expected in (("before",0),("after",1)):
            child=subprocess.run([sys.executable,"-c",script,str(self.directory),phase],input=auth,text=True,
                cwd=Path(__file__).resolve().parents[2],capture_output=True,timeout=15)
            self.assertEqual(child.returncode,0)
            self.assertEqual(len(self.rows()),expected)
        store=RealApprovalStore(self.directory)
        self.assertEqual(self.reserve(auth,store=store).reason,"reserved")
        self.assertEqual(self.reserve(auth,store=store).reason,"reserved")
        self.assertEqual(self.reserve(auth,store=store).reason,"budget_denied")


if __name__ == "__main__":
    unittest.main()
