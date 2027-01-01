"""H05c2b2: explicit terminal owner apply; no real Docker or provider calls."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools.model_operation_journal import OperationJournal, main
from tools.test_manage_model_binding import _edit

from tools import test_model_effect_entry as fixtures


class ApplyRequestTests(unittest.TestCase):
    def test_invalid_requests_do_not_open_storage_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = OperationJournal(root/"registry")
            for op, desired, expected in (("../bad",1,2), ("a"*32,True,2),
                    ("a"*32,1,False), ("a"*32,1,-1), ("0"*32,1,2)):
                result = j.apply("lab-one", root/"selection", operation_id=op,
                                 desired_revision=desired, expected_revision=expected,
                                 engine_factory=lambda: self.fail("daemon queried"))
                self.assertEqual((result.exit_code,result.reason),(1,"invalid_journal_request"))
                self.assertEqual(result.summary()["claim_state"],"not_attempted")
                self.assertIsNone(result.summary()["phase"])
            self.assertFalse(list(root.iterdir()))

    def test_unsupported_platform_denies_before_engine(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            j=OperationJournal(root/"registry")
            with patch("tools.manage_model_deployment.os.name","nt"):
                result=j.apply(
                    "lab-one",root/"selection",operation_id="a"*32,
                    desired_revision=1,expected_revision=2,
                    engine_factory=lambda:self.fail("daemon queried"))
            self.assertEqual(result.exit_code,1)
            self.assertEqual(result.claim_state,"not_attempted")
            self.assertFalse(list(root.iterdir()))

    def test_cli_malformed_arguments_do_not_echo_raw_values(self):
        stdout,stderr=StringIO(),StringIO()
        with redirect_stdout(stdout),redirect_stderr(stderr),self.assertRaises(SystemExit) as raised:
            main(["--registry","private-registry","apply","lab-one","a"*32,
                  "--selection","private-selection","--desired-revision","private-sentinel",
                  "--expected-revision","2"])
        self.assertEqual(raised.exception.code,2)
        self.assertNotIn("private-sentinel",stdout.getvalue()+stderr.getvalue())
        self.assertNotIn("private-registry",stdout.getvalue()+stderr.getvalue())
        self.assertIn("invalid command arguments",stderr.getvalue())


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0,
                     "private nonroot POSIX deployment required")
class ManagedApplyTests(unittest.TestCase):
    setUp=fixtures.EffectEntryTests.setUp
    register=fixtures.EffectEntryTests.register
    plan=fixtures.EffectEntryTests.plan
    init=fixtures.EffectEntryTests.init
    review=fixtures.EffectEntryTests.review
    sql=fixtures.EffectEntryTests.sql
    ready=fixtures.EffectEntryTests.ready
    confirm=fixtures.EffectEntryTests.confirm
    confirmed=fixtures.EffectEntryTests.confirmed
    assert_claim=fixtures.EffectEntryTests.assert_claim

    def apply(self,j,event,*,expected=2,revision=1,**kwargs):
        return j.apply("lab-one",self.selection._root,operation_id=event.operation_id,
                       desired_revision=revision,expected_revision=expected,
                       engine_factory=lambda:self.engine,**kwargs)

    def assert_closed(self,result,*,state="committed",outcome="start_returned",code=0):
        summary=result.summary()
        self.assertEqual(set(summary),{"schema_version","state_kind","status","outcome","reason",
                         "claim_state","operation_id","gateway","desired_revision","journal_revision",
                         "phase","applied_revision","execution","runtime_qualification","control_effectiveness"})
        self.assertEqual(result.exit_code,code)
        self.assertEqual(summary["claim_state"],state)
        self.assertEqual(summary["outcome"],outcome)
        self.assertIsNone(summary["applied_revision"])
        self.assertEqual(summary["runtime_qualification"],"not_assessed")
        self.assertEqual(summary["control_effectiveness"],"not_assessed")
        self.assertEqual(summary["phase"],"effect_claimed_uncertain" if state=="committed" else None)
        self.assertEqual(summary["status"],"denied" if state=="not_attempted" else "reconciliation_required")
        self.assertEqual(summary["execution"],"blocked" if state=="not_attempted" else "reconciliation_required")
        if state!="committed":
            for key in ("operation_id","gateway","desired_revision","journal_revision"):
                self.assertIsNone(summary[key])
        self.assertNotIn(str(self.root),json.dumps(summary)+repr(result))

    def test_litellm_return_preserves_nonzero_budget_and_private_output(self):
        j,event,profile,cfg=self.confirmed()
        store=ApprovalStore(profile._authority)
        token=store.issue(cfg,"agent-one")
        store.transition(cfg,"agent-one","draft","active")
        store.policy(cfg,"agent-one","chat",True)
        ingress=AuthorizedSyntheticIngress(cfg,store)
        self.assertEqual(ingress.invoke(payload(),authorization="Bearer "+token).outcome,"synthetic_response")
        authority=profile._authority/"model-approvals.sqlite"
        before=authority.read_bytes()
        result=self.apply(j,event)
        self.assert_closed(result)
        self.assertEqual(result.summary()["operation_id"],event.operation_id)
        self.assertEqual(result.summary()["gateway"],"litellm")
        self.assertEqual(result.summary()["journal_revision"],3)
        self.assertEqual(authority.read_bytes(),before)
        with closing(sqlite3.connect(authority)) as db:
            self.assertEqual(db.execute("SELECT requests,tokens FROM usage").fetchall(),[(1,15)])
        self.assertNotIn(token,json.dumps(result.summary()))
        self.assert_claim(j,leased=True)
        self.assertEqual(len(self.engine.mutations()),1)
        self.assertTrue(all(k["capture"] is False for a,k in self.engine.calls if a[0]=="compose"))

    def test_explicit_bifrost_cli_and_replay_denied(self):
        j,event,_,_=self.confirmed(provider="bifrost")
        args=["--registry",str(self.registry.path),"apply","lab-one",event.operation_id,
              "--selection",str(self.selection._root),"--desired-revision","1","--expected-revision","2"]
        out=StringIO()
        with patch.object(journal.observe,"_engine",return_value=self.engine),redirect_stdout(out):
            self.assertEqual(main(args),0)
        result=json.loads(out.getvalue())
        self.assertEqual((result["gateway"],result["outcome"],result["status"]),
                         ("bifrost","start_returned","reconciliation_required"))
        self.assertIsNone(result["applied_revision"])
        self.assertNotIn(str(self.root),out.getvalue())
        with patch.object(journal.observe,"_engine",side_effect=AssertionError("replayed")):
            out=StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(args),1)
            self.assertEqual(json.loads(out.getvalue())["reason"],"journal_revision_conflict")
            out=StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(args[:-1]+["3"]),1)
            self.assertEqual(json.loads(out.getvalue())["reason"],"effect_reconciliation_required")
        self.assert_claim(j,leased=True)
        self.assertEqual(len(self.engine.mutations()),1)

    def test_review_without_confirmation_does_not_query_daemon(self):
        j,event,_,_=self.ready()
        j.upgrade_effect_entry("lab-one")
        with patch.object(self.engine,"_run",side_effect=AssertionError("daemon queried")):
            result=self.apply(j,event,expected=1)
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"operation_not_confirmed")
        self.assertEqual(j.history("lab-one").revision,1)

    def test_restart_is_not_first_apply(self):
        j,event,_,_=self.confirmed(start=True)
        calls=len(self.engine.calls)
        result=self.apply(j,event)
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"operation_effect_not_supported")
        self.assertEqual(len(self.engine.calls),calls)
        self.assertEqual(j.history("lab-one").revision,2)

    def test_stale_revision_and_disabled_selection_deny(self):
        j,event,_,_=self.confirmed()
        for revision,expected,reason in ((0,2,"selection_revision_conflict"),
                                          (1,1,"journal_revision_conflict")):
            result=self.apply(j,event,revision=revision,expected=expected)
            self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
            self.assertEqual(result.reason,reason)
        self.selection.edit(_edit("lab-one",1,"none"))
        result=self.apply(j,event)
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"selection_revision_conflict")
        self.assertFalse(self.engine.mutations())
        self.assertEqual(j.history("lab-one").revision,2)

    def test_precommit_expiry_is_denied_without_claim(self):
        j,event,_,_=self.confirmed()
        ticks=iter((0,1,100))
        result=self.apply(j,event,monotonic=lambda:next(ticks))
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"inventory_stale")
        self.assertEqual(j.history("lab-one").revision,2)
        self.assertFalse(self.engine.mutations())

    def test_postcommit_expiry_reports_claim_even_without_handoff(self):
        j,event,_,_=self.confirmed()
        ticks=iter((0,1,2,100))
        result=self.apply(j,event,monotonic=lambda:next(ticks))
        self.assert_closed(result,outcome="start_uncertain",code=1)
        self.assertEqual(result.reason,"inventory_stale")
        self.assert_claim(j,leased=False)
        self.assertFalse(self.engine.mutations())

    def test_ambiguous_commit_reports_unknown_without_inferred_phase(self):
        j,event,_,_=self.confirmed()
        original=j._locked_transaction
        @contextmanager
        def lost_ack(*args,**kwargs):
            with original(*args,**kwargs) as value:
                yield value
            if kwargs.get("write"):
                raise sqlite3.OperationalError("private commit acknowledgement")
        with patch.object(j,"_locked_transaction",side_effect=lost_ack):
            result=self.apply(j,event)
        self.assert_closed(result,state="commit_unknown",outcome="claim_commit_unknown",code=1)
        self.assertNotIn("private",json.dumps(result.summary()))
        self.assert_claim(j,leased=False)
        self.assertFalse(self.engine.mutations())

    def test_commit_attempt_rollback_remains_conservatively_unknown(self):
        j,event,_,_=self.confirmed()
        original=j._locked_transaction
        @contextmanager
        def lost_ack(*args,**kwargs):
            with original(*args,**kwargs) as value:
                yield value
                if kwargs.get("write"):
                    raise sqlite3.OperationalError("private commit failure")
        with patch.object(j,"_locked_transaction",side_effect=lost_ack):
            result=self.apply(j,event)
        self.assert_closed(result,state="commit_unknown",outcome="claim_commit_unknown",code=1)
        self.assertEqual(j.history("lab-one").revision,2)
        self.assertFalse(self.engine.mutations())

    def test_compose_config_failure_sanitized_and_retains_lease(self):
        j,event,_,_=self.confirmed()
        self.engine.fail_config=True
        result=self.apply(j,event)
        self.assert_closed(result,outcome="start_uncertain",code=1)
        self.assertEqual(result.reason,"managed_apply_unavailable")
        self.assertNotIn("private sentinel",json.dumps(result.summary()))
        self.assert_claim(j,leased=True)
        self.assertFalse(self.engine.mutations())

    def test_compose_up_failure_sanitized_and_retains_lease(self):
        j,event,_,_=self.confirmed()
        self.engine.fail_up=True
        result=self.apply(j,event)
        self.assert_closed(result,outcome="start_uncertain",code=1)
        self.assert_claim(j,leased=True)
        self.assertEqual(len(self.engine.mutations()),1)

    def test_interrupt_at_effect_returns_130_and_retains_claim(self):
        j,event,_,_=self.confirmed()
        run=self.engine._run
        def interrupted(*args,**kwargs):
            output=run(*args,**kwargs)
            if args[0]=="compose" and "up" in args:
                raise KeyboardInterrupt()
            return output
        with patch.object(self.engine,"_run",side_effect=interrupted):
            result=self.apply(j,event)
        self.assert_closed(result,outcome="interrupted",code=130)
        self.assert_claim(j,leased=True)
        self.assertEqual(len(self.engine.mutations()),1)

    def test_unexpected_exception_is_not_reflected(self):
        j,event,_,_=self.confirmed()
        with patch.object(j,"_effect_entry",side_effect=RuntimeError("private key diagnostic")):
            result=self.apply(j,event)
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"managed_apply_unavailable")
        self.assertEqual(j.history("lab-one").revision,2)

    def test_foreign_operation_id_never_queries_daemon(self):
        j,event,_,_=self.confirmed()
        foreign="b"*32 if event.operation_id!="b"*32 else "c"*32
        calls=len(self.engine.calls)
        result=j.apply("lab-one",self.selection._root,operation_id=foreign,
                       desired_revision=1,expected_revision=2,
                       engine_factory=lambda:self.fail("daemon queried"))
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"operation_not_pending")
        self.assertEqual(len(self.engine.calls),calls)
        self.assertEqual(j.history("lab-one").revision,2)

    def test_typed_unknown_denial_not_reflected(self):
        j,event,_,_=self.confirmed()
        with patch.object(j,"_effect_entry",side_effect=journal.JournalDenied("private typed diagnostic")):
            result=self.apply(j,event)
        self.assert_closed(result,state="not_attempted",outcome="denied",code=1)
        self.assertEqual(result.reason,"managed_apply_unavailable")

    def test_concurrent_public_calls_only_one_start(self):
        j,event,_,_=self.confirmed()
        def invoke():
            return self.apply(OperationJournal(self.registry.path),event)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:invoke(),range(2)))
        self.assertEqual(sum(r.outcome=="start_returned" for r in results),1)
        self.assertEqual(len(self.engine.mutations()),1)
        self.assert_claim(j,leased=True)
