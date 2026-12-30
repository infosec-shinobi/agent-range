"""H05a1: closed desired gateway selection, not runtime authority.

No storage, credentials, Docker, observation, approval or model invocation.
The expected scope must be resolved by a trusted host caller, never derived
from the submitted document. A later owner workflow must authorize its edit.
"""
from dataclasses import dataclass
import json
import re
from typing import Literal

from dashboard.backend.model_gateway_contract import Gateway

MAX_SELECTION_BYTES = 2048
MAX_REVISION = 2**53 - 1
_SCOPE = re.compile(r"[a-z][a-z0-9_-]{0,63}", re.ASCII)


class SelectionError(ValueError):
    """Fixed diagnostics; never reflect submitted values."""


@dataclass(frozen=True, repr=False)
class DesiredSelection:
    scope_id: str
    gateway: Gateway
    upstream: Literal["synthetic"] | None
    opt_in: bool

    def __post_init__(self):
        _validate_scope(self.scope_id)
        if type(self.gateway) is not str or type(self.opt_in) is not bool:
            raise SelectionError("invalid_selection")
        if self.gateway == "none":
            valid = self.upstream is None and self.opt_in is False
        elif self.gateway in ("litellm", "bifrost"):
            valid = (type(self.upstream) is str and self.upstream == "synthetic"
                     and self.opt_in is True)
        else:
            valid = False
        if not valid:
            raise SelectionError("invalid_selection")


@dataclass(frozen=True, repr=False)
class SelectionEdit:
    expected_revision: int
    desired: DesiredSelection

    def __post_init__(self):
        if (type(self.expected_revision) is not int
                or not 0 <= self.expected_revision <= MAX_REVISION
                or type(self.desired) is not DesiredSelection):
            raise SelectionError("invalid_edit")


def _validate_scope(scope):
    if type(scope) is not str or not _SCOPE.fullmatch(scope):
        raise SelectionError("invalid_scope")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SelectionError("invalid_selection_document")
        result[key] = value
    return result


def _constant(_value):
    raise SelectionError("invalid_selection_document")


def offline_selection(scope_id: str) -> DesiredSelection:
    """Default desired intent only; never a claim that a deployment is absent."""
    return DesiredSelection(scope_id, "none", None, False)


def parse_edit(document: bytes, *, expected_scope: str) -> SelectionEdit:
    """Validate a proposed edit against independently resolved host scope.

    Revision is a future CAS precondition, not an H03/H04 approval generation.
    No user supplied endpoint, provider config, path, key, route or operation
    is accepted. Real upstreams remain in separate H04 reviewed workflows.
    """
    _validate_scope(expected_scope)
    if type(document) is not bytes or not 1 <= len(document) <= MAX_SELECTION_BYTES:
        raise SelectionError("invalid_selection_document")
    try:
        raw = json.loads(document.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_constant)
    except (ValueError, RecursionError):
        raise SelectionError("invalid_selection_document") from None
    if type(raw) is not dict or set(raw) != {
        "schema_version", "scope_id", "expected_revision", "gateway", "upstream", "opt_in"
    } or type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise SelectionError("invalid_selection_document")
    _validate_scope(raw["scope_id"])
    if raw["scope_id"] != expected_scope:
        raise SelectionError("scope_conflict")
    return SelectionEdit(raw["expected_revision"], DesiredSelection(
        expected_scope, raw["gateway"], raw["upstream"], raw["opt_in"]))


def selection_summary(desired: DesiredSelection) -> dict:
    """Closed local management projection, not portable assertion evidence."""
    if type(desired) is not DesiredSelection:
        raise SelectionError("invalid_selection")
    return {
        "schema_version": 1,
        "gateway": desired.gateway,
        "upstream": desired.upstream,
        "opt_in": desired.opt_in,
        "state_kind": "desired_only",
        "runtime_qualification": "not_assessed",
    }
