"""H04.4e2: independent controlled commercial and general DIY acceptance.

Trusted host only. Explicit --controlled; no actual account, endpoint, key,
prompt, profile directory, or live mode accepted. Runs disposable local
registered review/authority, TLS and independent ledger observation.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import stat
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_commercial import CommercialAccountStore, CommercialReviewError
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_deployment import PrivateDeploymentStore
from dashboard.backend.real_model_destination import RealDestinationStore
from dashboard.backend.real_model_egress import GeneralEgressStore, EgressReviewError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.model_profile import _platform
from tools import real_model_acceptance_fixture as f

SCENARIOS = ("authorized","wrong_leaf","outage","fresh_recovery","revoked_before_send",
             "revoked_after_send","missing_key","usage_incident")
SUCCESS = ("authorized","fresh_recovery")
PROFILE_TYPE = {f.COMMERCIAL:"commercial_controlled_account",f.DIY:"general_diy_controlled"}
EXPECTED_RESERVED = {f.COMMERCIAL:(128000,512,5960),f.DIY:(2048,7,0)}
EXPECTED_SETTLED = {f.COMMERCIAL:(71,3,120),f.DIY:(3,2,0)}
EXPECTED_INCIDENT = {f.COMMERCIAL:(128000,513,5960),f.DIY:(2048,8,0)}
LIVE_NOT_ASSESSED = ("actual_provider","native_runtime","provider_account_and_billing",
                     "production_credential_isolation","data_retention_and_egress",
                     "private_network_deployment","windows_credential_acl")


def _empty_report():
    return {"schema_version":1,"trial":"controlled_real_upstream_acceptance",
            "qualification":"not_assessed","availability":"not_assessed",
            "cross_profile_retention":"not_run","inventory":None,
            "live_checks":{name:"not_assessed" for name in LIVE_NOT_ASSESSED},
            "profiles":{name:{"status":"not_run","checks":{s:"not_run" for s in SCENARIOS},
                              "observations":{},"incident_after_rotation":"not_run"}
                        for name in PROFILE_TYPE.values()},"passed":False}


class _Authority:
    def __init__(self, root):
        self.dbdir,self.keydir = root/"authority",root/"keys"
        self.dbdir.mkdir(mode=0o700)
        self.keydir.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.auth = RealApprovalStore(self.dbdir)
        self.auth.upgrade()
        self.auth.upgrade_reservations()
        self.auth.upgrade_reconciliation()
        self.credentials = RealCredentialStore(self.auth,self.keydir)
        self.credentials.upgrade()
        self.destinations = RealDestinationStore(self.auth)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.auth,self.keydir)
        self.executor.upgrade()
        PrivateDeploymentStore(self.auth).upgrade()
        self.accounts = CommercialAccountStore(self.auth)
        self.accounts.upgrade()
        self.accounts.upgrade_execution()
        self.egress = GeneralEgressStore(self.auth)
        self.egress.upgrade()
        self.egress.upgrade_admission()

    def activate(self,intent,previous=None):
        self.auth.approve(intent,previous=previous)
        token = self.auth.issue(intent,"agent-one")
        self.auth.transition(intent,"agent-one","draft","active")
        self.auth.policy(intent,"agent-one","chat",True)
        return "Bearer "+token

    def _store(self,profile):
        return self.accounts if profile==f.COMMERCIAL else self.egress

    def register(self,profile,intent,raw,dest,review,deployment,ca):
        if profile==f.COMMERCIAL:
            self.accounts.register(intent,dest,raw,review,ca_pem=ca)
        else:
            self.egress.register(intent,dest,raw,deployment,review,ca_pem=ca,
                                 tokenizer_json=f.TOKENIZER,tokenizer_config=f.CONFIG)

    def provision(self,profile,intent,review,key):
        before = set(self.keydir.iterdir())
        provision = self.credentials.provision_commercial if profile==f.COMMERCIAL else self.credentials.provision_general
        provision(intent,"chat",key,review_binding=review.binding)
        new = set(self.keydir.iterdir())-before
        f.require(len(new)==1)
        slot = new.pop()
        info = slot.lstat()
        f.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                  and not info.st_mode & 0o077)
        return slot

    def reserve(self,profile,intent,raw,bearer,review):
        if profile==f.COMMERCIAL:
            return self.executor.reserve_reviewed(intent,raw,authorization=bearer)
        return self.auth.reserve_general(intent,raw,authorization=bearer,review_binding=review.binding,
            tokenizer_json=f.TOKENIZER,tokenizer_config=f.CONFIG)

    def execute(self,profile,intent,raw,bearer,item,dest,ca):
        args = dict(authorization=bearer,reservation=item,destination=dest,ca_pem=ca)
        if profile==f.COMMERCIAL:
            return self.executor.execute_reviewed(intent,raw,**args)
        return self.executor.execute_general(intent,raw,**args,
            tokenizer_json=f.TOKENIZER,tokenizer_config=f.CONFIG)

    def revoke(self,profile,intent):
        self._store(profile).revoke(intent,"chat")

    def snapshot(self,profile,intent):
        """Fixed, independent read-only SQLite snapshot, no store projections.

        No identifiers, raw row fields, prompts, keys, peer, or digests are
        exported. Caller separately queries the ledger after each operation.
        """
        prefix = "real_commercial" if profile==f.COMMERCIAL else "real_general_egress"
        scopegen = (intent.config.scope_id,intent.config.generation)
        with closing(sqlite3.connect((self.dbdir/"model-approvals.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("BEGIN")
            review = db.execute(f"SELECT binding,active FROM {prefix}_reviews WHERE scope=? AND generation=?",scopegen).fetchall()
            f.require(len(review)<=1)
            key_count = 0 if not review else db.execute(
                f"SELECT count(*) FROM {prefix}_keys WHERE review_binding=?",(review[0][0],)).fetchone()[0]
            dest_count = db.execute("SELECT count(*) FROM real_destinations WHERE scope=? AND generation=?",scopegen).fetchone()[0]
            reservations = db.execute("""SELECT reservation_id,input_tokens,output_tokens,cost_microusd
                FROM real_reservations WHERE scope=? AND generation=?""",scopegen).fetchall()
            f.require(len(reservations)<=1 and key_count in (0,1) and dest_count in (0,1))
            snap = {"reviews":len(review),"review_active":bool(review and review[0][1]==1),
                    "key_markers":key_count,"destinations":dest_count,"reserved_requests":len(reservations),
                    "reservation_link":0,"credential_claims":0,"peer_claims":0,"dispatch_claims":0,
                    "reserved":None,"charged":None,"settlement":"none","dispatch_state":"none"}
            if reservations:
                rid,*reserved = reservations[0]
                f.require(all(type(n) is int and 0<=n<=10**9 for n in reserved))
                snap["reserved"]=reserved
                for k,table in (("reservation_link",prefix+"_reservation_reviews"),
                                ("credential_claims","real_credential_claims"),("peer_claims","real_peer_attempts"),
                                ("dispatch_claims","real_dispatch_attempts")):
                    count=db.execute(f"SELECT count(*) FROM {table} WHERE reservation_id=?",(rid,)).fetchone()[0]
                    f.require(count in (0,1))
                    snap[k]=count
                state=db.execute("SELECT state FROM real_dispatch_attempts WHERE reservation_id=?",(rid,)).fetchone()
                settlement=db.execute("""SELECT state,input_tokens,output_tokens,cost_microusd
                    FROM real_reconciliations WHERE reservation_id=?""",(rid,)).fetchone()
                if state:
                    f.require(state[0] in ("claimed","sent","complete"))
                    snap["dispatch_state"]=state[0]
                if settlement:
                    f.require(settlement[0] in ("retained","settled","incident") and
                              all(type(n) is int and 0<=n<=10**9 for n in settlement[1:]))
                    snap["settlement"],snap["charged"]=settlement[0],list(settlement[1:])
                else:
                    snap["charged"]=reserved
            return snap


    def complete_inventory(self):
        """Independently verify exact counts, including any unlinked rows."""
        tables = ("real_reservations","real_reconciliations","real_credential_claims",
                  "real_peer_attempts","real_dispatch_attempts","real_destinations")
        profiles = ("real_commercial","real_general_egress")
        with closing(sqlite3.connect((self.dbdir/"model-approvals.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("BEGIN")
            counts = [db.execute("SELECT count(*) FROM "+table).fetchone()[0] for table in tables]
            f.require(counts==[len(SCENARIOS)*2]*len(tables))
            for prefix in profiles:
                f.require(all(db.execute("SELECT count(*) FROM "+prefix+suffix).fetchone()[0]==len(SCENARIOS)
                              for suffix in ("_reviews","_keys","_reservation_reviews")))
        slots = list(self.keydir.iterdir())
        f.require(len(slots)==len(SCENARIOS)*2-2)
        for slot in slots:
            info=slot.lstat()
            f.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                      and not info.st_mode & 0o077)
        return {"registered_reviews":counts[0],"debits":counts[0],"settlements":counts[1],
                "credential_claims":counts[2],"peer_claims":counts[3],"dispatch_claims":counts[4],
                "registered_destinations":counts[5],"remaining_protected_slots":len(slots)}


def _nothing(snap):
    return (snap["reserved_requests"]==0 and snap["dispatch_claims"]==0 and
            snap["credential_claims"]==0 and snap["peer_claims"]==0 and snap["settlement"]=="none")


def _case(a,profile,scope,previous,scenario,ca,leaf,context):
    with f.LoopbackPeer(profile,context,outage=scenario=="outage",overage=scenario=="usage_incident") as peer:
        intent=f.new_intent(profile,scope,secrets.token_hex(16),peer.port)
        bearer=a.activate(intent,previous=previous.config.generation if previous else None)
        raw=f.raw_request(profile)
        dest,review,deployment=f.owner_review(profile,intent,raw,ca,"f"*64 if scenario=="wrong_leaf" else leaf)
        key=secrets.token_hex(32).encode("ascii")
        # Guard all application operations, including denials, before any
        # listener thread is started. No caller-supplied data or endpoints.
        with peer.connection_guard():
            f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
            initial=a.snapshot(profile,intent)
            f.require(_nothing(initial) and initial["reviews"]==initial["key_markers"]==initial["destinations"]==0)
            a.register(profile,intent,raw,dest,review,deployment,ca)
            registered=a.snapshot(profile,intent)
            f.require(registered["reviews"]==1 and registered["review_active"] and registered["destinations"]==1
                      and registered["key_markers"]==0 and _nothing(registered))
            f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
            slot=a.provision(profile,intent,review,key)
            provisioned=a.snapshot(profile,intent)
            f.require(provisioned["key_markers"]==1 and _nothing(provisioned))
            # Independently active identity in another scope with no review.
            if scenario=="authorized":
                other_profile=f.DIY if profile==f.COMMERCIAL else f.COMMERCIAL
                other=f.new_intent(other_profile,scope+"-foreign",secrets.token_hex(16),peer.port)
                foreign=a.activate(other)
                f.require(a.reserve(profile,intent,raw,foreign,review).reservation is None)
                a.auth.policy(intent,"agent-one","chat",False)
                f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
                a.auth.policy(intent,"agent-one","chat",True)
                f.require(_nothing(a.snapshot(profile,intent)) and _nothing(a.snapshot(other_profile,other)))
            else:
                foreign="Bearer "+"x"*43
            result=a.reserve(profile,intent,raw,bearer,review)
            f.require(result.reason=="reserved" and result.reservation is not None)
            item=result.reservation
            debited=a.snapshot(profile,intent)
            f.require(debited["reserved"]==list(EXPECTED_RESERVED[profile]) and debited["reserved_requests"]==1
                      and debited["reservation_link"]==1 and debited["dispatch_claims"]==0)
            f.require(a.execute(profile,intent,raw,foreign,item,dest,ca).text is None)
            f.require(a.credentials.resolve(intent,item,raw,authorization=bearer).credential is None)
            f.require(a.destinations.probe(intent,dest,item,raw,authorization=bearer,ca_pem=ca).reason=="destination_denied")
            f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
            f.require(a.snapshot(profile,intent)==debited and peer.connect_attempts==0)

        if scenario=="missing_key":
            slot.unlink()
        else:
            peer.start(key,after_receive=(lambda:a.revoke(profile,intent)) if scenario=="revoked_after_send" else None)
        with peer.connection_guard(before_return=(lambda:a.revoke(profile,intent)) if scenario=="revoked_before_send" else None):
            result=a.execute(profile,intent,raw,bearer,item,dest,ca)
        peer.finish()

        if scenario in SUCCESS:
            expected_reason,state,charged="response_released","settled",EXPECTED_SETTLED[profile]
        elif scenario=="revoked_after_send":
            expected_reason,state,charged="response_withheld","settled",EXPECTED_SETTLED[profile]
        elif scenario=="usage_incident":
            expected_reason,state,charged="usage_incident","incident",EXPECTED_INCIDENT[profile]
        else:
            expected_reason,state,charged=("credential_unavailable" if scenario=="missing_key" else "usage_retained"),"retained",EXPECTED_RESERVED[profile]
        expected_send=int(scenario in (*SUCCESS,"revoked_after_send","usage_incident"))
        expected_connect=int(scenario!="missing_key")
        expected_accept=int(scenario not in ("missing_key","outage"))
        f.require(result.reason==expected_reason and result.text==("Controlled response" if scenario in SUCCESS else None))
        f.require(peer.requests==expected_send and peer.connections==expected_accept and peer.connect_attempts==expected_connect
                  and (peer.application_bytes>0)==bool(expected_send))
        observed=a.snapshot(profile,intent)
        f.require(observed["reserved"]==list(EXPECTED_RESERVED[profile]) and
                  observed["charged"]==list(charged) and observed["settlement"]==state
                  and observed["reserved_requests"]==observed["reservation_link"]==observed["credential_claims"]==
                  observed["peer_claims"]==observed["dispatch_claims"]==1 and observed["dispatch_state"]=="complete")
        f.require(observed["review_active"]==(scenario not in ("revoked_before_send","revoked_after_send")))

        # Durable replay and no second debit, even with a fresh store/executor.
        a.executor=ControlledRealModelExecutor(RealApprovalStore(a.dbdir),a.keydir)
        with peer.connection_guard():
            f.require(a.execute(profile,intent,raw,bearer,item,dest,ca).text is None)
            f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
        f.require(a.snapshot(profile,intent)==observed and peer.connect_attempts==expected_connect
                  and peer.unexpected_network==0)
        return intent,observed|{"connections":peer.connections,"connection_attempts":peer.connect_attempts,
            "application_requests":peer.requests,"application_bytes":peer.application_bytes,
            "execution_outcome":result.reason,"before_review_debit_denied":True,"before_key_debit_denied":True,
            "cross_scope_bearer_denied":"observed" if scenario=="authorized" else "not_assessed",
            "policy_denial":"observed" if scenario=="authorized" else "not_assessed",
            "standalone_effects_denied":True,"replay_denied":True}


def _run_profile(a,profile,ca,leaf,context,report):
    scope="acceptance-commercial" if profile==f.COMMERCIAL else "acceptance-diy"
    previous=None
    history=[]
    for scenario in SCENARIOS:
        report["checks"][scenario]="failed_or_unavailable"
        intent,obs=_case(a,profile,scope,previous,scenario,ca,leaf,context)
        for old,snapshot in history:
            # Generation rotation must never erase historical debit/effect rows.
            f.require(a.snapshot(profile,old)==snapshot)
        history.append((intent,a.snapshot(profile,intent)))
        report["observations"][scenario]=obs
        report["checks"][scenario]="passed"
        previous=intent
    report["incident_after_rotation"]="failed_or_unavailable"
    # Fresh authorization and new consent cannot remove a scope incident.
    intent=f.new_intent(profile,scope,secrets.token_hex(16),8443)
    bearer=a.activate(intent,previous=previous.config.generation)
    raw=f.raw_request(profile)
    dest,review,deployment=f.owner_review(profile,intent,raw,ca,leaf)
    try:
        a.register(profile,intent,raw,dest,review,deployment,ca)
    except (CommercialReviewError,EgressReviewError):
        pass
    else:
        raise f.AcceptanceError("controlled_check_failed")
    f.require(a.reserve(profile,intent,raw,bearer,review).reservation is None)
    new=a.snapshot(profile,intent)
    f.require(_nothing(new) and new["reviews"]==new["key_markers"]==new["destinations"]==0)
    for old,snapshot in history:
        f.require(a.snapshot(profile,old)==snapshot)
    report["incident_after_rotation"]="passed"
    report["status"]="passed"
    return history


def run_controlled():
    report=_empty_report()
    try:
        _platform()
        openssl=shutil.which("openssl")
        if not openssl:
            return report|{"availability":"unavailable"}
        with TemporaryDirectory(prefix="agent-range-real-acceptance-") as tmp:
            root=Path(tmp).resolve()
            ca,leaf,context=f.tls_fixture(root,openssl)
            authority=_Authority(root)
            report["availability"]="controlled_fixture"
            history={}
            blocked=[]
            def deny(*_args,**_kwargs):
                blocked.append(True)
                raise f.AcceptanceError("unexpected_network")
            # All out-of-trial Python network connections and DNS denied.
            # Per-peer guard temporarily permits only its fixed loopback socket.
            with (patch.object(socket.socket,"connect",side_effect=deny),
                  patch.object(socket.socket,"connect_ex",side_effect=deny),
                  patch("socket.getaddrinfo",side_effect=deny)):
                for profile in f.PROFILES:
                    row=report["profiles"][PROFILE_TYPE[profile]]
                    row["status"]="failed_or_unavailable"
                    try:
                        if profile==f.DIY:
                            with f.native_double():
                                history[profile]=_run_profile(authority,profile,ca,leaf,context,row)
                        else:
                            history[profile]=_run_profile(authority,profile,ca,leaf,context,row)
                    except Exception:
                        # Never serialize raw exceptions or fixture material.
                        # Failed scenarios remain explicitly unsuccessful.
                        row["status"]="failed_or_unavailable"
                report["cross_profile_retention"]="failed_or_unavailable"
                if len(history)==len(f.PROFILES) and not blocked:
                    if all(authority.snapshot(profile,old)==snapshot
                           for profile,rows in history.items() for old,snapshot in rows):
                        report["inventory"]=authority.complete_inventory()
                        report["cross_profile_retention"]="passed"
    except Exception:
        report["availability"]="unavailable"
        return report
    report["passed"]=(report["cross_profile_retention"]=="passed"
                      and all(row["status"]=="passed" for row in report["profiles"].values()))
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controlled",action="store_true",required=True,
                        help="run only fixed synthetic, disposable loopback fixture")
    parser.add_argument("--report",type=Path,help="optional new sanitized JSON report; never overwrite")
    args=parser.parse_args(argv)
    report=run_controlled()
    serialized=json.dumps(report,sort_keys=True)
    if args.report is not None:
        try:
            fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
            with os.fdopen(fd,"w",encoding="utf-8") as out:
                out.write(serialized+"\n")
        except OSError:
            print(json.dumps({"schema_version":1,"status":"report_unavailable","qualification":"not_assessed","passed":False}))
            return 1
    print(serialized)
    return 0 if report["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
