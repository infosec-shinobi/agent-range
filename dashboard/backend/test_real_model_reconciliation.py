"""Local settlement effects only; no provider receipts or external inference."""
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

from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.real_model_authority import (
    RealApprovalStore, ReconciliationResult, TrustedUsage, reconciliation_evidence,
)
from dashboard.backend.real_model_contract import TrustedInputBound
from dashboard.backend.test_real_model_contract import envelope, parse, payload


class RealReconciliationTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name).resolve()
        self.path=self.directory/"model-approvals.sqlite"
        ApprovalStore.initialize(self.directory)
        self.store=RealApprovalStore(self.directory)
        self.store.upgrade()
        self.store.upgrade_reservations()
        self.intent=parse(envelope())
        self.raw=payload()
        for target in ("socket.socket","socket.getaddrinfo"):
            p=patch(target,side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def rows(self, query="SELECT * FROM real_reconciliations", params=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query,params).fetchall()

    def activate(self,intent=None,previous=None):
        intent=self.intent if intent is None else intent
        self.store.approve(intent,previous=previous)
        token=self.store.issue(intent,"agent-one")
        self.store.transition(intent,"agent-one","draft","active")
        self.store.policy(intent,"agent-one","chat",True)
        return "Bearer "+token

    def reserve(self,auth,intent=None,store=None):
        intent=self.intent if intent is None else intent
        bound=TrustedInputBound(intent.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,11)
        return (store or self.store).reserve(intent,self.raw,authorization=auth,bound=bound)

    def receipt(self,item,**overrides):
        return TrustedUsage(**(dict(reservation_id=item.reservation_id,approval_binding=item.plan.approval_binding,
            request_sha256=item.plan.request_sha256,meter_review_sha256="1"*64,pricing_review_sha256="2"*64,
            input_tokens=5,output_tokens=2,cost_microusd=0)|overrides))

    def start(self):
        self.store.upgrade_reconciliation()
        auth=self.activate()
        result=self.reserve(auth)
        self.assertEqual(result.reason,"reserved")
        return auth,result.reservation

    def test_explicit_migration_preserves_v3_reservations(self):
        auth=self.activate()
        item=self.reserve(auth).reservation
        before=self.rows("SELECT * FROM real_reservations")
        self.assertEqual(self.store.reconcile(self.intent,item).reason,"authority_unavailable")
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(3,)])
        self.store.upgrade_reconciliation()
        self.store.upgrade_reconciliation()
        self.store.upgrade_reservations()
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(4,)])
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),before)
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.store.reconcile(self.intent,item).reason,"usage_retained")

    def test_uncertainty_retains_then_exact_receipt_releases_only_tokens_and_cost(self):
        auth,item=self.start()
        original=self.rows("SELECT * FROM real_reservations")
        held=self.store.reconcile(self.intent,item)
        self.assertEqual((held.reason,held.charged_input_tokens,held.charged_output_tokens,
                          held.charged_cost_microusd),("usage_retained",11,7,120))
        settled=self.store.reconcile(self.intent,item,usage=self.receipt(item))
        # 5*3 rounds to 20; 2*10=20; fixed 1 rounds to 10.
        self.assertEqual((settled.reason,settled.charged_input_tokens,settled.charged_output_tokens,
                          settled.charged_cost_microusd),("usage_reconciled",5,2,50))
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),original)
        self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item)),settled)
        self.assertEqual(self.store.reconcile(self.intent,item),settled)
        self.assertEqual([self.reserve(auth).reason for _ in range(3)],
                         ["reserved","reserved","budget_denied"])
        self.assertEqual(len(self.rows("SELECT * FROM real_reservations")),3)

    def test_actual_aggregate_capacity_released_by_settlement(self):
        self.store.upgrade_reconciliation()
        raw=envelope()
        raw["config"]["routes"][0]["limits"].update(max_input_tokens=11,max_output_tokens=7,
            max_total_tokens=18,max_requests=3)
        self.intent=parse(raw)
        auth=self.activate()
        item=self.reserve(auth).reservation
        self.assertEqual(self.reserve(auth).reason,"budget_denied")
        self.store.reconcile(self.intent,item,usage=self.receipt(item))
        # First charge 7 tokens; another reservation needs 18. Reduce
        # requested output and trusted input for a smaller authorized call.
        small=payload(max_output_tokens=2)
        bound=TrustedInputBound(self.intent.binding,"chat",hashlib.sha256(small).hexdigest(),"1"*64,5)
        result=self.store.reserve(self.intent,small,authorization=auth,bound=bound)
        self.assertEqual(result.reason,"reserved")
        self.assertEqual(self.store.reserve(self.intent,small,authorization=auth,bound=bound).reason,"budget_denied")

    def test_cost_capacity_release_is_exact_and_request_count_never_refunded(self):
        self.store.upgrade_reconciliation()
        raw=envelope()
        raw["config"]["routes"][0]["limits"].update(max_cost_cents=1,max_requests=3)
        raw["reviews"][0]["pricing"].update(input_microusd_per_million=1_000_000_000,
            output_microusd_per_million=0,fixed_microusd_per_request=0)
        self.intent=parse(raw)
        auth=self.activate()
        def reserve_units(n):
            bound=TrustedInputBound(self.intent.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,n)
            return self.store.reserve(self.intent,self.raw,authorization=auth,bound=bound)
        item=reserve_units(10).reservation
        self.assertEqual(reserve_units(1).reason,"budget_denied")
        result=self.store.reconcile(self.intent,item,usage=self.receipt(item,input_tokens=2))
        self.assertEqual(result.charged_cost_microusd,2000)
        self.assertEqual(reserve_units(8).reason,"reserved")
        self.assertEqual(reserve_units(1).reason,"budget_denied")

    def test_process_exit_before_and_after_settlement_commit(self):
        _,item=self.start()
        script="""
import hashlib,os,sys
from contextlib import contextmanager
from pathlib import Path
from dashboard.backend.real_model_authority import RealApprovalStore, CommittedReservation, TrustedUsage
from dashboard.backend.real_model_contract import ReservationPlan
from dashboard.backend.test_real_model_contract import envelope,parse,payload
intent=parse(envelope())
plan=ReservationPlan(intent.config.scope_id,intent.config.generation,'chat',intent.binding,
    'agent-one',hashlib.sha256(payload()).hexdigest(),1,11,7,120)
item=CommittedReservation(sys.stdin.read(),plan)
usage=TrustedUsage(item.reservation_id,intent.binding,plan.request_sha256,'1'*64,'2'*64,5,2,0)
store=RealApprovalStore(Path(sys.argv[1]))
if sys.argv[2]=='before':
    original=store._store._transaction
    @contextmanager
    def interrupted():
        with original() as db:
            yield db
            row=db.execute('SELECT state FROM real_reconciliations').fetchone()
            os._exit(0 if row==('settled',) else 2)
    store._store._transaction=interrupted
result=store.reconcile(intent,item,usage=usage)
os._exit(0 if result.reason=='usage_reconciled' else 1)
"""
        for phase,expected in (("before",0),("after",1)):
            child=subprocess.run([sys.executable,"-c",script,str(self.directory),phase],
                input=item.reservation_id,text=True,capture_output=True,timeout=15,
                cwd=Path(__file__).resolve().parents[2])
            self.assertEqual(child.returncode,0)
            self.assertEqual(len(self.rows()),expected)
        reopened=RealApprovalStore(self.directory)
        self.assertEqual(reopened.reconcile(self.intent,item,usage=self.receipt(item)).reason,"usage_reconciled")
        self.assertEqual(len(self.rows()),1)

    def test_cost_uses_larger_reviewed_tariff_and_reported_bound(self):
        auth,item=self.start()
        result=self.store.reconcile(self.intent,item,usage=self.receipt(item,cost_microusd=90))
        self.assertEqual((result.reason,result.charged_cost_microusd),("usage_reconciled",90))
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [(5,2,90)])

    def test_overage_scope_hold_persists_across_rotation_and_reopen(self):
        auth,item=self.start()
        result=self.store.reconcile(self.intent,item,usage=self.receipt(item,input_tokens=12))
        self.assertEqual(result.reason,"usage_incident")
        self.assertGreaterEqual(result.charged_input_tokens,12)
        self.assertGreaterEqual(result.charged_cost_microusd,120)
        self.assertEqual(self.reserve(auth).reason,"usage_incident")
        self.store=RealApprovalStore(self.directory)
        self.assertEqual(self.reserve(auth).reason,"usage_incident")
        raw=envelope();raw["config"]["generation"]="b"*32
        newer=parse(raw)
        new_auth=self.activate(newer,previous=self.intent.config.generation)
        self.assertEqual(self.reserve(new_auth,newer).reason,"usage_incident")
        raw["config"]["scope_id"]="lab-two"
        other=parse(raw)
        other_auth=self.activate(other)
        self.assertEqual(self.reserve(other_auth,other).reason,"reserved")
        self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item)).reason,"usage_incident")

    def test_cost_and_output_overages_and_oversized_reports(self):
        self.store.upgrade_reconciliation()
        for i,change in enumerate(({"cost_microusd":121},{"output_tokens":8},{"input_tokens":10**100})):
            raw=envelope();raw["config"]["scope_id"]=f"lab-{i}"
            intent=parse(raw)
            auth=self.activate(intent)
            item=self.reserve(auth,intent).reservation
            result=self.store.reconcile(intent,item,usage=self.receipt(item,**change))
            self.assertEqual(result.reason,"usage_incident")
            self.assertEqual(self.reserve(auth,intent).reason,"usage_incident")

    def test_conflicting_exact_receipt_is_incident_not_second_refund(self):
        auth,item=self.start()
        self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item)).reason,"usage_reconciled")
        result=self.store.reconcile(self.intent,item,usage=self.receipt(item,input_tokens=4))
        self.assertEqual((result.reason,result.charged_input_tokens,result.charged_output_tokens,
                          result.charged_cost_microusd),("usage_incident",11,7,120))
        self.assertEqual(self.reserve(auth).reason,"usage_incident")

    def test_forged_or_malformed_usage_and_reservations_denied(self):
        auth,item=self.start()
        for change in ({"reservation_id":"f"*32},{"approval_binding":"f"*64},{"request_sha256":"f"*64},
                       {"meter_review_sha256":"f"*64},{"pricing_review_sha256":"f"*64},
                       {"input_tokens":True},{"input_tokens":0},{"output_tokens":-1},{"cost_microusd":1.5}):
            self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item,**change)).reason,
                             "reconciliation_denied")
        forged=replace(item,plan=replace(item.plan,input_tokens=10))
        self.assertEqual(self.store.reconcile(self.intent,forged,usage=self.receipt(forged)).reason,
                         "reconciliation_denied")
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.store.reconcile(self.intent,item).reason,"usage_retained")

    def test_historical_reconciliation_after_revocation_and_rotation(self):
        auth,item=self.start()
        self.store.revoke(self.intent)
        raw=envelope();raw["config"]["generation"]="b"*32
        newer=parse(raw)
        new_auth=self.activate(newer)
        self.assertEqual(self.store.reconcile(newer,item,usage=self.receipt(item)).reason,"reconciliation_denied")
        self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item)).reason,"usage_reconciled")
        self.assertEqual(self.reserve(auth).reason,"real_approval_denied")
        self.assertEqual(self.reserve(new_auth,newer).reason,"reserved")

    def test_concurrent_duplicates_and_conflict_are_serialized(self):
        auth,item=self.start()
        def settle(i):
            store=RealApprovalStore(self.directory)
            return store.reconcile(self.intent,item,usage=self.receipt(item,input_tokens=5 if i<6 else 6)).reason
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes=list(pool.map(settle,range(12)))
        self.assertIn("usage_incident",outcomes)
        self.assertTrue(set(outcomes)<={"usage_reconciled","usage_incident","authority_unavailable"})
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("incident",11,7,120)])
        self.assertEqual(self.reserve(auth).reason,"usage_incident")

    def test_failed_settlement_write_and_schema_damage_fail_closed(self):
        auth,item=self.start()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TRIGGER abort_settle BEFORE INSERT ON real_reconciliations
                BEGIN SELECT RAISE(ABORT,'private-sentinel'); END""")
        self.assertEqual(self.store.reconcile(self.intent,item,usage=self.receipt(item)).reason,"authority_unavailable")
        self.assertEqual(self.rows(),[])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DROP TRIGGER abort_settle")
            db.execute("UPDATE version SET schema_version=3")
        self.assertEqual(self.reserve(auth).reason,"authority_unavailable")
        with self.assertRaisesRegex(ApprovalError,"^authority_unavailable$"):
            self.store.upgrade_reconciliation()

    def test_sanitized_evidence_is_not_provider_qualification(self):
        _,item=self.start()
        result=self.store.reconcile(self.intent,item,usage=self.receipt(item))
        evidence=reconciliation_evidence(result)
        self.assertEqual(evidence,{"schema_version":1,"event":"real_usage_reconciliation","outcome":"usage_reconciled",
            "budget_state":"reconciled","dispatch_state":"not_assessed","qualification":"not_assessed",
            "scope_id":"lab-one","generation":item.plan.generation,"route_id":"chat","charged_requests":1,
            "charged_input_tokens":5,"charged_output_tokens":2,"charged_cost_microusd":50})
        for private in (item.reservation_id,item.plan.approval_binding,item.plan.request_sha256,
                        "agent-one","private-prompt-sentinel","secret:model-test","model.example.invalid"):
            self.assertNotIn(private,repr(result)+repr(evidence))
        self.assertEqual(reconciliation_evidence(ReconciliationResult("usage_reconciled"))["outcome"],
                         "reconciliation_denied")
        self.assertEqual(reconciliation_evidence(replace(result,charged_cost_microusd=-1))["outcome"],
                         "reconciliation_denied")


if __name__=="__main__":
    unittest.main()
