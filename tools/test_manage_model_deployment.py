"""Local durable registration + controlled Docker CLI fixture, never real Docker."""
from contextlib import closing, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from dashboard.backend.test_model_provider import payload
from tools import manage_model_deployment as d


class FakeEngine:
    def __init__(self):
        self.identity=SimpleNamespace(server_id="fixture-daemon-1")
        self.containers={}
        self.networks={}
        self.calls=[]
        self.fail_up=False
        self.fail_config=False
        self.version="linux 28.5.1"

    def check_identity(self):
        pass

    def _run(self,*args,**kwargs):
        self.calls.append((args,kwargs))
        if args[0]=="info":
            return self.version
        if args[:2]==("container","ls"):
            return "\n".join(self.containers)
        if args[:2]==("network","ls"):
            return "\n".join(self.networks)
        if args[:2] in (("container","inspect"),("network","inspect")):
            source=self.containers if args[0]=="container" else self.networks
            return json.dumps([source[i] for i in args[2:]])
        if args[0]=="compose":
            name=args[args.index("--project-name")+1]
            path=Path(args[args.index("--file")+1])
            self.manifest=json.loads(path.read_bytes())
            self.manifest_path=path
            self.project=name
            if "config" in args and self.fail_config:
                raise OSError("private sentinel")
            if "up" in args:
                self._create(name)
                if self.fail_up:
                    raise OSError("private sentinel")
            return ""
        if args[:2]==("container","stop"):
            self.containers[args[2]]["State"].update(Running=False,Status="exited")
            return ""
        if args[:2]==("container","rm"):
            del self.containers[args[2]]
            for network in self.networks.values():
                network["Containers"].pop(args[2],None)
            return ""
        if args[:2]==("network","rm"):
            if self.networks[args[2]]["Containers"]:
                raise OSError("network in use")
            del self.networks[args[2]]
            return ""
        raise AssertionError(args)

    def _create(self,project):
        network_ids={}
        for i,(role,net) in enumerate(self.manifest["networks"].items(),1):
            nid=f"{i:064x}"
            network_ids[role]=nid
            self.networks[nid]={"Id":nid,"Name":project+"_"+role,"Driver":"bridge","Internal":True,
                "EnableIPv6":False,"Options":{d.MODE:"isolated"},
                "Labels":{**net["labels"],d.PROJECT:project,d.NETWORK:role},
                "IPAM":{"Config":[{"Subnet":d.NETS[role]}]},"Containers":{}}
        for i,(role,svc) in enumerate(self.manifest["services"].items(),10):
            cid=f"{i:064x}"
            endpoints={}
            for net,ip in d.SERVICES[role].items():
                nid=network_ids[net]
                endpoints[project+"_"+net]={"NetworkID":nid,"IPAddress":ip}
                self.networks[nid]["Containers"][cid]={}
            bifrost = svc["profiles"] == [d.BIFROST_PROFILE]
            entry = ["/agent-range-bifrost"] if role=="model-gateway" else ["python","-m","dashboard.backend.bifrost_model_runtime"]
            self.containers[cid]={"Id":cid,"Name":f"/{project}-{role}-1",
                "Config":{"User":svc["user"],"Entrypoint":entry if bifrost else None,
                          "Cmd":svc.get("command",[]),"Healthcheck":{"Test":svc["healthcheck"]["test"]},"Labels":{**svc["labels"],d.PROJECT:project,d.SERVICE:role,
                                                        "com.docker.compose.oneoff":"False"}},
                "HostConfig":{"Privileged":False,"ReadonlyRootfs":True,"CapDrop":["ALL"],"CapAdd":None,
                              "PortBindings":{},"PublishAllPorts":False,
                              "SecurityOpt":["no-new-privileges:true"],"Sysctls":{"net.ipv4.ip_forward":"0"},
                              "Dns":["127.0.0.1"],"LogConfig":{"Type":"none"},"RestartPolicy":{"Name":"no"},
                              "Tmpfs":dict(x.split(":",1) for x in svc["tmpfs"]),
                              "NetworkMode":next(iter(endpoints))},
                "Mounts":[{"Type":"bind","Source":m["source"],"Destination":m["target"],
                           "RW":not m.get("read_only",False)} for m in svc["volumes"]],
                "NetworkSettings":{"Networks":endpoints},
                "State":{"Running":True,"Status":"running","Health":{"Status":"healthy"}}}

    def mutations(self):
        return [args for args,_ in self.calls if ("up" in args or args[:2] in (
            ("container","stop"),("container","rm"),("network","rm")))]


