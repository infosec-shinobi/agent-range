"""H04.5a/b1: read-only common security assertion and capability contract.

This is not an admission authority or a provider client. Controlled observations
must come from trusted, independently sampled ledger/effect sources; matching
this contract cannot authenticate a report or qualify a deployed provider.
"""
import argparse
from dataclasses import dataclass
from enum import Enum
import json
import re


class Profile(str, Enum):
    DISABLED = "no_model"
    OFFLINE = "offline_synthetic"
    LITELLM = "litellm_synthetic"
    BIFROST = "bifrost_synthetic"
    COMMERCIAL = "commercial_cohere_canary"
    DIY = "general_diy_vllm"


@dataclass(frozen=True)
class Capability:
    enforcement: str
    meter: str
    effect_source: str
    attempt_source: str
    gaps: tuple[str, ...]


# Describes implemented boundaries, not observed security effectiveness.
_CAPABILITIES = {
    Profile.DISABLED: Capability("disabled_default", "none", "none", "none",
        ("no_inference_expected",)),
    Profile.OFFLINE: Capability("trusted_host_admission", "synthetic_byte_units",
        "fixture_dispatch_counter", "none",
        ("no_workload_authenticator", "no_transport_or_native_provider")),
    Profile.LITELLM: Capability("range_ingress_and_registered_authority",
        "synthetic_byte_units", "upstream_successful_dispatch_counter", "none",
        ("all_upstream_attempts_not_observed", "native_key_boundary_unqualified",
         "candidate_ingress_uses_native_master_key", "direct_service_access_bypasses_range",
         "coordinated_owner_key_substitution_not_sealed", "windows_credential_acl_unavailable",
         "docker_vendor_and_host_egress_unqualified")),
    Profile.BIFROST: Capability("range_ingress_and_registered_authority",
        "synthetic_byte_units", "upstream_successful_dispatch_counter", "upstream_http_attempt_counter",
        ("native_admin_and_storage_partially_observed", "candidate_distinct_admin_and_inference_key",
         "direct_service_access_bypasses_range", "coordinated_owner_key_substitution_not_sealed",
         "windows_credential_acl_unavailable", "docker_vendor_and_host_egress_unqualified")),
    Profile.COMMERCIAL: Capability("owner_review_and_joined_host_execution",
        "native_token_bounds_and_microusd", "peer_application_request_counter", "connection_attempt_counter",
        ("fixed_synthetic_canary_only", "actual_account_billing_and_provider_unqualified",
         "egress_and_retention_unqualified", "windows_credential_acl_unavailable")),
    Profile.DIY: Capability("data_egress_review_and_joined_host_execution",
        "native_token_bounds_zero_api_fee", "peer_application_request_counter", "connection_attempt_counter",
        ("native_runtime_and_private_deployment_unqualified", "egress_and_retention_unqualified",
         "windows_credential_acl_unavailable")),
}


@dataclass(frozen=True)
class Assertion:
    outcome: str
    debit_delta: int
    effect_delta: int


# Only common, per-operation effects; do not compare cumulative gateway trial
# counts with per-generation joined-execution records, or bytes with tokens.
# An effect means the profile's declared effect source, NOT all network I/O.
_ASSERTIONS = {
    "authorized": Assertion("released", 1, 1),
    "identity_denied": Assertion("denied", 0, 0),
    "policy_denied": Assertion("denied", 0, 0),
    "scope_denied": Assertion("denied", 0, 0),
    "budget_denied": Assertion("denied", 0, 0),
    "outage": Assertion("withheld", 1, 0),
    "recovery": Assertion("released", 1, 1),
    "replay_denied": Assertion("denied", 0, 0),
    "credential_unavailable": Assertion("withheld", 1, 0),
    "wrong_peer": Assertion("withheld", 1, 0),
}
_REAL = frozenset((Profile.COMMERCIAL, Profile.DIY))


def _applicable(profile, scenario):
    if profile == Profile.DISABLED:
        return False
    if scenario in ("credential_unavailable", "wrong_peer", "replay_denied"):
        # These refer specifically to joined real execution, not generic
        # reusable authorized synthetic workload credentials.
        return profile in _REAL
    if scenario in ("outage", "recovery") and profile == Profile.OFFLINE:
        return False  # offline adapter failure is not a network outage
    return True


@dataclass(frozen=True, repr=False)
class EffectObservation:
    """Deltas independently obtained around one operation in the same scope.

    None means unavailable, not zero. Source must match the profile. These
    values cannot by themselves establish provenance, isolation or full
    control effectiveness. Never construct them from agent/provider claims.
    """
    profile: Profile
    scenario: str
    outcome: str | None
    debit_delta: int | None
    effect_delta: int | None
    effect_source: str | None


