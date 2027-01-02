"""Trusted terminal-only synthetic model deployment (no dashboard/agent API)."""
import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import subprocess

import yaml

from dashboard.backend.model_approval import ApprovalError, ApprovalStore, _file, _binding, _schema_version
from dashboard.backend.bifrost_model_http import BifrostApprovalStore
from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.bifrost_model_route import _ALIAS
from dashboard.backend.model_profile import ModelProfile, ProfileError, _directory, _mkdir, _read, _write
from dashboard.backend.model_runtime import (
    WORKLOAD_NET, GATEWAY_NET, UPSTREAM_NET, INGRESS_IP, INGRESS_GATEWAY_IP,
    GATEWAY_IP, GATEWAY_UPSTREAM_IP, UPSTREAM_IP, WORKLOAD_IP, _MODEL,
)
from tools.validate_manifest import ROOT

PROJECT = "com.docker.compose.project"
SERVICE = "com.docker.compose.service"
NETWORK = "com.docker.compose.network"
SCOPE = "io.agentrange.model.scope"
GEN = "io.agentrange.model.generation"
LEASE = "io.agentrange.model.deployment"
MODE = "com.docker.network.bridge.gateway_mode_ipv4"
PROVIDER = "io.agentrange.model.provider"
PROFILE = "synthetic-model-candidate"
SPEC = ROOT / "compose.model-gateway.candidate.yaml"
SPEC_SHA = "00fda9a8de2f460d6bd9880c5d259b5108345fd50cb2d62264f8476f5b348bfb"
BIFROST_PROFILE = "bifrost-model-candidate"
BIFROST_SPEC = ROOT / "compose.bifrost-model-gateway.candidate.yaml"
BIFROST_SPEC_SHA = "b62c6916de7194db00b159c07b2c0a57c02a63b24a9e3c1a854e345698b22705"
NETS = {"model-workload": WORKLOAD_NET, "model-gateway-front": GATEWAY_NET,
        "model-gateway-back": UPSTREAM_NET}
SERVICES = {
    "model-workload": {"model-workload": WORKLOAD_IP},
    "model-ingress": {"model-workload": INGRESS_IP, "model-gateway-front": INGRESS_GATEWAY_IP},
    "model-gateway": {"model-gateway-front": GATEWAY_IP, "model-gateway-back": GATEWAY_UPSTREAM_IP},
    "model-upstream": {"model-gateway-back": UPSTREAM_IP},
}
_ID = re.compile(r"[0-9a-f]{64}", re.ASCII)
_SCOPE = re.compile(r"[a-z][a-z0-9_-]{0,63}", re.ASCII)
_GEN = re.compile(r"[0-9a-f]{32}", re.ASCII)
_IO = (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError, sqlite3.Error, subprocess.SubprocessError, RecursionError)


class DeploymentError(ValueError):
    """Fixed diagnostic only; never include raw daemon output or mount paths."""


def _fail(reason):
    raise DeploymentError(reason)


def _posix():
    if os.name != "posix" or os.getuid() == 0 or os.getgid() == 0:
        _fail("private_nonroot_required")


