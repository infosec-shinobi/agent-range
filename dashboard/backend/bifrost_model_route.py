"""H04.3a: fixed synthetic Bifrost route naming, not a deployed provider.

The Bifrost HTTP adapter expects provider/model at its public protocol
boundary. The OpenAI-shaped private upstream expects only the model alias.
Never derive either from a workload request.
"""
from dataclasses import dataclass, field
import re

from dashboard.backend.model_gateway_contract import GatewayConfig
from dashboard.backend.model_provider import FixtureError, _synthetic
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream

_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", re.ASCII)


@dataclass(frozen=True)
class BifrostSyntheticRoute:
    upstream_model: str = field(repr=False)

    @property
    def gateway_model(self) -> str:
        return "openai/" + self.upstream_model


def bifrost_synthetic_route(config: GatewayConfig) -> BifrostSyntheticRoute:
    """Resolve one host-approved synthetic route; no provider/URL overrides."""
    if (config.gateway != "bifrost" or config.generation == "0" * 32
            or len(config.routes) != 1 or not _synthetic(config.routes[0])
            or not _ALIAS.fullmatch(config.routes[0].model)):
        raise FixtureError("fixture_config_denied")
    return BifrostSyntheticRoute(config.routes[0].model)


class BifrostSyntheticUpstream(SyntheticUpstream):
    """Explicit H04.3a fixture only; never included in the LiteLLM image."""

    @staticmethod
    def _validate_config(config: GatewayConfig):
        bifrost_synthetic_route(config)