@unittest.skipUnless(os.name=="posix" and getattr(os,"getuid",lambda:0)()!=0
                     and getattr(os,"getgid",lambda:0)()!=0,"private non-root POSIX deployment required")
class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root=self.tmp/"profile"
        self.profile=ModelProfile.initialize(self.root,"lab-one")
        self.cfg=self.profile.stage(json.dumps(config()).encode())
        self.profile.approve("lab-one",GEN)
        self.registry=d.Registry(self.tmp/"registry")
        self.registry.initialize()
        self.engine=FakeEngine()
        self.registry.register(self.engine,self.root,"lab-one",GEN)

    def start(self):
        return self.registry.start(self.engine,"lab-one",GEN)

    def stop(self):
        return self.registry.stop(self.engine,"lab-one",GEN)

    def test_start_readiness_and_cleanup_preserve_budget(self):
        store=ApprovalStore(self.root/"authority")
        token=store.issue(self.cfg,"agent-one")
        store.transition(self.cfg,"agent-one","draft","active")
        store.policy(self.cfg,"agent-one","chat",True)
        ingress=AuthorizedSyntheticIngress(self.cfg,store)
        self.assertEqual(ingress.invoke(payload(),authorization="Bearer "+token).outcome,"synthetic_response")
        result=self.start()
        self.assertEqual(result["control_effectiveness"],"not_assessed")
        self.assertTrue(all(s["readiness"]=="ready" for s in result["services"].values()))
        self.assertEqual(set(self.engine.manifest["services"]),set(d.SERVICES))
        self.assertNotIn(token,self.engine.manifest_path.read_text())
        self.assertNotIn((self.root/"bundles/lab-one"/GEN/"gateway/gateway.key").read_text(),
                         self.engine.manifest_path.read_text())
        self.assertEqual(self.stop()["services"]["model-ingress"]["deployment"],"absent")
        self.assertFalse(self.engine.containers)
        self.assertFalse(self.engine.networks)
        self.assertTrue((self.root/"authority/model-approvals.sqlite").is_file())
        self.assertTrue(all("-v" not in a and "--volumes" not in a for a in self.engine.mutations()))
        self.start()
        self.stop()
        with closing(sqlite3.connect(self.root/"authority/model-approvals.sqlite")) as db:
            self.assertEqual(db.execute("SELECT requests,tokens FROM usage").fetchall(),[(1,15)])

    def test_shared_start_uses_held_connection_and_retains_lock(self):
        run=self.engine._run
        def assert_locked(*args,**kwargs):
            if args[0]=="compose":
                with self.assertRaisesRegex(d.DeploymentError,"deployment_busy"):
                    with self.registry.locked():
                        self.fail("registry lock released")
            return run(*args,**kwargs)
        with self.registry.locked() as db, patch.object(self.engine,"_run",side_effect=assert_locked):
            result=d.Registry(self.registry.path)._start_locked(db,self.engine,"lab-one",GEN)
            self.assertTrue(self.registry._row(db,"lab-one")["lease"])
            self.assertEqual(result["control_effectiveness"],"not_assessed")
        self.assertEqual(len(self.engine.mutations()),1)

    def test_shared_start_denies_raw_stale_and_foreign_connections(self):
        with closing(sqlite3.connect(self.registry.db)) as raw:
            with self.assertRaisesRegex(d.DeploymentError,"deployment_lock_required"):
                self.registry._start_locked(raw,self.engine,"lab-one",GEN)
        other=d.Registry(self.tmp/"other-registry")
        other.initialize()
        with other.locked() as db:
            with self.assertRaisesRegex(d.DeploymentError,"deployment_lock_changed"):
                self.registry._start_locked(db,self.engine,"lab-one",GEN)
        with self.registry.locked() as db:
            pass
        with self.assertRaisesRegex(d.DeploymentError,"deployment_lock_required"):
            self.registry._start_locked(db,self.engine,"lab-one",GEN)
        self.assertFalse(self.engine.mutations())

    def test_shared_start_denies_read_only_or_open_transaction(self):
        with self.registry.locked() as db:
            db.execute("PRAGMA query_only=ON")
            with self.assertRaisesRegex(d.DeploymentError,"deployment_write_context_required"):
                self.registry._start_locked(db,self.engine,"lab-one",GEN)
            db.execute("PRAGMA query_only=OFF")
            db.execute("BEGIN")
            with self.assertRaisesRegex(d.DeploymentError,"deployment_write_context_required"):
                self.registry._start_locked(db,self.engine,"lab-one",GEN)
            db.rollback()
            self.assertIsNone(self.registry._row(db,"lab-one")["lease"])
        self.assertFalse(self.engine.mutations())

    def test_lock_replacement_during_compose_config_retains_lease(self):
        lock=self.registry.path/"lock"
        backup=self.registry.path/"old-lock"
        run=self.engine._run
        def replace_lock(*args,**kwargs):
            result=run(*args,**kwargs)
            if args[0]=="compose" and "config" in args:
                lock.rename(backup)
                d._write(lock,b"replacement")
            return result
        try:
            with patch.object(self.engine,"_run",side_effect=replace_lock):
                with self.assertRaisesRegex(d.DeploymentError,"deployment_lock_changed"):
                    self.start()
        finally:
            if backup.exists():
                backup.replace(lock)
        with self.registry.locked() as db:
            self.assertTrue(self.registry._row(db,"lab-one")["lease"])
        self.assertFalse(self.engine.mutations())

    def test_registry_row_drift_during_config_denies_up(self):
        run=self.engine._run
        def change_row(*args,**kwargs):
            result=run(*args,**kwargs)
            if args[0]=="compose" and "config" in args:
                with closing(sqlite3.connect(self.registry.db)) as writer,writer:
                    writer.execute("UPDATE deployments SET generation=?",("b"*32,))
            return result
        with patch.object(self.engine,"_run",side_effect=change_row):
            with self.assertRaisesRegex(d.DeploymentError,"deployment_preflight_changed"):
                self.start()
        with self.registry.locked() as db:
            self.assertTrue(self.registry._row(db,"lab-one")["lease"])
        self.assertFalse(self.engine.mutations())

    def test_scope_root_unique_and_registry_not_reinitialized(self):
        another=self.tmp/"other"
        p=ModelProfile.initialize(another,"lab-one")
        p.stage(json.dumps(config()).encode())
        p.approve("lab-one",GEN)
        with self.assertRaisesRegex(d.DeploymentError,"registration_conflict"):
            self.registry.register(self.engine,another,"lab-one",GEN)
        with self.assertRaises(FileExistsError):
            self.registry.initialize()
        self.assertFalse(self.engine.mutations())

    def test_daemon_change_and_version_denied(self):
        self.engine.identity.server_id="fixture-other-daemon"
        with self.assertRaisesRegex(d.DeploymentError,"daemon_conflict"):
            self.start()
        self.engine.identity.server_id="fixture-daemon-1"
        self.engine.version="linux 27.5.1"
        with self.assertRaisesRegex(d.DeploymentError,"docker_28_linux_required"):
            self.start()
        self.assertFalse(self.engine.mutations())

    def test_overlap_denied_without_mutation(self):
        nid="a"*64
        self.engine.networks[nid]={"Id":nid,"Name":"foreign","Labels":{},
                                  "IPAM":{"Config":[{"Subnet":"172.29.252.0/24"}]}}
        with self.assertRaisesRegex(d.DeploymentError,"network_collision"):
            self.start()
        self.assertFalse(self.engine.mutations())

    def test_unrelated_authority_file_denied(self):
        extra=self.root/"authority/unrelated.secret"
        extra.write_bytes(b"sentinel")
        extra.chmod(0o600)
        with self.assertRaisesRegex(d.DeploymentError,"runtime_authority_mount_denied"):
            self.start()
        self.assertFalse(self.engine.mutations())

    def test_failed_preflight_lease_blocks_other_scope_without_resources(self):
        another=self.tmp/"second"
        p=ModelProfile.initialize(another,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        self.registry.register(self.engine,another,"lab-two",GEN)
        self.engine.fail_config=True
        with self.assertRaises(OSError):
            self.start()
        self.assertFalse(self.engine.mutations())
        with self.assertRaisesRegex(d.DeploymentError,"deployment_slot_reserved"):
            self.registry.start(self.engine,"lab-two",GEN)
        self.stop()
        self.engine.fail_config=False
        self.registry.start(self.engine,"lab-two",GEN)

    def test_invalid_role_or_revoked_approval_denied(self):
        self.profile.revoke("lab-one",GEN)
        with self.assertRaises(ValueError):
            self.start()
        self.assertFalse(self.engine.mutations())

    def test_failed_start_persists_lease_and_exact_cleanup(self):
        self.engine.fail_up=True
        with self.assertRaises(OSError):
            self.start()
        with self.assertRaisesRegex(d.DeploymentError,"deployment_already_reserved"):
            self.start()
        self.assertEqual(self.stop()["services"]["model-gateway"]["deployment"],"absent")
        self.engine.fail_up=False
        self.start()

    def test_foreign_container_mount_or_network_member_refuses_stop(self):
        self.start()
        before=len(self.engine.mutations())
        first=next(iter(self.engine.containers.values()))
        first["Mounts"][0]["Source"]="/foreign"
        with self.assertRaisesRegex(d.DeploymentError,"runtime_mount_denied"):
            self.stop()
        first["Mounts"][0]["Source"]=next(iter(d._mounts(self.root,"lab-one",GEN,
                                     first["Config"]["Labels"][d.SERVICE]).values()))[0]
        network=next(iter(self.engine.networks.values()))
        network["Containers"]["e"*64]={}
        with self.assertRaisesRegex(d.DeploymentError,"network_membership_denied"):
            self.stop()
        self.assertEqual(len(self.engine.mutations()),before)

    def test_generation_rotation_requires_stop_and_new_approval(self):
        self.start()
        new="b"*32
        self.profile.stage(json.dumps(config()|{"generation":new}).encode())
        self.profile.approve("lab-one",new,previous=GEN)
        with self.assertRaisesRegex(d.DeploymentError,"deployment_already_reserved"):
            self.registry.start(self.engine,"lab-one",new)
        self.stop()
        with self.assertRaises(ValueError):
            self.start()
        self.assertEqual(self.registry.start(self.engine,"lab-one",new)["generation"],new)

    def test_readiness_unknown_or_unhealthy_not_effectiveness(self):
        self.start()
        role=next(iter(self.engine.containers.values()))
        role["State"]["Health"]["Status"]="unhealthy"
        result=self.registry.status(self.engine,"lab-one",GEN)
        self.assertEqual(result["services"][role["Config"]["Labels"][d.SERVICE]]["readiness"],"unready")
        self.assertEqual(result["control_effectiveness"],"not_assessed")

    def test_second_scope_same_daemon_cannot_start_while_reserved(self):
        another=self.tmp/"second"
        p=ModelProfile.initialize(another,"lab-two")
        p.stage(json.dumps(config()|{"scope_id":"lab-two"}).encode())
        p.approve("lab-two",GEN)
        self.registry.register(self.engine,another,"lab-two",GEN)
        self.start()
        before=len(self.engine.mutations())
        # Fixed private subnets are occupied even if another scope is registered.
        with self.assertRaisesRegex(d.DeploymentError,"network_collision|container_ownership_denied"):
            self.registry.start(self.engine,"lab-two",GEN)
        self.assertEqual(len(self.engine.mutations()),before)


class PlatformTests(unittest.TestCase):
    def test_windows_fail_closed_before_docker(self):
        out=StringIO()
        with patch("tools.manage_model_deployment.os.name","nt"), redirect_stdout(out):
            self.assertEqual(d.main(["init"]),1)
        self.assertEqual(json.loads(out.getvalue())["reason"],"private_nonroot_required")
