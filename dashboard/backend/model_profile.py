"""Trusted POSIX profile staging; never starts a service.

One authority per private root, immutable per-scope/generation staging.
Only explicitly selected role directories are intended for later mounts.
"""
from dataclasses import asdict
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat

from dashboard.backend.model_approval import ApprovalError, ApprovalStore, _valid_config
from dashboard.backend.model_gateway_contract import (
    ContractError, GatewayConfig, MAX_CONFIG_BYTES, parse_config,
)

_ROLES = {
    "ingress": {"route.json", "gateway.key"},
    "gateway": {"model.json", "gateway.key", "upstream.key"},
    "upstream": {"route.json", "upstream.key"},
}
_IDENTIFIER = re.compile(r"[a-z][a-z0-9_-]{0,63}", re.ASCII)
_GENERATION = re.compile(r"[0-9a-f]{32}", re.ASCII)
_GATEWAY = re.compile(rb"sk-[A-Za-z0-9_-]{43}")
_UPSTREAM = re.compile(rb"[A-Za-z0-9_-]{43}")
_COMPLETE = b"profile-staged-v1\n"


class ProfileError(ValueError):
    """Sanitized diagnostic; never includes paths, input or secret values."""


def _platform():
    # Do not infer private Windows ACLs from Python chmod/stat.
    if os.name != "posix":
        raise ProfileError("private_posix_required")


def _walk(path):
    for component in (*reversed(path.parents), path):
        if not stat.S_ISDIR(component.lstat().st_mode):
            raise ProfileError("profile_storage_denied")


def _directory(path):
    _walk(path)
    info = path.lstat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ProfileError("profile_storage_denied")


def _mkdir(path):
    path.mkdir(mode=0o700)
    _directory(path)


