"""H04.2b1 local workload identity and approval authority.

Trusted host only: no admin or agent HTTP routes, no Docker, no OIDC claim.
The caller supplies an approved H03 config from the protected host boundary.
The opaque workload credential is distinct from any gateway/upstream key.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import time

from dashboard.backend.model_gateway_contract import (
    GatewayConfig, RoutePolicyDecision, TrustedAgent, admit,
)
from dashboard.backend.model_provider import (
    FixtureError, ModelResult, ProviderRequest, SyntheticModelBackend,
    _binding, _synthetic, parse_request,
)

_TOKEN = re.compile(r"Bearer ([A-Za-z0-9_-]{43})", re.ASCII)
MAX_TTL_SECONDS = 3600
_TRANSITIONS = {"draft": {"active", "retired"}, "active": {"suspended", "retired"},
                "suspended": {"active", "retired"}, "retired": set()}


class ApprovalError(ValueError):
    """Fixed, sanitized diagnostic."""


@dataclass(frozen=True)
class Prepared:
    outcome: str
    request: ProviderRequest | None = field(default=None, repr=False)


def _valid_config(config: GatewayConfig) -> bool:
    return (config.gateway == "litellm" and len(config.routes) == 1
            and all(_synthetic(route) for route in config.routes)
            and config.generation != "0" * 32)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _private(info):
    # Windows ACL qualification is an operator/deployment requirement.
    return os.name == "nt" or (info.st_uid == os.getuid() and not info.st_mode & 0o077)


def _file(path: Path, *, missing=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing:
            return
        raise ApprovalError("authority_unavailable") from None
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not _private(info)
            or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise ApprovalError("authority_unavailable")


def _schema_version(db):
    rows = db.execute("SELECT schema_version FROM version").fetchall()
    tables = (
        ("real_approvals", "scope,generation,binding"),
        ("real_reservations", "reservation_id,scope,generation,route,binding,agent,request_sha256,input_tokens,output_tokens,cost_microusd"),
        ("real_reconciliations", "reservation_id,state,input_tokens,output_tokens,cost_microusd,receipt_digest"),
        ("real_credential_claims", "reservation_id,state"),
        ("real_destinations", "scope,generation,route,binding"),
        ("real_peer_attempts", "reservation_id,binding"),
        ("real_dispatch_attempts", "reservation_id,destination_binding,body_sha256,claim_sha256,state"),
        ("real_private_deployments", "scope,generation,route,binding,destination_binding,leaf_der_sha256,reviewed_at,expires_at,active"),
        ("real_private_dispatch_reviews", "reservation_id,deployment_binding"),
        ("real_commercial_reviews", "scope,generation,route,binding,approval_binding,destination_binding,leaf_der_sha256,agent,request_sha256,body_sha256,cost_ceiling_microusd,reviewed_at,expires_at,consent_digest,active"),
        ("real_commercial_keys", "review_binding,binding,root_digest,slot_digest"),
        ("real_commercial_reservation_reviews", "reservation_id,review_binding,key_binding"),
        ("real_general_egress_reviews", "scope,generation,route,binding,approval_binding,deployment_binding,destination_binding,leaf_der_sha256,agent,request_sha256,body_sha256,preflight_binding,input_tokens,output_tokens,classification,wire_ceiling_bytes,deployment_reviewed_at,deployment_expires_at,reviewed_at,expires_at,consent_digest,active"),
        ("real_general_egress_keys", "review_binding,binding,root_digest,slot_digest"),
        ("real_general_egress_reservation_reviews", "reservation_id,review_binding,key_binding"),
    )
    if len(rows) != 1 or type(rows[0][0]) is not int or not 1 <= rows[0][0] <= 12:
        raise ApprovalError("authority_unavailable")
    version = rows[0][0]
    # Versions 6, 8, 10 and 12 introduce two tables; other upgrades add one.
    required = (0, 1, 2, 3, 4, 6, 7, 9, 10, 12, 13, 15)[version-1]
    for index, (name, columns) in enumerate(tables):
        marker = db.execute("SELECT type FROM sqlite_master WHERE name=?", (name,)).fetchall()
        if index < required:
            if marker != [("table",)]:
                raise ApprovalError("authority_unavailable")
            db.execute(f"SELECT {columns} FROM {name} LIMIT 0")
        elif marker:
            raise ApprovalError("authority_unavailable")
    return version


def _activate(db, config, binding, previous):
    active = db.execute("SELECT generation FROM approvals WHERE scope=? AND active=1",
                        (config.scope_id,)).fetchall()
    if active != ([] if previous is None else [(previous,)]):
        raise ApprovalError("generation_conflict")
    if db.execute("SELECT 1 FROM approvals WHERE scope=? AND generation=?",
                  (config.scope_id, config.generation)).fetchone():
        raise ApprovalError("generation_conflict")
    db.execute("UPDATE approvals SET active=0 WHERE scope=? AND active=1", (config.scope_id,))
    db.execute("INSERT INTO approvals VALUES (?,?,?,1)",
               (config.scope_id, config.generation, binding))


def _issue(db, config, agent_id, ttl_seconds):
    token = secrets.token_urlsafe(32)
    if db.execute("SELECT 1 FROM identities WHERE scope=? AND generation=? AND agent=?",
                  (config.scope_id, config.generation, agent_id)).fetchone():
        raise ApprovalError("identity_exists")
    db.execute("INSERT INTO identities VALUES (?,?,?,?,?,'draft')",
               (config.scope_id, config.generation, agent_id, _digest(token),
                int(time.time()) + ttl_seconds))
    return token


def _transition(db, config, agent_id, previous, state):
    changed = db.execute("""UPDATE identities SET lifecycle=?
        WHERE scope=? AND generation=? AND agent=? AND lifecycle=?""",
        (state, config.scope_id, config.generation, agent_id, previous))
    if changed.rowcount != 1:
        raise ApprovalError("lifecycle_denied")


def _policy(db, config, agent_id, route_id, allowed):
    if not db.execute("SELECT 1 FROM identities WHERE scope=? AND generation=? AND agent=?",
                      (config.scope_id, config.generation, agent_id)).fetchone():
        raise ApprovalError("identity_denied")
    db.execute("INSERT OR REPLACE INTO policies VALUES (?,?,?,?,?)",
               (config.scope_id, config.generation, agent_id, route_id, int(allowed)))


def _identity_policy(db, config, token, route_id):
    row = db.execute("""SELECT agent,lifecycle,expires FROM identities
        WHERE scope=? AND generation=? AND digest=?""",
        (config.scope_id, config.generation, _digest(token))).fetchone()
    if row is None or row[1] != "active" or type(row[2]) is not int or row[2] <= int(time.time()):
        return None, None
    agent = TrustedAgent(config.scope_id, config.generation, row[0], True)
    policy = db.execute("""SELECT allowed FROM policies
        WHERE scope=? AND generation=? AND agent=? AND route=?""",
        (config.scope_id, config.generation, agent.agent_id, route_id)).fetchone()
    return agent, RoutePolicyDecision(config.scope_id, config.generation, agent.agent_id,
                                      route_id, policy == (1,))


class ApprovalStore:
    """One protected host database, explicit initialization only.

    Identity, lifecycle, independent route policy, current generation,
    and budget reservation use one serialized transaction. Revocation
    prevents future admissions, not previously committed in-flight calls.
    """

    def __init__(self, directory: Path):
        # Parent is explicitly host-owned; never supplied by an agent.
        self._path = Path(directory).absolute() / "model-approvals.sqlite"

    @classmethod
    def initialize(cls, directory: Path):
        store = cls(directory)
        try:
            # Reject linked or non-directory parent; ancestors are checked.
            store._check_directory()
            fd = os.open(store._path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
            with closing(sqlite3.connect(store._path, timeout=0.5)) as db, db:
                db.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE version (schema_version INTEGER NOT NULL);
                    INSERT INTO version VALUES (1);
                    CREATE TABLE approvals (
                        scope TEXT NOT NULL, generation TEXT NOT NULL,
                        binding TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)),
                        PRIMARY KEY(scope,generation));
                    CREATE UNIQUE INDEX active_scope ON approvals(scope) WHERE active=1;
                    CREATE TABLE identities (
                        scope TEXT NOT NULL, generation TEXT NOT NULL, agent TEXT NOT NULL,
                        digest TEXT NOT NULL UNIQUE, expires INTEGER NOT NULL,
                        lifecycle TEXT NOT NULL CHECK(lifecycle IN ('draft','active','suspended','retired')),
                        PRIMARY KEY(scope,generation,agent));
                    CREATE TABLE policies (
                        scope TEXT NOT NULL, generation TEXT NOT NULL, agent TEXT NOT NULL,
                        route TEXT NOT NULL, allowed INTEGER NOT NULL CHECK(allowed IN (0,1)),
                        PRIMARY KEY(scope,generation,agent,route));
                    CREATE TABLE usage (
                        scope TEXT NOT NULL, generation TEXT NOT NULL, route TEXT NOT NULL,
                        requests INTEGER NOT NULL CHECK(requests>=0),
                        tokens INTEGER NOT NULL CHECK(tokens>=0),
                        PRIMARY KEY(scope,generation,route));
                    COMMIT;
                """)
        except (OSError, sqlite3.Error):
            raise ApprovalError("authority_unavailable") from None
        return store

    def _check_directory(self):
        for path in (*reversed(self._path.parent.parents), self._path.parent):
            info = path.lstat()
            if (not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
                raise ApprovalError("authority_unavailable")
        if not _private(self._path.parent.lstat()):
            raise ApprovalError("authority_unavailable")

    @contextmanager
    def _transaction(self):
        try:
            self._check_directory()
            _file(self._path)
            for suffix in ("-journal", "-wal", "-shm"):
                _file(self._path.with_name(self._path.name + suffix), missing=True)
            with closing(sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True,
                                         timeout=0.5)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                _schema_version(db)
                yield db
        except (OSError, sqlite3.Error):
            raise ApprovalError("authority_unavailable") from None

    _accepts_config = staticmethod(_valid_config)

    @classmethod
    def _owned(cls, db, config):
        if not cls._accepts_config(config):
            raise ApprovalError("fixture_config_denied")
        row = db.execute("SELECT generation,binding FROM approvals WHERE scope=? AND active=1",
                         (config.scope_id,)).fetchall()
        if (row != [(config.generation, _binding(config))]
                or (_schema_version(db) >= 2 and db.execute(
                    "SELECT 1 FROM real_approvals WHERE scope=? AND generation=?",
                    (config.scope_id, config.generation)).fetchone())):
            raise ApprovalError("generation_denied")

    def approve(self, config: GatewayConfig, *, previous: str | None = None):
        """Explicit host approval; never renew an existing generation."""
        if not self._accepts_config(config):
            raise ApprovalError("fixture_config_denied")
        with self._transaction() as db:
            _activate(db, config, _binding(config), previous)
            db.executemany("INSERT INTO usage VALUES (?,?,?,0,0)", [
                (config.scope_id, config.generation, route.route_id) for route in config.routes])

    def revoke(self, config: GatewayConfig):
        with self._transaction() as db:
            self._owned(db, config)
            db.execute("UPDATE approvals SET active=0 WHERE scope=? AND generation=?",
                       (config.scope_id, config.generation))

    def issue(self, config: GatewayConfig, agent_id: str, *, ttl_seconds: int = MAX_TTL_SECONDS) -> str:
        """Return a fresh workload credential once; no raw secret at rest."""
        if (type(ttl_seconds) is not int or not 1 <= ttl_seconds <= MAX_TTL_SECONDS
                or not any(agent_id in route.agent_ids for route in config.routes)):
            raise ApprovalError("identity_denied")
        with self._transaction() as db:
            self._owned(db, config)
            return _issue(db, config, agent_id, ttl_seconds)

    def transition(self, config: GatewayConfig, agent_id: str, previous: str, state: str):
        if state not in _TRANSITIONS.get(previous, set()):
            raise ApprovalError("lifecycle_denied")
        with self._transaction() as db:
            self._owned(db, config)
            _transition(db, config, agent_id, previous, state)

    def policy(self, config: GatewayConfig, agent_id: str, route_id: str, allowed: bool):
        """Independent explicit route policy; absent row is deny."""
        if (type(allowed) is not bool or not any(
                route.route_id == route_id and agent_id in route.agent_ids for route in config.routes)):
            raise ApprovalError("route_denied")
        with self._transaction() as db:
            self._owned(db, config)
            _policy(db, config, agent_id, route_id, allowed)

    def _prepare(self, config: GatewayConfig, raw: bytes, authorization: str | None) -> Prepared:
        """Trusted internal admission+reservation; never expose result as an API."""
        if config.gateway == "none":
            return Prepared("model_disabled")
        if not self._accepts_config(config):
            return Prepared("fixture_config_denied")
        credential = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization) == 50 else None
        if credential is None:
            return Prepared("identity_or_scope_denied")
        try:
            request = parse_request(raw)
        except FixtureError:
            return Prepared("invalid_request")
        size = len(request.prompt.encode("utf-8"))
        try:
            with self._transaction() as db:
                self._owned(db, config)
                agent, decision = _identity_policy(db, config, credential.group(1), request.route_id)
                if agent is None:
                    return Prepared("identity_or_scope_denied")
                admission = admit(config, agent, request.route_id, decision=decision,
                                  input_tokens=size, output_tokens=request.max_output_tokens)
                if not admission.allowed:
                    return Prepared(admission.reason)
                route = next(r for r in config.routes if r.route_id == request.route_id)
                reserved = size + request.max_output_tokens
                update = db.execute("""UPDATE usage SET requests=requests+1,tokens=tokens+?
                    WHERE scope=? AND generation=? AND route=? AND requests>=0 AND tokens>=0
                    AND requests<? AND tokens<=?""",
                    (reserved, config.scope_id, config.generation, route.route_id,
                     route.limits.max_requests, route.limits.max_total_tokens-reserved))
                if update.rowcount != 1:
                    return Prepared("budget_denied")
                return Prepared("reserved", ProviderRequest(config.scope_id, config.generation,
                    route.route_id, route.model, request.prompt, request.max_output_tokens,
                    route.limits.timeout_seconds, config.gateway))
        except ApprovalError as exc:
            return Prepared(str(exc))


class AuthorizedSyntheticIngress:
    """Executable local proof of admission, not a deployed agent HTTP API."""

    def __init__(self, config: GatewayConfig, store: ApprovalStore):
        self._config = config
        self._store = store
        self._backend = SyntheticModelBackend(config)

    def request_count(self, route_id: str) -> int:
        return self._backend.request_count(route_id)

    def invoke(self, raw: bytes, *, authorization: str | None) -> ModelResult:
        prepared = self._store._prepare(self._config, raw, authorization)
        if prepared.request is None:
            return ModelResult(prepared.outcome)
        try:
            return ModelResult("synthetic_response", self._backend.dispatch(prepared.request))
        except FixtureError:
            # Reservation stays charged; no fallback or retry.
            return ModelResult("fixture_dispatch_denied")
