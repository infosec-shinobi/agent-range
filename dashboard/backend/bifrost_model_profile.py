"""H04.3c1: explicit host-only Bifrost staging on the common authority."""
import json
import secrets

from dashboard.backend.bifrost_model_http import BifrostApprovalStore, _BIFROST_KEY
from dashboard.backend.bifrost_model_route import bifrost_synthetic_route
from dashboard.backend.model_gateway_contract import ContractError, parse_config
from dashboard.backend.model_profile import ModelProfile, ProfileError
from dashboard.backend.model_provider import FixtureError


def _config(raw):
    try:
        config = parse_config(raw)
        bifrost_synthetic_route(config)
        return config
    except (ContractError, FixtureError):
        raise ProfileError("profile_config_denied") from None


def _model(config):
    route = bifrost_synthetic_route(config)
    # A staging descriptor, not a vendor configuration or deployment permit.
    return json.dumps({"gateway": "bifrost", "model": route.gateway_model,
                       "upstream_model": route.upstream_model},
                      separators=(",", ":")).encode("utf-8")


class BifrostModelProfile(ModelProfile):
    """Same scope/root and generation namespace, distinct provider material."""

    _parse_config = staticmethod(_config)
    _model_payload = staticmethod(_model)
    _gateway_pattern = _BIFROST_KEY
    _gateway_size = 54
    _store = BifrostApprovalStore
    _seal_provider = "bifrost"

    @staticmethod
    def _new_gateway_key():
        return ("sk-bf-" + secrets.token_hex(24)).encode("ascii")

    @staticmethod
    def _gateway_material(key):
        return key[6:]