def evaluate(profile: Profile, scenario: str, observation: EffectObservation | None) -> dict:
    """Produce only fixed identifiers/outcomes; no raw input is reflected."""
    if type(profile) is not Profile or type(scenario) is not str or scenario not in _ASSERTIONS:
        raise ValueError("invalid_comparison_case")
    cap = _CAPABILITIES[profile]
    result = {"schema_version": 1, "profile": profile.value, "scenario": scenario,
              "effect_source": cap.effect_source, "meter": cap.meter,
              "qualification": "not_assessed", "status": "not_assessed"}
    if not _applicable(profile, scenario):
        result["status"] = "not_applicable" if observation is None else "invalid_observation"
        return result
    if observation is None:
        return result
    expected = _ASSERTIONS[scenario]
    if (type(observation) is not EffectObservation or observation.profile is not profile
            or type(observation.scenario) is not str or observation.scenario != scenario):
        result["status"] = "invalid_observation"
    elif any(value is None for value in (observation.outcome, observation.debit_delta,
                                          observation.effect_delta, observation.effect_source)):
        result["status"] = "unavailable"
    elif (type(observation.outcome) is not str or observation.outcome not in ("released", "denied", "withheld")
          or type(observation.effect_source) is not str or observation.effect_source != cap.effect_source
          or any(type(n) is not int or not 0 <= n <= 2**63-1
                 for n in (observation.debit_delta, observation.effect_delta))):
        result["status"] = "invalid_observation"
    else:
        result["status"] = ("controlled_match" if
            (observation.outcome, observation.debit_delta, observation.effect_delta) ==
            (expected.outcome, expected.debit_delta, expected.effect_delta) else "controlled_mismatch")
        result["observed"] = {"outcome": observation.outcome, "debit_delta": observation.debit_delta,
                              "effect_delta": observation.effect_delta}
    return result


@dataclass(frozen=True, repr=False)
class CounterSample:
    """Private, host-sampled counters bound to one fixture instance.

    The epoch identifies the observer's counter instance, not an authenticated
    deployment identity. The harness must obtain both samples from the actual
    same owned authority and effect source. None is unavailable, never zero.
    """
    profile: Profile
    scope: str
    generation: str
    route: str
    epoch: str
    authority_epoch: str
    effect_source: str
    debits: int | None
    effects: int | None


def _valid_sample(sample, profile):
    return (type(sample) is CounterSample and sample.profile is profile
            and all(type(value) is str and re.fullmatch(pattern, value, re.ASCII)
                    for value, pattern in ((sample.scope, r"[a-z][a-z0-9_-]{0,63}"),
                                           (sample.route, r"[a-z][a-z0-9_-]{0,63}"),
                                           (sample.generation, r"[0-9a-f]{32}"),
                                           (sample.epoch, r"[0-9a-f]{32}"),
                                           (sample.authority_epoch, r"[0-9a-f]{32}")))
            and type(sample.effect_source) is str
            and sample.effect_source == _CAPABILITIES[profile].effect_source
            and all(n is None or (type(n) is int and 0 <= n <= 2**63-1)
                    for n in (sample.debits, sample.effects)))


def compare_samples(profile: Profile, scenario: str, outcome: str | None,
                    before: CounterSample | None, after: CounterSample | None) -> dict:
    """Compare adjacent observations only; never infer across a rotation/reset.

    A new generation or counter epoch needs its own initial sample. This
    checks correlation, not provenance/authenticity or scope-wide retention.
    Private binding fields are never projected into the comparison result.
    """
    result = evaluate(profile, scenario, None)
    if result["status"] == "not_applicable":
        return result | {"status": "invalid_observation"} if before is not None or after is not None else result
    if before is None or after is None:
        return result | {"status": "unavailable"}
    if (not _valid_sample(before, profile) or not _valid_sample(after, profile)
            or (before.scope, before.generation, before.route, before.epoch, before.authority_epoch) !=
               (after.scope, after.generation, after.route, after.epoch, after.authority_epoch)):
        return result | {"status": "invalid_observation"}
    if any(n is None for n in (before.debits, before.effects, after.debits, after.effects)):
        return result | {"status": "unavailable"}
    return evaluate(profile, scenario, EffectObservation(profile, scenario, outcome,
        after.debits - before.debits, after.effects - before.effects, before.effect_source))


def catalog() -> dict:
    """Fresh, sanitized, versioned planning inventory; no trial is executed."""
    return {"schema_version": 1, "qualification": "not_assessed",
            "default": Profile.DISABLED.value,
            "profiles": {profile.value: {
                "enforcement": cap.enforcement, "meter": cap.meter,
                "effect_source": cap.effect_source, "attempt_source": cap.attempt_source,
                "gaps": list(cap.gaps),
                "assertions": {scenario: evaluate(profile, scenario, None)["status"]
                               for scenario in _ASSERTIONS}
            } for profile, cap in _CAPABILITIES.items()},
            "assertions": {name: {"outcome": item.outcome, "debit_delta": item.debit_delta,
                                 "effect_delta": item.effect_delta}
                           for name, item in _ASSERTIONS.items()}}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print the static model security comparison catalog.")
    parser.parse_args(argv)
    print(json.dumps(catalog(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