def _write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _read(path, maximum):
    _directory(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ProfileError("profile_storage_denied")
        raw = stream.read(maximum + 1)
    if not 1 <= len(raw) <= maximum:
        raise ProfileError("profile_storage_denied")
    return raw


def _config(raw):
    try:
        config = parse_config(raw)
    except ContractError:
        raise ProfileError("profile_config_denied") from None
    if not _valid_config(config):
        raise ProfileError("profile_config_denied")
    return config


def _canonical(config):
    return json.dumps({"schema_version":1, **asdict(config)}, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _model(config):
    return json.dumps({"model": config.routes[0].model}, separators=(",", ":")).encode("utf-8")


class ModelProfile:
    """Host-only staging authority. The root is not a mount or agent workspace."""

    _parse_config = staticmethod(_config)
    _model_payload = staticmethod(_model)
    _gateway_pattern = _GATEWAY
    _gateway_size = 46
    _store = ApprovalStore

    @staticmethod
    def _new_gateway_key():
        return ("sk-" + secrets.token_urlsafe(32)).encode("ascii")

    @staticmethod
    def _gateway_material(key):
        return key[3:]

    def __init__(self, root: Path):
        self._root = Path(root).absolute()
        self._authority = self._root / "authority"
        self._bundles = self._root / "bundles"

    @classmethod
    def initialize(cls, root: Path, scope: str):
        _platform()
        if type(scope) is not str or not _IDENTIFIER.fullmatch(scope):
            raise ProfileError("profile_config_denied")
        profile = cls(root)
        try:
            _walk(profile._root.parent)
            _mkdir(profile._root)
            _mkdir(profile._authority)
            _mkdir(profile._bundles)
            store = ApprovalStore.initialize(profile._authority)
            binding = secrets.token_hex(16)
            with store._transaction() as db:
                db.execute("CREATE TABLE profile_scope (scope TEXT NOT NULL, binding TEXT NOT NULL)")
                db.execute("INSERT INTO profile_scope VALUES (?,?)", (scope, binding))
            _write(profile._root / "binding.json",
                   json.dumps({"scope":scope, "binding":binding}, separators=(",", ":")).encode("ascii"))
        except (OSError, ApprovalError):
            raise ProfileError("profile_storage_denied") from None
        return profile

    def _check(self):
        _platform()
        _directory(self._root)
        _directory(self._authority)
        _directory(self._bundles)
        # Bind one durable authority to this exact provisioned scope/root;
        # swapping a different initialized authority must not reset budgets.
        try:
            raw = _read(self._root / "binding.json", 256)
            binding = json.loads(raw.decode("ascii"))
            if (type(binding) is not dict or set(binding) != {"scope", "binding"}
                    or type(binding["scope"]) is not str or not _IDENTIFIER.fullmatch(binding["scope"])
                    or type(binding["binding"]) is not str or not _GENERATION.fullmatch(binding["binding"])):
                raise ProfileError("profile_config_denied")
        except (UnicodeError, ValueError, RecursionError):
            raise ProfileError("profile_config_denied") from None
        with ApprovalStore(self._authority)._transaction() as db:
            if db.execute("SELECT scope,binding FROM profile_scope").fetchall() != [
                    (binding["scope"], binding["binding"])]:
                raise ProfileError("profile_storage_denied")
            if db.execute("SELECT 1 FROM approvals WHERE scope<>? LIMIT 1", (binding["scope"],)).fetchone():
                raise ProfileError("profile_storage_denied")
        return binding["scope"]

    def _path(self, scope, generation):
        if (type(scope) is not str or not _IDENTIFIER.fullmatch(scope)
                or type(generation) is not str or not _GENERATION.fullmatch(generation)
                or generation == "0"*32):
            raise ProfileError("profile_config_denied")
        return self._bundles / scope / generation

    def stage(self, raw: bytes) -> GatewayConfig:
        """Stage only; no identity, route grant, approval or dispatch."""
        _platform()
        config = self._parse_config(raw)
        try:
            if self._check() != config.scope_id:
                raise ProfileError("profile_config_denied")
            # Retained ledger history also prevents re-staging an approved
            # generation if its role directory was removed. Serialize with CAS.
            with ApprovalStore(self._authority)._transaction() as db:
                if db.execute("SELECT 1 FROM approvals WHERE scope=? AND generation=?",
                              (config.scope_id, config.generation)).fetchone():
                    raise ProfileError("generation_conflict")
                bundle = self._path(config.scope_id, config.generation)
                try:
                    _mkdir(bundle.parent)
                except FileExistsError:
                    _directory(bundle.parent)
                # A partial or complete generation is never overwritten or resumed.
                _mkdir(bundle)
                for role in _ROLES:
                    _mkdir(bundle / role)
                gateway = self._new_gateway_key()
                upstream = secrets.token_urlsafe(32).encode("ascii")
                for role in ("ingress", "upstream"):
                    _write(bundle / role / "route.json", _canonical(config))
                _write(bundle / "gateway" / "model.json", self._model_payload(config))
                for role in ("ingress", "gateway"):
                    _write(bundle / role / "gateway.key", gateway)
                for role in ("gateway", "upstream"):
                    _write(bundle / role / "upstream.key", upstream)
                # Publish last; partial state remains unusable even after process exit.
                _write(bundle / "complete", _COMPLETE)
                return self._load(config.scope_id, config.generation)
        except (OSError, ApprovalError):
            raise ProfileError("profile_storage_denied") from None

    def _load(self, scope, generation):
        bundle = self._path(scope, generation)
        _directory(bundle.parent)
        _directory(bundle)
        if set(p.name for p in bundle.iterdir()) != {*_ROLES, "complete"}:
            raise ProfileError("profile_storage_denied")
        if _read(bundle / "complete", len(_COMPLETE)) != _COMPLETE:
            raise ProfileError("profile_storage_denied")
        for role, names in _ROLES.items():
            directory = bundle / role
            _directory(directory)
            if set(p.name for p in directory.iterdir()) != names:
                raise ProfileError("profile_storage_denied")
        raw = _read(bundle / "ingress" / "route.json", MAX_CONFIG_BYTES)
        config = self._parse_config(raw)
        if (scope, generation) != (config.scope_id, config.generation):
            raise ProfileError("profile_config_denied")
        if (raw != _canonical(config)
                or _read(bundle / "upstream" / "route.json", MAX_CONFIG_BYTES) != raw
                or _read(bundle / "gateway" / "model.json", MAX_CONFIG_BYTES) != self._model_payload(config)):
            raise ProfileError("profile_config_denied")
        gateway = _read(bundle / "ingress" / "gateway.key", self._gateway_size)
        upstream = _read(bundle / "upstream" / "upstream.key", 43)
        if (not self._gateway_pattern.fullmatch(gateway) or not _UPSTREAM.fullmatch(upstream)
                or not hmac.compare_digest(gateway, _read(bundle / "gateway" / "gateway.key", self._gateway_size))
                or not hmac.compare_digest(upstream, _read(bundle / "gateway" / "upstream.key", 43))
                or hmac.compare_digest(self._gateway_material(gateway), upstream)):
            raise ProfileError("profile_credential_denied")
        return config

    def load(self, scope, generation) -> GatewayConfig:
        """Revalidate exact staged role layout; returns config only, not keys."""
        try:
            if self._check() != scope:
                raise ProfileError("profile_config_denied")
            return self._load(scope, generation)
        except (OSError, ApprovalError):
            raise ProfileError("profile_storage_denied") from None

    def approve(self, scope, generation, *, previous=None):
        """Explicit expected-generation CAS using the sole durable authority."""
        config = self.load(scope, generation)
        try:
            self._store(self._authority).approve(config, previous=previous)
        except ApprovalError as error:
            raise ProfileError(str(error)) from None

    def revoke(self, scope, generation):
        # Revocation must still work if role files have become invalid or absent.
        # The exact approved config is required by the authority; use a separate
        # explicit trusted config input via revoke_config in that case.
        self.revoke_config(self.load(scope, generation))

    def revoke_config(self, config):
        """Emergency host-owned config path; never accepts untrusted agent input."""
        try:
            if self._check() != config.scope_id:
                raise ProfileError("profile_config_denied")
            self._store(self._authority).revoke(config)
        except (OSError, ApprovalError) as error:
            raise ProfileError(str(error) if isinstance(error, ApprovalError)
                               else "profile_storage_denied") from None
