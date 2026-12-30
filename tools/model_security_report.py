"""Explicit controlled cross-provider regression report; never runtime qualification.

Fixed local test selection, no arbitrary report imports, no provider configuration,
no external model calls. Test output, exceptions and private fixture state are not
exported. A passing group is a regression witness, not a per-control attestation.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools import model_security_comparison as comparison
from tools.validate_workspace import ROOT, offline_environment, revision

P = comparison.Profile
GATEWAYS = (P.LITELLM, P.BIFROST)
REAL = (P.COMMERCIAL, P.DIY)


@dataclass(frozen=True)
class Group:
    profiles: tuple
    tests: tuple[str, ...]
    boundary: str


def names(module, cls, *methods):
    return tuple(f"{module}.{cls}.test_{method}" for method in methods)


# Only actual named regression witnesses; no blanket per-case result from
# an unrelated pass. Shared groups require all selected tests, including
# opposite-direction trials. The boundary describes the measured fixture.
GROUPS = {
    "disabled_default": Group((P.DISABLED,), names("dashboard.backend.test_model_provider",
        "SyntheticProviderTests", "no_model_default_has_no_effect_even_with_payload"), "no_network_model_disabled"),
    "offline_authority": Group((P.OFFLINE,), names("tools.test_model_security_comparison",
        "ComparisonTests", "actual_offline_shared_assertions_with_independent_ledger") +
        names("dashboard.backend.test_model_provider", "SyntheticProviderTests",
              "identity_lifecycle_scope_and_policy_denials", "bound_scope_generation_and_separate_route_windows"),
        "offline_fixture_ledger"),
    "offline_budget": Group((P.OFFLINE,), names("tools.test_cross_synthetic_budgets", "CrossSyntheticBudgetTests",
        "offline_fixture_same_byte_and_request_bounds"), "offline_byte_units"),
    "gateway_authority": Group(GATEWAYS, names("tools.test_cross_gateway_authority", "ScopedTrialTests",
        "litellm_to_bifrost", "bifrost_to_litellm"), "loopback_scope_generation_ledger"),
    "gateway_budget": Group(GATEWAYS, names("tools.test_cross_synthetic_budgets", "CrossSyntheticBudgetTests",
        "litellm_request_bifrost_bytes", "bifrost_request_litellm_bytes"), "loopback_byte_units"),
    "gateway_recovery": Group(GATEWAYS, names("tools.test_cross_gateway_recovery", "CrossGatewayRecoveryTests",
        "litellm_failure_bifrost_remains_available", "bifrost_failure_litellm_remains_available"),
        "loopback_same_generation_recovery"),
    "real_retained_authority": Group(REAL, names("tools.test_cross_real_profile_retention", "CrossRealProfileRetentionTests",
        "commercial_to_diy_incident_to_synthetic_to_commercial", "diy_to_commercial_incident_to_synthetic_to_diy") +
        names("tools.test_cross_real_claim_isolation", "CrossRealClaimIsolationTests",
              "stale_commercial_to_diy", "stale_diy_to_commercial"), "owner_review_generation_retention"),
    "real_budget": Group(REAL, names("tools.test_cross_real_budget_windows", "CrossRealBudgetTests",
        "commercial_incident_diy_settlement", "diy_incident_commercial_settlement",
        "claim_failure_retains_full_charge_for_both_profiles"), "controlled_tls_native_bounds_and_ledger"),
    "real_recovery": Group(REAL, names("tools.test_cross_real_recovery", "CrossRealRecoveryTests",
        "commercial_refusal_and_recovery_diy_neighbor", "diy_refusal_and_recovery_commercial_neighbor"),
        "controlled_tls_fresh_review_recovery"),
    "real_credentials": Group(REAL, names("tools.test_cross_real_credentials", "CrossRealCredentialTests",
        "commercial_slot_from_diy_denied", "diy_slot_from_commercial_denied",
        "commercial_same_material_other_scope_denied", "diy_same_material_other_scope_denied",
        "deleted_sealed_slot_after_claim_denies_application_send"), "posix_sealed_slots_and_tls"),
    "gateway_credentials": Group(GATEWAYS, names("tools.test_cross_gateway_credentials", "CrossGatewayCredentialTests",
        "cross_gateway_credentials", "litellm_neighbor_credentials", "bifrost_neighbor_credentials"),
        "posix_roles_and_loopback_direct_service_gap"),
    "real_acceptance": Group(REAL, names("tools.test_run_real_model_acceptance", "ControlledAcceptanceTests",
        "actual_both_profiles_and_independent_effects", "independent_request_oracle_failure_never_passes_or_leaks"),
        "controlled_tls_owner_review_and_report"),
    "projection_contract": Group(tuple(P), names("tools.test_model_security_comparison", "ComparisonTests",
        "portable_projection_closed_for_every_profile", "fixed_diagnostics_and_redaction",
        "missing_is_not_zero_and_bad_counts_are_invalid") +
        names("tools.test_cross_gateway_authority", "CounterCorrelationTests",
              "same_instance_delta_only_and_private_fields_never_projected",
              "missing_and_not_applicable_never_match"), "typed_contract_only_not_provider_effect"),
}

# Explicit qualification backlog independent of regression status. Fixed
# identifiers only; no live inputs or actual runtime claims.
LIVE = {
    P.DISABLED: (),
    P.OFFLINE: (),
    P.LITELLM: ("docker_image_and_vendor_runtime", "native_master_key_admin_and_revocation",
                "direct_service_network_and_host_egress", "windows_credential_acl"),
    P.BIFROST: ("docker_image_and_vendor_runtime", "native_virtual_key_admin_storage_and_revocation",
                "direct_service_network_and_host_egress", "windows_credential_acl"),
    P.COMMERCIAL: ("actual_account_model_and_billing", "native_key_scope_and_revocation",
                   "public_peer_egress_and_retention", "windows_credential_acl"),
    P.DIY: ("native_artifact_tokenizer_and_runtime", "private_deployment_peer_and_egress",
            "native_key_scope_revocation_and_retention", "windows_credential_acl"),
}
STATES = frozenset(("controlled_pass", "controlled_failure", "unavailable"))
MARKER = "AGENT_RANGE_CONTROLLED_RESULT="


def _run_tests(group):
    """Child only. Never print raw exceptions, names derived from test input, or skip reasons."""
    results = {}
    for name in group.tests:
        try:
            suite = unittest.defaultTestLoader.loadTestsFromName(name)
            selected = list(suite)
            if len(selected) != 1 or selected[0].id() != name:
                results[name] = "unavailable"
                continue
            outcome = unittest.TestResult()
            suite.run(outcome)
            if outcome.failures or outcome.errors or outcome.unexpectedSuccesses:
                state = "controlled_failure"
            elif outcome.skipped or outcome.expectedFailures or outcome.testsRun != 1:
                state = "unavailable"
            else:
                state = "controlled_pass" if outcome.wasSuccessful() else "controlled_failure"
            results[name] = state
        except Exception:
            results[name] = "unavailable"
    return results


def _group_results(group_id):
    group = GROUPS[group_id]
    unavailable = dict.fromkeys(group.tests, "unavailable")
    try:
        child = subprocess.run([sys.executable, "-m", "tools.model_security_report", "--internal", group_id],
                               cwd=ROOT, env=offline_environment(), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180, check=False)
        if child.returncode != 0:
            return unavailable
        # Ignore all ordinary output, but reject a duplicate/ambiguous marker.
        markers = [line[len(MARKER):] for line in child.stdout.decode("utf-8", "replace").splitlines()
                   if line.startswith(MARKER)]
        if len(markers) != 1 or len(markers[0]) > 16384:
            return unavailable
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate")
                result[key] = value
            return result
        values = json.loads(markers[0], object_pairs_hook=unique)
        if (type(values) is not dict or set(values) != set(group.tests) or
                any(type(state) is not str or state not in STATES for state in values.values())):
            return unavailable
        return {name: values[name] for name in group.tests}
    except (OSError, subprocess.TimeoutExpired, UnicodeError, ValueError, RecursionError):
        return unavailable


def _status(results):
    if "controlled_failure" in results.values():
        return "controlled_failure"
    if not results or "unavailable" in results.values():
        return "unavailable"
    return "controlled_pass"


def run_controlled():
    before = revision()
    catalog = comparison.catalog()
    checks = {}
    for group_id, group in GROUPS.items():
        results = _group_results(group_id)
        checks[group_id] = {"boundary": group.boundary,
                            "profiles": [profile.value for profile in group.profiles],
                            "status": _status(results),
                            "tests": results}
    after = revision()
    # Revisions are local observations, not signatures or proof of unchanged
    # dirty bytes. Suppress all successful witnesses on an observed change
    # or unknown revision; preserve failures and explicitly mark unavailable.
    consistent = (before == after and before["commit"] is not None and before["dirty"] is not None)
    if not consistent:
        for row in checks.values():
            row["tests"] = {name: "unavailable" if state == "controlled_pass" else state
                            for name, state in row["tests"].items()}
            row["status"] = _status(row["tests"])
    profiles = {}
    for profile in P:
        capability = catalog["profiles"][profile.value]
        profiles[profile.value] = {
            "capability": {key: value for key, value in capability.items() if key != "assertions"},
            "common_case_applicability": {case: "not_applicable" if status == "not_applicable" else "applicable"
                                          for case, status in capability["assertions"].items()},
            "regression_witnesses": [gid for gid, group in GROUPS.items() if profile in group.profiles],
            "runtime_checks": {name: "not_assessed" for name in LIVE[profile]},
            "qualification": "not_assessed",
        }
    return {"schema_version": 1, "source": "fixed_local_controlled_regressions",
            "default": P.DISABLED.value, "qualification": "not_assessed",
            "revision": before if consistent else {"commit": None, "dirty": None},
            "revision_observation": "unchanged_head_and_dirty_flag" if consistent else "unavailable_or_changed",
            "checks": checks, "profiles": profiles}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--controlled", action="store_true")
    mode.add_argument("--internal", choices=tuple(GROUPS), help=argparse.SUPPRESS)
    parser.add_argument("--report", type=Path, help="New private JSON file; otherwise stdout")
    args = parser.parse_args(argv)
    if args.internal:
        if args.report:
            parser.error("internal report path denied")
        with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink), redirect_stderr(sink):
            results = _run_tests(GROUPS[args.internal])
        print(MARKER + json.dumps(results, sort_keys=True))
        return 0
    # Exclusive file reservation before trials; no overwrite or symlink.
    fd = None
    try:
        if args.report is not None:
            fd = os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        report = run_controlled()
        if fd is None:
            print(json.dumps(report, sort_keys=True))
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as out:
                fd = None
                json.dump(report, out, indent=2, sort_keys=True)
                out.write("\n")
        return int(any(row["status"] != "controlled_pass" for row in report["checks"].values()))
    except OSError:
        print("controlled_report_unavailable", file=sys.stderr)
        return 1
    finally:
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
