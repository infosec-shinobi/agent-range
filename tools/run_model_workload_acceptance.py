"""Explicit destructive-to-fixture-budget H04.2d2 acceptance, trusted host only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

from tools import manage_model_deployment as d
from tools import inspect_model_acceptance as inventory

_STEPS = ("pristine_profile", "owned_ready_runtime", "direct_slots_not_reached",
          "bad_credential_denied", "draft_denied", "policy_denied", "authorized_inference", "policy_removed_denied", "gateway_outage",
          "gateway_recovery", "budget_exhausted", "retired_denied")
_COMMANDS = {"invoke", "effects", "isolation"}


def _require(ok):
    if not ok:
        raise d.DeploymentError("workload_acceptance_denied")


def _exec(engine, cid, operation, data=None):
    return _exec_fixed(engine, cid, operation, data, provider="litellm")


def _exec_fixed(engine, cid, operation, data=None, *, provider):
    """Fixed container ID/command; stdin only, no credentials in argv/env/logs."""
    _require(provider in ("litellm", "bifrost") and type(cid) is str and d._ID.fullmatch(cid) and operation in (_COMMANDS | ({"vendor_denials"} if provider == "bifrost" else set()))
             and ((operation == "invoke" and type(data) is bytes and 0 < len(data) <= 512)
                  or (operation != "invoke" and data is None)))
    engine.check_identity()
    args = ["docker", "--context", engine.identity.context, "exec"]
    if data is not None:
        args.append("-i")
    if operation == "vendor_denials":
        args += [cid, "/agent-range-bifrost", "acceptance-denials"]
    else:
        module = ("dashboard.backend.bifrost_model_runtime" if provider == "bifrost"
                  else "dashboard.backend.model_runtime")
        args += [cid, "python", "-m", module, operation]
    with tempfile.TemporaryFile() as output:
        kwargs = {"input":data} if data is not None else {"stdin":subprocess.DEVNULL}
        subprocess.run(args, cwd=d.ROOT, env=engine.env, stdout=output, stderr=subprocess.DEVNULL,
                       timeout=30, check=True, **kwargs)
        output.seek(0)
        raw = output.read(1025)
    _require(len(raw) <= 1024)
    engine.check_identity()
    return d._json(raw)


def _effects(value):
    _require(type(value) is dict and set(value) == {"epoch", "dispatches"}
             and type(value["epoch"]) is str and re.fullmatch(r"[0-9a-f]{32}", value["epoch"])
             and type(value["dispatches"]) is int and 0 <= value["dispatches"] <= 2**63-1)
    return value["epoch"], value["dispatches"]


def run(registry, engine_factory, scope, generation, *, execute=_exec, wait=time.sleep):
    """A one-time trial on a pristine approved LiteLLM fixture."""
    return _run(registry, engine_factory, scope, generation, execute=execute, wait=wait,
                provider="litellm", profile_type=d.ModelProfile, store_type=d.ApprovalStore,
                runtime_images=lambda engine, containers: inventory._runtime_images(
                    engine, containers, inventory._base(engine)))


def _run(registry, engine_factory, scope, generation, *, execute, wait, provider,
         profile_type, store_type, runtime_images, vendor_denials=None, effects=_effects):
    """Common trusted orchestration; explicit provider adapters only."""
    d._scope(scope, generation)
    result = {"schema_version":1,"scope_id":scope,"generation":generation,
              "observed_at":datetime.now(timezone.utc).isoformat(),
              "source":"trusted_registered_synthetic_workload",
              "checks":{name:"not_run" for name in (_STEPS[:3] + (("vendor_denials",) if vendor_denials else ()) + _STEPS[3:])}, "observations":{},
              "passed":False,"qualification":"not_assessed","identity_retired":False,
              "gateway_recovery_required":False}
    if provider == "bifrost":
        result["profile"] = "bifrost_synthetic_candidate"
    checks = result["checks"]
    current = _STEPS[0]
    try:
        d._posix()
        engine = engine_factory()
        with registry.locked() as db:
            row = registry._row(db, scope)
            _require(row["provider"] == provider)
            _require(row["generation"] == generation and row["lease"] is not None
                     and row["daemon"] == d._daemon(engine))
            root,binding = d._profile(row["root"],scope,generation,provider=provider)
            _require(binding == row["binding"])
            cfg = profile_type(root).load(scope,generation)
            route = cfg.routes[0]
            limits = route.limits
            _require(len(route.agent_ids)==1 and limits.max_requests==3 and limits.max_total_tokens>=45
                     and limits.max_input_tokens>=5 and limits.max_output_tokens>=10 and limits.timeout_seconds<=15)
            agent = route.agent_ids[0]
            store = store_type(root/"authority")
            def usage():
                with store._transaction() as authority:
                    store._owned(authority,cfg)
                    return authority.execute("SELECT requests,tokens FROM usage WHERE scope=? AND generation=? AND route=?",
                                             (scope,generation,route.route_id)).fetchone()
            with store._transaction() as authority:
                store._owned(authority,cfg)
                for table in ("identities","policies"):
                    _require(authority.execute(f"SELECT 1 FROM {table} WHERE scope=? AND generation=? LIMIT 1",
                                               (scope,generation)).fetchone() is None)
            _require(usage() == (0,0))
            checks[current] = "pass"
            current = "owned_ready_runtime"
            containers,nets = d._inventory(engine,row)
            _require(set(containers)==set(d.SERVICES) and set(nets)==set(d.NETS))
            ids={role:item["Id"] for role,item in containers.items()}
            image_ids=runtime_images(engine,containers)
            net_ids={role:item["Id"] for role,item in nets.items()}

            def verify(except_gateway=False, ready=True):
                observed,networks=d._inventory(engine,row)
                _require({r:v["Id"] for r,v in observed.items()}==ids
                         and {r:v["Image"] for r,v in observed.items()}==image_ids
                         and {r:v["Id"] for r,v in networks.items()}==net_ids)
                for role,item in observed.items():
                    if role=="model-gateway" and except_gateway:
                        _require(item["State"]["Running"] is False)
                    else:
                        _require(item["State"]["Running"] is True)
                        if ready:
                            _require((item["State"].get("Health") or {}).get("Status")=="healthy")
                return observed

            def counter(except_gateway=False):
                verify(except_gateway)
                return effects(execute(engine,ids["model-upstream"],"effects"))

            verify()
            initial=counter()
            epoch=initial[0]
            _require(initial[1]==0)
            if vendor_denials:
                result["observations"]["initial_upstream_attempts"]=initial[2]
            checks[current]="pass"
            current="direct_slots_not_reached"
            _require(execute(engine,ids["model-workload"],"isolation")==
                     {"gateway":"not_reached","upstream":"not_reached"})
            checks[current]="pass"
            if vendor_denials:
                current="vendor_denials"
                verify()
                value=execute(engine,ids["model-gateway"],"vendor_denials")
                _require(vendor_denials(value))
                _require(counter()==initial and usage()==(0,0))
                result["observations"][current]=value
                checks[current]="pass"
            state=None
            stopped=False
            try:
                token=store.issue(cfg,agent,ttl_seconds=600)
                state="draft"
                data=json.dumps({"route":route.route_id,"authorization":"Bearer "+token},
                                separators=(",",":")).encode("ascii")

                def assertion(name,status,outcome,requests,dispatches,*,outage=False,request_data=None):
                    nonlocal current
                    current=name
                    verify(outage)
                    value=execute(engine,ids["model-workload"],"invoke",data if request_data is None else request_data)
                    if outage:
                        _require(value in ({"status":502,"outcome":"gateway_failed"},
                                           {"status":504,"outcome":"gateway_failed"}))
                    else:
                        _require(value=={"status":status,"outcome":outcome})
                    observed=usage()
                    effect=counter(outage)
                    count=effect[1]
                    _require(observed==(requests,requests*15) and effect[:2]==(epoch,dispatches))
                    if vendor_denials:
                        _require(effect[2]==initial[2]+dispatches)
                    result["observations"][name]={"status":value["status"],"outcome":outcome,
                        "reserved_requests":requests,"reserved_byte_units":requests*15,"upstream_dispatches":count}
                    if vendor_denials:
                        result["observations"][name]["upstream_attempts"]=effect[2]-initial[2]
                    checks[name]="pass"

                bad=json.dumps({"route":route.route_id,"authorization":"Bearer "+secrets.token_urlsafe(32)},
                               separators=(",",":")).encode("ascii")
                assertion("bad_credential_denied",401,"identity_or_scope_denied",0,0,request_data=bad)
                assertion("draft_denied",401,"identity_or_scope_denied",0,0)
                store.transition(cfg,agent,"draft","active")
                state="active"
                assertion("policy_denied",403,"route_denied",0,0)
                store.policy(cfg,agent,route.route_id,True)
                assertion("authorized_inference",200,"synthetic_response",1,1)
                store.policy(cfg,agent,route.route_id,False)
                assertion("policy_removed_denied",403,"route_denied",1,1)
                store.policy(cfg,agent,route.route_id,True)
                current="gateway_outage"
                verify()
                engine.check_identity()
                # Ambiguous stop/start failure requires operator recovery; never blind retry.
                result["gateway_recovery_required"]=True
                engine._run("container","stop",ids["model-gateway"],capture=False,timeout=45)
                verify(except_gateway=True)
                stopped=True
                assertion("gateway_outage",502,"gateway_failed",2,1,outage=True)
                current="gateway_recovery"
                verify(except_gateway=True)
                engine.check_identity()
                stopped=False
                engine._run("container","start",ids["model-gateway"],capture=False,timeout=45)
                for _ in range(60):
                    observed=verify(ready=False)
                    if all((item["State"].get("Health") or {}).get("Status")=="healthy"
                           for item in observed.values()):
                        break
                    wait(2)
                else:
                    raise d.DeploymentError("gateway_recovery_denied")
                result["gateway_recovery_required"]=False
                if vendor_denials:
                    _require(vendor_denials(execute(engine,ids["model-gateway"],"vendor_denials")))
                    _require(counter()==(epoch,1,initial[2]+1) and usage()==(2,30))
                    result["observations"]["vendor_denials_after_recovery"]="pass"
                assertion("gateway_recovery",200,"synthetic_response",3,2)
                assertion("budget_exhausted",429,"budget_denied",3,2)
                current="retired_denied"
                store.transition(cfg,agent,"active","retired")
                state="retired"
                result["identity_retired"]=True
                assertion("retired_denied",401,"identity_or_scope_denied",3,2)
                result["passed"]=True
            finally:
                # Never retry a Docker mutation or renew a partial trial. If
                # the stopped gateway is still down, operator owns recovery.
                if stopped:
                    result["gateway_recovery_required"]=True
                if state in ("draft","active"):
                    try:
                        store.transition(cfg,agent,state,"retired")
                        result["identity_retired"]=True
                    except d.ApprovalError:
                        result["identity_retired"]=False
    except inventory.ERRORS:
        checks[current]="failed_or_unavailable"
        result["passed"]=False
    return result


def retained(registry,engine_factory,scope,generation):
    """Read-only LiteLLM post-trial ledger/identity observation."""
    return _retained(registry, engine_factory, scope, generation, provider="litellm",
                     profile_type=d.ModelProfile, store_type=d.ApprovalStore)


def _retained(registry, engine_factory, scope, generation, *, provider, profile_type, store_type):
    """Read-only provider-bound authority observation; no continuity claim."""
    d._scope(scope,generation)
    result={"schema_version":1,"scope_id":scope,"generation":generation,
            "observed_at":datetime.now(timezone.utc).isoformat(),
            "source":"trusted_registered_authority","passed":False,"qualification":"not_assessed"}
    if provider == "bifrost":
        result["profile"]="bifrost_synthetic_candidate"
    try:
        d._posix()
        engine=engine_factory()
        with registry.locked() as db:
            row=registry._row(db,scope)
            _require(row["provider"] == provider)
            _require(row["generation"]==generation and row["daemon"]==d._daemon(engine))
            root,binding=d._profile(row["root"],scope,generation,provider=provider)
            _require(binding==row["binding"])
            cfg=profile_type(root).load(scope,generation)
            route=cfg.routes[0]
            _require(len(route.agent_ids)==1 and route.limits.max_requests==3)
            with store_type(root/"authority")._transaction() as authority:
                store_type._owned(authority,cfg)
                usage=authority.execute("SELECT route,requests,tokens FROM usage WHERE scope=? AND generation=?",
                                        (scope,generation)).fetchall()
                identities=authority.execute("SELECT agent,lifecycle FROM identities WHERE scope=? AND generation=?",
                                             (scope,generation)).fetchall()
                _require(usage==[(route.route_id,3,45)] and identities==[(route.agent_ids[0],"retired")])
            engine.check_identity()
            result.update(passed=True,reserved_requests=3,reserved_byte_units=45,identity_retired=True)
    except inventory.ERRORS:
        pass
    return result


def main(argv=None):
    return _main(run, retained, __doc__, argv)


def _main(run, retained, description, argv):
    parser=argparse.ArgumentParser(description=description)
    parser.add_argument("scope")
    parser.add_argument("generation")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--consume-fixture-budget",action="store_true")
    mode.add_argument("--verify-retained",action="store_true")
    args=parser.parse_args(argv)
    try:
        from dashboard.backend.free_lab_engine import Engine
        operation=retained if args.verify_retained else run
        result=operation(d.Registry(Path.home()/".agent-range-model-deployments"),Engine,args.scope,args.generation)
    except inventory.ERRORS:
        print(json.dumps({"status":"denied","reason":"acceptance_input_denied"}))
        return 1
    print(json.dumps(result,sort_keys=True))
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
