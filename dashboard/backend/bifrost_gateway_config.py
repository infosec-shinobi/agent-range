"""H04.3c2a2i: trusted, synthetic-only Bifrost configuration candidate.

No CLI, filesystem output, vendor process or deployment. A future gateway
launcher must use this exact contract and private ephemeral runtime storage.
"""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import secrets

from dashboard.backend.bifrost_model_http import _BIFROST_KEY
from dashboard.backend.bifrost_model_route import _ALIAS
from dashboard.backend.model_profile import ProfileError, _UPSTREAM, _directory, _read
from dashboard.backend.model_runtime import UPSTREAM_IP

DATA = "/app/data"
PROVIDER_KEY_ID = "fd780e49-694a-44c8-a73e-750a55b31250"
VIRTUAL_KEY_ID = "a6ce1820-f12b-4406-98a4-224856290f02"
VIRTUAL_KEY_ENV = "AGENT_RANGE_BIFROST_VIRTUAL_KEY"
UPSTREAM_KEY_ENV = "AGENT_RANGE_BIFROST_UPSTREAM_KEY"
ADMIN_PASSWORD_ENV = "AGENT_RANGE_BIFROST_ADMIN_PASSWORD"


@dataclass(frozen=True)
class BifrostGatewayCandidate:
    config: dict
    environment: dict[str, str] = field(repr=False)


def _render(alias):
    """Only a conservative synthetic alias is variable."""
    if type(alias) is not str or not _ALIAS.fullmatch(alias):
        raise ProfileError("runtime_model_denied")
    return {
        "version": 2,
        "source_of_truth": "config.json",
        "disable_onboarding": True,
        "config_store": {"enabled": True, "type": "sqlite",
                         "config": {"path": DATA + "/config.db"}},
        "logs_store": {"enabled": False},
        "vector_store": {"enabled": False},
        "client": {
            "enforce_auth_on_inference": True,
            "allow_direct_keys": False,
            "enable_logging": False,
            "disable_content_logging": True,
            "retain_content_in_object_storage": False,
            "allow_per_request_content_storage_override": False,
            "allow_per_request_raw_override": False,
            "dump_errors_in_console_logs": False,
            "logging_headers": [],
            "allowed_origins": [],
            "disable_db_pings_in_health": False,
            "mcp_disable_auto_tool_inject": True,
            "bifrost_mcp_allow_writes": False,
            "max_request_body_size_mb": 1,
        },
        "providers": {"openai": {
            "keys": [{"id": PROVIDER_KEY_ID, "name": "synthetic-upstream",
                      "value": "env." + UPSTREAM_KEY_ENV, "models": [alias],
                      "weight": 1, "enabled": True, "use_for_batch_api": False}],
            # The pinned OpenAI provider appends /v1/chat/completions itself.
            "network_config": {"base_url": f"http://{UPSTREAM_IP}:8000",
                               "allow_private_network": True, "max_retries": 0,
                               "default_request_timeout_in_seconds": 15,
                               "insecure_skip_verify": False},
            "send_back_raw_request": False, "send_back_raw_response": False,
            "store_raw_request_response": False,
            "on_client_disconnect": {"unary": "cancel", "stream": "cancel"},
        }},
        "governance": {
            "auth_config": {"admin_username": "agentrange-admin",
                            "admin_password": "env." + ADMIN_PASSWORD_ENV,
                            "is_enabled": True, "disable_auth_on_inference": False},
            "virtual_keys": [{"id": VIRTUAL_KEY_ID, "name": "synthetic-ingress",
                              "value": "env." + VIRTUAL_KEY_ENV, "is_active": True,
                              "allow_all_providers": False,
                              "disable_content_logging": True,
                              "provider_configs": [{"provider": "openai",
                                  "allowed_models": [alias], "key_ids": [PROVIDER_KEY_ID],
                                  "weight": 1}]}],
            "routing_rules": [],
        },
        "plugins": [],
        "mcp": {"client_configs": [], "virtual_mcps": [], "tool_groups": []},
        # These local data inputs still require a qualified launcher. No
        # implicit default remote catalog URL is supplied to the candidate.
        "framework": {"pricing": {
            "pricing_url": "file://" + DATA + "/pricing.json",
            "model_parameters_url": "file://" + DATA + "/model-parameters.json",
            "mcp_library_url": "file://" + DATA + "/mcp-library.json",
            "mcp_library_sync_interval": 0,
            "live_models_sync_interval": 0,
            "openapi_url": "openapi.json",
        }},
    }


def prepare(directory: Path) -> BifrostGatewayCandidate:
    """Revalidate exact gateway-role material; generate distinct admin secret.

    Returns only in trusted memory. No environment inheritance, no raw keys
    in configuration or diagnostics, no filesystem writes or model traffic.
    """
    if os.name != "posix" or os.getuid() == 0:
        raise ProfileError("private_nonroot_required")
    try:
        _directory(directory)
        if {p.name for p in directory.iterdir()} != {"model.json", "gateway.key", "upstream.key"}:
            raise ProfileError("runtime_role_denied")
        raw = _read(directory / "model.json", 512)
        obj = json.loads(raw.decode("ascii"))
        if (type(obj) is not dict or set(obj) != {"gateway", "model", "upstream_model"}
                or obj["gateway"] != "bifrost" or type(obj["upstream_model"]) is not str
                or not _ALIAS.fullmatch(obj["upstream_model"])):
            raise ProfileError("runtime_model_denied")
        alias = obj["upstream_model"]
        expected = {"gateway": "bifrost", "model": "openai/" + alias, "upstream_model": alias}
        if raw != json.dumps(expected, separators=(",", ":")).encode("ascii"):
            raise ProfileError("runtime_model_denied")
        gateway = _read(directory / "gateway.key", 54)
        upstream = _read(directory / "upstream.key", 43)
        if not _BIFROST_KEY.fullmatch(gateway) or not _UPSTREAM.fullmatch(upstream):
            raise ProfileError("runtime_credential_denied")
        admin = secrets.token_urlsafe(32)
        if not _UPSTREAM.fullmatch(admin.encode("ascii")) or admin.encode("ascii") == upstream:
            raise ProfileError("runtime_credential_denied")
        return BifrostGatewayCandidate(_render(alias), {
            VIRTUAL_KEY_ENV: gateway.decode("ascii"),
            UPSTREAM_KEY_ENV: upstream.decode("ascii"),
            ADMIN_PASSWORD_ENV: admin,
            "HOME": DATA, "TMPDIR": "/tmp",
        })
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        raise ProfileError("runtime_storage_denied") from None