def _scope(scope, generation):
    if (type(scope) is not str or not _SCOPE.fullmatch(scope)
            or type(generation) is not str or not _GEN.fullmatch(generation)
            or generation == "0"*32):
        _fail("deployment_input_denied")


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _json(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                _fail("inventory_denied")
            obj[key] = value
        return obj
    return json.loads(raw, object_pairs_hook=unique)


def _daemon(engine):
    engine.check_identity()
    version = engine._run("info", "--format", "{{.OSType}} {{.ServerVersion}}").strip()
    match = re.fullmatch(r"linux (\d+)\.\d+\.\d+(?:[-+][A-Za-z0-9.+-]+)?", version)
    if not match or int(match[1]) < 28:
        _fail("docker_28_linux_required")
    return _digest(engine.identity.server_id)


def _provider(provider):
    if type(provider) is not str or provider not in ("litellm", "bifrost"):
        _fail("deployment_provider_denied")
    return provider


def _candidate(provider):
    if _provider(provider) == "bifrost":
        return BIFROST_SPEC, BIFROST_SPEC_SHA, BIFROST_PROFILE
    return SPEC, SPEC_SHA, PROFILE


def _labels(row):
    labels = {PROJECT:row["project"], SCOPE:row["scope"], GEN:row["generation"], LEASE:row["lease"]}
    # Exact compatibility for existing LiteLLM leases/resources. Bifrost has
    # an additional mandatory provider marker on both resource kinds.
    if _provider(row["provider"]) == "bifrost":
        labels[PROVIDER] = "bifrost"
    return labels


def _mounts(root, scope, gen, service):
    if service == "model-workload":
        return {}
    path = root / "bundles" / scope / gen
    mounts = {"/run/model-role": (str(path/service.removeprefix("model-")), False)}
    if service == "model-ingress":
        mounts["/run/model-authority"] = (str(root/"authority"), True)
    return mounts


@contextmanager
def _profile_authority(root, scope, generation, provider="litellm"):
    """Resolve the exact protected synthetic profile inside its authority lock."""
    _scope(scope,generation)
    root = Path(root).absolute()
    if (root.resolve(strict=True) != root or root.is_relative_to(ROOT)
            or "$" in str(root) or any(ord(c)<32 for c in str(root))):
        _fail("profile_root_denied")
    if _provider(provider) == "bifrost":
        profile, store, alias_pattern = BifrostModelProfile(root), BifrostApprovalStore, _ALIAS
    else:
        profile, store, alias_pattern = ModelProfile(root), ApprovalStore, _MODEL
    with store(root/"authority")._transaction() as db:
        checked_scope, binding = profile._check_locked(db)
        if checked_scope != scope:
            _fail("profile_binding_denied")
        yield root, binding, profile, store, db, alias_pattern


def _profile_material_held(authority, scope, generation, *, check_seal):
    """Revalidate the exact role bytes using the caller's still-held authority."""
    root, binding, profile, store, db, alias_pattern = authority
    if not db.in_transaction or profile._check_locked(db) != (scope, binding):
        _fail("profile_binding_denied")
    if check_seal:
        config, sealed = profile._load_for_review(db, scope, generation, binding)
    else:
        config, sealed = profile._load(scope, generation), False
    if not alias_pattern.fullmatch(config.routes[0].model):
        _fail("runtime_model_denied")
    # Matching non-root host IDs are a precondition, not proof of daemon mapping.
    for service in SERVICES:
        for source,_ in _mounts(root,scope,generation,service).values():
            directory=Path(source)
            _directory(directory)
            entries=list(directory.iterdir())
            if directory==root/"authority" and not {p.name for p in entries} <= {
                    "model-approvals.sqlite","model-approvals.sqlite-journal",
                    "model-approvals.sqlite-wal","model-approvals.sqlite-shm"}:
                _fail("runtime_authority_mount_denied")
            for path in entries:
                _file(path)
            for path in (directory,*entries):
                info=path.lstat()
                if info.st_uid != os.getuid() or info.st_gid != os.getgid():
                    _fail("runtime_owner_denied")
    commitment = (db.execute("SELECT commitment FROM profile_bundle_seals "
                             "WHERE scope=? AND generation=?", (scope, generation)).fetchone()[0]
                  if sealed else None)
    return (root, binding, sealed, commitment), config


def _profile_check_held(authority, scope, generation, *, check_seal):
    details, config = _profile_material_held(authority, scope, generation, check_seal=check_seal)
    authority[3]._owned(authority[4], config)
    return details


def _profile_history_held(authority, scope, generation):
    """Historical equality only, never a deployment or ingress authorization."""
    details, config = _profile_material_held(authority, scope, generation, check_seal=True)
    _, _, _, store, db, _ = authority
    if not details[2] or not store._accepts_config(config):
        _fail("profile_binding_denied")
    rows = db.execute("SELECT binding,active FROM approvals WHERE scope=? AND generation=?",
                      (scope, generation)).fetchall()
    if (len(rows) != 1 or rows[0][0] != _binding(config)
            or type(rows[0][1]) is not int or rows[0][1] not in (0, 1)
            or (_schema_version(db) >= 2 and db.execute(
                "SELECT 1 FROM real_approvals WHERE scope=? AND generation=?",
                (scope, generation)).fetchone())):
        _fail("profile_binding_denied")
    if rows[0][1] == 1:
        store._owned(db, config)
    return (*details, "active" if rows[0][1] else "revoked")


@contextmanager
def _profile_review_details(root, scope, generation, provider="litellm", *, check_seal=False):
    """Legacy H04 consistency or H05 sealed review, in one transaction."""
    with _profile_authority(root, scope, generation, provider) as authority:
        yield _profile_check_held(authority, scope, generation, check_seal=check_seal)


@contextmanager
def _profile_review(root, scope, generation, provider="litellm", *, check_seal=False):
    with _profile_review_details(root, scope, generation, provider, check_seal=check_seal) as details:
        yield details[:3]


def _profile(root, scope, generation, provider="litellm"):
    """Legacy H04 revalidation; no reservation or sealed management assertion."""
    with _profile_review(root, scope, generation, provider) as (root, binding, _):
        return root, binding


def _render(row):
    spec, digest, _ = _candidate(row["provider"])
    raw=spec.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        _fail("candidate_changed")
    doc=yaml.safe_load(raw)
    root=Path(row["root"])
    labels={k:v for k,v in _labels(row).items() if k!=PROJECT}
    for name,service in doc["services"].items():
        service["labels"]=dict(labels)
        service["user"]=f"{os.getuid()}:{os.getgid()}"
        service["build"]["context"]=str(ROOT)
        if row["provider"] == "bifrost" and name == "model-gateway":
            service["tmpfs"] = ["/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
                               "/app/data:" + _data_tmpfs()]
        expected=_mounts(root,row["scope"],row["generation"],name)
        for mount in service["volumes"]:
            mount["source"]=expected[mount["target"]][0]
    for net in doc["networks"].values():
        net["labels"]=dict(labels)
    doc.pop("x-runtime")
    encoded=json.dumps(doc,separators=(",",":"),sort_keys=True).encode()
    if b"${" in encoded or b"$" in encoded:
        _fail("candidate_interpolation_denied")
    return encoded


def _ids(engine,*args):
    rows=engine._run(*args,"--no-trunc","--format","{{.ID}}").splitlines()
    if len(rows)>128 or len(set(rows))!=len(rows) or any(not _ID.fullmatch(r) for r in rows):
        _fail("inventory_denied")
    return set(rows)


def _inspect(engine,kind,ids):
    if not ids:
        return []
    items=_json(engine._run(kind,"inspect",*sorted(ids)))
    if (type(items) is not list or len(items)!=len(ids)
            or {item["Id"] for item in items}!=ids):
        _fail("inventory_denied")
    return items


def _project_ids(engine,project):
    return (_ids(engine,"container","ls","--all","--filter",f"label={PROJECT}={project}")
            | _ids(engine,"container","ls","--all","--filter",f"name={project}"))


def _matches(labels,expected):
    return (type(labels) is dict and labels.get(PROVIDER) == expected.get(PROVIDER)
            and all(labels.get(k)==v for k,v in expected.items()))


def _data_tmpfs():
    return f"rw,noexec,nosuid,nodev,size=128m,mode=0700,uid={os.getuid()},gid={os.getgid()}"


def _tmpfs_options(value):
    # Docker inspect may normalize the size to bytes. No extra/missing or
    # duplicate options and no arbitrary sizes, UID/GID or mount destinations.
    parts = value.replace("size=67108864", "size=64m").replace("size=134217728", "size=128m").split(",")
    if len(parts) != len(set(parts)):
        _fail("runtime_mount_denied")
    return set(parts)


def _check_tmpfs(host, item, row, role):
    expected = {"/tmp": "rw,noexec,nosuid,nodev,size=64m,mode=1777"}
    if row["provider"] == "bifrost" and role == "model-gateway":
        expected["/app/data"] = _data_tmpfs()
    temp = host.get("Tmpfs") or {}
    if set(temp) != set(expected) or any(_tmpfs_options(temp[p]) != _tmpfs_options(v)
                                         for p,v in expected.items()):
        _fail("runtime_mount_denied")
    mounts, seen = {}, set()
    for mount in item["Mounts"]:
        dest = mount["Destination"]
        if dest in seen:
            _fail("runtime_mount_denied")
        seen.add(dest)
        if mount["Type"] == "tmpfs" and dest in expected and mount["RW"] is True:
            continue
        if mount["Type"] != "bind" or dest in expected:
            _fail("runtime_mount_denied")
        mounts[dest] = (mount["Source"], mount["RW"])
    return mounts


def _check_bifrost_runtime(item, role):
    # Structural binding only, actual image/layer provenance is H04.3d.
    config = item["Config"]
    if role == "model-gateway":
        entry, cmd, health = ["/agent-range-bifrost"], [], ["CMD","/agent-range-bifrost","probe"]
    else:
        entry = ["python","-m","dashboard.backend.bifrost_model_runtime"]
        cmd = [role.removeprefix("model-")]
        health = ["CMD",*entry,"probe",*cmd]
    actual_cmd = config["Cmd"]
    cmd_valid = actual_cmd in (None, []) if role == "model-gateway" else actual_cmd == cmd
    if (config.get("Entrypoint") != entry or not cmd_valid
            or (config.get("Healthcheck") or {}).get("Test") != health):
        _fail("runtime_provider_denied")


def _inventory(engine,row,*,preflight=False):
    """Reject collision or foreign ownership; only fixed IDs leave this boundary."""
    engine.check_identity()
    containers=_inspect(engine,"container",_project_ids(engine,row["project"]))
    networks=_inspect(engine,"network",_ids(engine,"network","ls"))
    expected=_labels(row)
    own_nets={}
    own_containers={}
    for net in networks:
        name=net["Name"]
        labels=net.get("Labels") or {}
        config=net["IPAM"].get("Config") or []
        blocks=[ipaddress.ip_network(x["Subnet"],strict=False) for x in config]
        if not blocks and net.get("Driver") not in ("host","null"):
            _fail("network_inventory_unknown")
        overlap=any(b.version==4 and b.overlaps(ipaddress.ip_network(n)) for b in blocks for n in NETS.values())
        project_net=(labels.get(PROJECT)==row["project"] or name.startswith(row["project"]+"_"))
        if not project_net:
            if preflight and overlap:
                _fail("network_collision")
            continue
        role=labels.get(NETWORK)
        if (preflight or not row["lease"] or role not in NETS or role in own_nets
                or name!=f'{row["project"]}_{role}' or not _matches(labels,expected)
                or net["Driver"]!="bridge" or net["Internal"] is not True
                or net["EnableIPv6"] is not False or net["Options"].get(MODE)!="isolated"
                or blocks!=[ipaddress.ip_network(NETS[role])]):
            _fail("network_ownership_denied")
        own_nets[role]=net
    root=Path(row["root"])
    for item in containers:
        labels=item["Config"]["Labels"]
        role=labels.get(SERVICE)
        if (preflight or not row["lease"] or role not in SERVICES or role in own_containers
                or not _matches(labels,expected)
                or labels.get("com.docker.compose.oneoff","").lower()!="false"
                or item["Name"]!=f'/{row["project"]}-{role}-1'):
            _fail("container_ownership_denied")
        host=item["HostConfig"]
        if (host["Privileged"] is not False or host["ReadonlyRootfs"] is not True
                or set(host["CapDrop"] or [])!={"ALL"} or host.get("CapAdd")
                or host.get("PortBindings") or host.get("PublishAllPorts")
                or set(host.get("SecurityOpt") or []) not in ({"no-new-privileges:true"},{"no-new-privileges"})
                or host.get("Sysctls",{}).get("net.ipv4.ip_forward")!="0"
                or host.get("Dns")!=["127.0.0.1"]
                or host.get("LogConfig",{}).get("Type")!="none"
                or host.get("RestartPolicy",{}).get("Name") not in ("no","")
                or host.get("NetworkMode") not in {f'{row["project"]}_{n}' for n in SERVICES[role]}
                or item["Config"]["User"]!=f"{os.getuid()}:{os.getgid()}"):
            _fail("runtime_boundary_denied")
        if row["provider"] == "bifrost":
            _check_bifrost_runtime(item, role)
        mounts = _check_tmpfs(host, item, row, role)
        if mounts!=_mounts(root,row["scope"],row["generation"],role):
            _fail("runtime_mount_denied")
        endpoints=item["NetworkSettings"]["Networks"] or {}
        expected_names={f'{row["project"]}_{n}':ip for n,ip in SERVICES[role].items()}
        if not set(endpoints)<=set(expected_names):
            _fail("runtime_network_denied")
        if item["State"]["Running"] is True and (
                set(endpoints)!=set(expected_names)
                or any(ep["IPAddress"]!=expected_names[name] for name,ep in endpoints.items())):
            _fail("runtime_network_denied")
        for name,ep in endpoints.items():
            netrole=name.removeprefix(row["project"]+"_")
            if netrole not in own_nets or ep["NetworkID"]!=own_nets[netrole]["Id"]:
                _fail("runtime_network_denied")
        own_containers[role]=item
    # No unregistered network members (including an acceptance probe).
    for netrole,net in own_nets.items():
        members=set((net.get("Containers") or {}).keys())
        permitted={item["Id"] for service,item in own_containers.items() if netrole in SERVICES[service]}
        running={item["Id"] for service,item in own_containers.items()
                 if netrole in SERVICES[service] and item["State"]["Running"] is True}
        if not running<=members<=permitted:
            _fail("network_membership_denied")
    engine.check_identity()
    return own_containers,own_nets


def _observation(row,containers,observed_at):
    states={}
    for role in SERVICES:
        item=containers.get(role)
        state=item["State"] if item else None
        if state is None:
            deployment,readiness="absent","unknown"
        elif state["Running"] is True and state["Status"]=="running":
            deployment="running"
            readiness={"healthy":"ready","unhealthy":"unready","starting":"starting"}.get(
                (state.get("Health") or {}).get("Status"),"unknown")
        elif state["Status"] in ("created","exited","dead"):
            deployment,readiness="stopped","unknown"
        else:
            deployment,readiness="unknown","unknown"
        states[role]={"deployment":deployment,"readiness":readiness}
    return {"scope_id":row["scope"],"generation":row["generation"],"provider":row["provider"],"observed_at":observed_at.isoformat(),
            "source":"trusted_docker_inventory","services":states,"control_effectiveness":"not_assessed"}


class Registry:
    """Fixed per-account registry. No automatic reinitialization, no release API."""
    _active_locks = {}

    def __init__(self,directory):
        self.path=Path(directory).absolute()
        self.db=self.path/"deployments.sqlite"

    def initialize(self):
        _posix()
        _mkdir(self.path)
        _write(self.path/"lock",b"model-deployment-v1")
        _write(self.db,b"")
        with closing(sqlite3.connect(self.db)) as db,db:
            db.executescript("""CREATE TABLE version (version INTEGER NOT NULL);
            INSERT INTO version VALUES(2);
            CREATE TABLE deployments (scope TEXT PRIMARY KEY, root TEXT NOT NULL UNIQUE,
              binding TEXT NOT NULL UNIQUE, daemon TEXT NOT NULL, project TEXT NOT NULL UNIQUE,
              generation TEXT NOT NULL, lease TEXT,
              provider TEXT NOT NULL DEFAULT 'litellm' CHECK(provider IN ('litellm','bifrost')));
            CREATE UNIQUE INDEX live_slot ON deployments(daemon) WHERE lease IS NOT NULL;""")

    def _lock_identity(self):
        """Verify private registry paths and snapshot their filesystem identity."""
        _directory(self.path)
        _file(self.path/"lock")
        _file(self.db)
        for suffix in ("-journal","-wal","-shm"):
            _file(self.db.with_name(self.db.name+suffix),missing=True)
        return (self.path, *( (info.st_dev,info.st_ino) for info in
                (self.path.lstat(),(self.path/"lock").lstat(),self.db.lstat()) ))

    def _require_active(self,db):
        """Only the live connection from a held registry lock may enter effects."""
        active=self._active_locks.get(db)
        if active is None:
            _fail("deployment_lock_required")
        identity,lock=active
        if lock.closed or identity!=self._lock_identity():
            _fail("deployment_lock_changed")
        info=os.fstat(lock.fileno())
        if (info.st_dev,info.st_ino)!=identity[2]:
            _fail("deployment_lock_changed")

    def _require_locked(self,db):
        self._require_active(db)
        if db.in_transaction or db.execute("PRAGMA query_only").fetchone()[0]!=0:
            _fail("deployment_write_context_required")

    @contextmanager
    def locked(self):
        _posix()
        import fcntl
        identity=self._lock_identity()
        with (self.path/"lock").open("rb") as lock:
            try:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                _fail("deployment_busy")
            info=os.fstat(lock.fileno())
            if (info.st_dev,info.st_ino)!=identity[2] or identity!=self._lock_identity():
                _fail("deployment_lock_changed")
            with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=.5)) as db:
                if identity!=self._lock_identity():
                    _fail("deployment_lock_changed")
                db.row_factory=sqlite3.Row
                self._version(db)
                self._active_locks[db]=(identity,lock)
                try:
                    yield db
                finally:
                    del self._active_locks[db]

    @staticmethod
    def _version(db):
        versions = [tuple(r) for r in db.execute("SELECT version FROM version")]
        if versions not in ([(1,)], [(2,)]):
            _fail("registry_denied")
        version = versions[0][0]
        columns = [r[1] for r in db.execute("PRAGMA table_info(deployments)")]
        expected = ["scope","root","binding","daemon","project","generation","lease"]
        if version == 2:
            expected.append("provider")
        if columns != expected:
            _fail("registry_denied")
        return version

    def upgrade(self):
        """Explicit atomic v1 -> v2, preserve every legacy LiteLLM lease."""
        with self.locked() as db:
            if self._version(db) != 1:
                _fail("registry_upgrade_denied")
            # DDL and version change must be in the same explicit transaction.
            db.execute("BEGIN IMMEDIATE")
            with db:
                db.execute("ALTER TABLE deployments ADD COLUMN provider TEXT NOT NULL "
                           "DEFAULT 'litellm' CHECK(provider IN ('litellm','bifrost'))")
                db.execute("UPDATE version SET version=2")
                if self._version(db) != 2:
                    _fail("registry_upgrade_denied")

    @staticmethod
    def _row(db,scope):
        row=db.execute("SELECT * FROM deployments WHERE scope=?",(scope,)).fetchone()
        if not row:
            _fail("scope_unregistered")
        row=dict(row)
        row.setdefault("provider","litellm")  # v1 rows predate Bifrost
        _provider(row["provider"])
        _scope(row["scope"],row["generation"])
        if (not _GEN.fullmatch(row["binding"]) or not _ID.fullmatch(row["daemon"])
                or row["project"]!="eas-model-"+_digest(scope)[:24]
                or not Path(row["root"]).is_absolute()
                or (row["lease"] is not None and not _GEN.fullmatch(row["lease"]))):
            _fail("registry_denied")
        return row

    def register(self,engine,root,scope,generation,*,provider="litellm"):
        _provider(provider)
        with self.locked() as db:
            version = self._version(db)
            if version == 1 and provider != "litellm":
                _fail("registry_upgrade_required")
            root,binding=_profile(root,scope,generation,provider)
            daemon=_daemon(engine)
            try:
                with db:
                    values = (scope,str(root),binding,daemon,"eas-model-"+_digest(scope)[:24],generation)
                    if version == 1:
                        db.execute("INSERT INTO deployments VALUES (?,?,?,?,?,?,NULL)", values)
                    else:
                        db.execute("INSERT INTO deployments VALUES (?,?,?,?,?,?,NULL,?)", (*values,provider))
            except sqlite3.IntegrityError:
                _fail("registration_conflict")

    def start(self,engine,scope,generation,*,provider="litellm"):
        _scope(scope,generation)
        _provider(provider)
        with self.locked() as db:
            return self._start_locked(db,engine,scope,generation,provider=provider)

    def _start_locked(self,db,engine,scope,generation,*,provider="litellm",_revalidate=None):
        """Internal H04 first-apply path; not a managed authorization entry.

        The private claim coordinator alone supplies a held-context revalidator.
        Legacy direct start independently opens its normal approval checks.
        """
        self._require_locked(db)
        _scope(scope,generation)
        _provider(provider)
        version = self._version(db)
        if version == 1 and provider != "litellm":
            _fail("registry_upgrade_required")
        previous=self._row(db,scope)
        if previous["daemon"]!=_daemon(engine):
            _fail("daemon_conflict")
        if previous["lease"]:
            _fail("deployment_already_reserved")
        if previous["provider"] != provider and previous["generation"] == generation:
            _fail("deployment_provider_denied")
        def check(row):
            if _revalidate is not None:
                return _revalidate(row)
            return _profile(row["root"],scope,generation,provider)

        root,binding=check(previous)
        if binding!=previous["binding"]:
            _fail("profile_binding_denied")
        _inventory(engine,previous,preflight=True)
        row=dict(previous,generation=generation,lease=secrets.token_hex(16),provider=provider)
        encoded=_render(row)
        self._require_locked(db)
        if _revalidate is not None and check(previous)!=(root,binding):
            _fail("deployment_preflight_changed")
        try:
            db.execute("BEGIN IMMEDIATE")
            with db:
                if self._version(db)!=version or self._row(db,scope)!=previous:
                    _fail("deployment_preflight_changed")
                if version == 1:
                    cursor=db.execute("UPDATE deployments SET generation=?,lease=? WHERE scope=? AND lease IS NULL",
                                      (generation,row["lease"],scope))
                else:
                    cursor=db.execute("UPDATE deployments SET generation=?,lease=?,provider=? WHERE scope=? AND lease IS NULL",
                                      (generation,row["lease"],provider,scope))
                if cursor.rowcount!=1:
                    _fail("deployment_preflight_changed")
        except sqlite3.IntegrityError:
            _fail("deployment_slot_reserved")
        # Durable lease before any Docker mutation. Failures never clear it.
        self._require_locked(db)
        if _revalidate is not None and check(row)!=(root,binding):
            _fail("deployment_preflight_changed")
        manifest=self.path/f'compose-{row["lease"]}.json'
        _write(manifest,encoded)
        args=("compose","--project-name",row["project"],"--project-directory",str(self.path),
              "--file",str(manifest),"--profile",_candidate(provider)[2])
        engine.check_identity()
        engine._run(*args,"config","--quiet",capture=False,timeout=30)
        engine.check_identity()
        _inventory(engine,row,preflight=True)
        self._require_locked(db)
        if (self._version(db)!=version or self._row(db,scope)!=row
                or _render(row)!=_read(manifest,65536)
                or check(row)!=(root,binding)):
            _fail("deployment_preflight_changed")
        self._require_locked(db)
        engine.check_identity()
        engine._run(*args,"up","--detach","--build","--no-recreate",capture=False,timeout=600)
        observed_at=datetime.now(timezone.utc)
        containers,nets=_inventory(engine,row)
        self._require_locked(db)
        if self._row(db,scope)!=row:
            _fail("deployment_preflight_changed")
        if set(containers)!=set(SERVICES) or set(nets)!=set(NETS):
            _fail("deployment_incomplete")
        return _observation(row,containers,observed_at)

    def _restart_locked(self, db, engine, scope, generation, *, provider, _expected_row,
                        _resources, _revalidate, _authority):
        """Private claimed restart only; no lease write, start fallback or cleanup.

        The caller retains the exact live claim and current sealed authority.
        Recreating containers invalidates the old inventory witness, so post-
        effect checks use held authority plus fresh owned inventory separately.
        """
        self._require_active(db)
        if (not db.in_transaction or db.execute("PRAGMA query_only").fetchone()[0] != 1
                or not callable(_revalidate) or not callable(_authority)):
            _fail("deployment_restart_context_required")
        _scope(scope, generation)
        _provider(provider)
        row = self._row(db, scope)
        if (row != _expected_row or row["generation"] != generation or row["provider"] != provider
                or not row["lease"] or row["daemon"] != _daemon(engine)):
            _fail("deployment_restart_identity_changed")
        manifest = self.path/f'compose-{row["lease"]}.json'

        def identity():
            self._require_active(db)
            if (not db.in_transaction or db.execute("PRAGMA query_only").fetchone()[0] != 1
                    or self._row(db, scope) != row or _read(manifest, 65536) != _render(row)
                    or _daemon(engine) != row["daemon"]):
                _fail("deployment_restart_identity_changed")

        identity()
        _revalidate()
        args = ("compose", "--project-name", row["project"], "--project-directory", str(self.path),
                "--file", str(manifest), "--profile", _candidate(provider)[2])
        engine._run(*args, "config", "--quiet", capture=False, timeout=30)
        # Config is not permission to mutate. Recheck exact original inventory,
        # durable claim, current authority and freshness after that process.
        identity()
        _revalidate()
        engine.check_identity()
        engine._run(*args, "up", "--detach", "--no-build", "--pull", "never", "--force-recreate",
                    "--no-deps", *sorted(SERVICES), capture=False, timeout=600)
        identity()
        _authority()
        containers, networks = _inventory(engine, row)
        if set(containers) != set(SERVICES) or set(networks) != set(NETS):
            _fail("deployment_restart_incomplete")
        current_networks = tuple(sorted((role, item["Id"]) for role, item in networks.items()))
        old_ids = {item_id for _, item_id in _resources[0]}
        if (current_networks != _resources[1]
                or old_ids.intersection(item["Id"] for item in containers.values())):
            _fail("deployment_restart_resources_changed")
        identity()
        _authority()
        return _observation(row, containers, datetime.now(timezone.utc))

    def status(self,engine,scope,generation,*,provider="litellm"):
        _scope(scope,generation)
        _provider(provider)
        with self.locked() as db:
            row=self._row(db,scope)
            if row["provider"]!=provider or row["generation"]!=generation or row["daemon"]!=_daemon(engine):
                _fail("deployment_identity_conflict")
            observed_at=datetime.now(timezone.utc)
            containers,_=_inventory(engine,row)
            return _observation(row,containers,observed_at)

    def stop(self,engine,scope,generation,*,provider="litellm"):
        _scope(scope,generation)
        _provider(provider)
        with self.locked() as db:
            row=self._row(db,scope)
            if row["provider"]!=provider or row["generation"]!=generation or row["daemon"]!=_daemon(engine):
                _fail("deployment_identity_conflict")
            if not row["lease"]:
                _fail("deployment_not_reserved")
            containers,nets=_inventory(engine,row)
            for role in SERVICES:
                item=containers.get(role)
                if item:
                    engine.check_identity()
                    if item["State"]["Running"] is True:
                        engine._run("container","stop",item["Id"],capture=False,timeout=45)
                    engine.check_identity()
                    engine._run("container","rm",item["Id"],capture=False,timeout=30)
            # Re-inspect before removing any exact network ID.
            remaining,nets=_inventory(engine,row)
            if remaining:
                _fail("cleanup_incomplete")
            for net in nets.values():
                engine.check_identity()
                engine._run("network","rm",net["Id"],capture=False,timeout=30)
            observed_at=datetime.now(timezone.utc)
            if any(_inventory(engine,row)):
                _fail("cleanup_incomplete")
            with db:
                db.execute("UPDATE deployments SET lease=NULL WHERE scope=?",(scope,))
            return _observation(row,{},observed_at)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("init")
    sub.add_parser("upgrade")
    for action in ("register","start","status","stop"):
        cmd=sub.add_parser(action)
        cmd.add_argument("scope")
        cmd.add_argument("generation")
        cmd.add_argument("--provider", choices=("litellm","bifrost"), default="litellm")
        if action=="register":
            cmd.add_argument("--root",type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        _posix()
        registry=Registry(Path.home()/".agent-range-model-deployments")
        if args.action=="init":
            registry.initialize()
            result={"status":"ok","operation":"init"}
        elif args.action=="upgrade":
            registry.upgrade()
            result={"status":"ok","operation":"upgrade"}
        else:
            # The Docker adapter is imported only in this trusted CLI path.
            from dashboard.backend.free_lab_engine import Engine
            engine=Engine()
            if args.action=="register":
                registry.register(engine,args.root,args.scope,args.generation,provider=args.provider)
                result={"status":"ok","operation":"register"}
            else:
                result=getattr(registry,args.action)(engine,args.scope,args.generation,provider=args.provider)
        print(json.dumps(result))
        return 0
    except DeploymentError as error:
        print(json.dumps({"status":"denied","reason":str(error)}))
    except (ProfileError,ApprovalError,*_IO):
        print(json.dumps({"status":"denied","reason":"deployment_unavailable"}))
    return 1


if __name__=="__main__":
    raise SystemExit(main())
