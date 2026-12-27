"""H04.3c2a1: private Bifrost role runtime candidate; no deployment.

The provider is fixed by the entrypoint, never by request or ambient settings.
Reuse the existing one-project private network slots and durable authority.
"""
from dashboard.backend.bifrost_model_http import (
    BifrostApprovalStore, _BifrostTransport, _BIFROST_KEY,
)
from dashboard.backend.bifrost_model_profile import _config
from dashboard.backend.bifrost_model_route import _ALIAS, bifrost_synthetic_route
from dashboard.backend.model_http_ingress import ModelTransportError
from dashboard.backend.model_provider import FixtureError
from dashboard.backend.model_profile import ProfileError
from dashboard.backend.model_runtime import (
    GATEWAY_IP, PrivateModelIngress, PrivateSyntheticUpstream,
    _UPSTREAM_KEY, _load_role, _main, _workload_isolation, READY_PATH, effect_snapshot, EFFECT_PATH,
)

GATEWAY_PORT = 8080


class PrivateBifrostTransport(_BifrostTransport):
    """Only the fixed private gateway slot, including its separate health URL."""

    def __init__(self, config, service_key):
        super().__init__(config, service_key, base=f"http://{GATEWAY_IP}:{GATEWAY_PORT}")


class PrivateBifrostIngress(PrivateModelIngress):
    """Fixed workload peer and self-only readiness, provider-bound authority."""

    def __init__(self, config, store, gateway_key):
        if not isinstance(store, BifrostApprovalStore):
            raise ModelTransportError("fixture_config_denied")
        self._configure(config, store, PrivateBifrostTransport(config, gateway_key))


class PrivateBifrostUpstream(PrivateSyntheticUpstream):
    """Fixed gateway peer plus separate service key, independent effect counter."""

    def __init__(self, config, service_key):
        if type(service_key) is not bytes or not _UPSTREAM_KEY.fullmatch(service_key):
            raise FixtureError("invalid_service_credential")
        super().__init__(config, service_key)
        self._attempts = 0

    def _effect_value(self):
        return super()._effect_value() | {"attempts": self._attempts}

    async def __call__(self, scope, receive, send):
        # Count all HTTP attempts reaching the upstream except readiness,
        # including rejected routes, credentials and model translations.
        # Publish before processing; no stale snapshot may claim zero attempts.
        if scope["type"] == "http" and scope.get("raw_path") != READY_PATH:
            self._attempts += 1
            if hasattr(self, "_effect_path"):
                try:
                    self._publish_effect()
                except (OSError, ProfileError):
                    self._invalidate_effect()
                    await self._error(send, 503, "effect_observation_unavailable")
                    return
        await super().__call__(scope, receive, send)

    @staticmethod
    def _validate_config(config):
        bifrost_synthetic_route(config)


def load_role(role, directory, authority=None):
    return _load_role(role, directory, authority, parse=_config, model_pattern=_ALIAS,
                      gateway_pattern=_BIFROST_KEY, gateway_size=54,
                      store_type=BifrostApprovalStore, ingress_type=PrivateBifrostIngress,
                      upstream_type=PrivateBifrostUpstream)


def workload_isolation():
    return _workload_isolation(GATEWAY_PORT)


def bifrost_effect_snapshot(path=EFFECT_PATH):
    return effect_snapshot(path, include_attempts=True)


def main(argv=None):
    return _main(argv, role_loader=load_role, isolation=workload_isolation, effects=bifrost_effect_snapshot)


if __name__ == "__main__":
    raise SystemExit(main())
