"""H04.2d1 trusted, read-only acceptance observations; never launch or infer."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from tools import manage_model_deployment as d

PIN = d.ROOT / "infrastructure/model-gateway/litellm.release.json"
PIN_SHA = "c0d539b27df4fdafa460fd960b17694cafab819e59b5228aa67a652900e694d5"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}", re.ASCII)
CHECKS = {
    "preflight": ("approved_registration", "local_pinned_base", "empty_project"),
    "running": ("approved_registration", "local_pinned_base", "owned_runtime",
                "runtime_image_relationship", "self_readiness"),
    "cleanup": ("registered_identity", "released_lease", "empty_project", "authority_retained"),
}
# These need separate real observations, not successful Docker inspect.
OUTSTANDING = (
    "fresh_signature_verification", "image_advisory_review", "build_provenance",
    "host_route_overlap", "network_reachability", "workload_identity_policy",
    "upstream_effects", "durable_budget_effects", "outage_recovery",
    "credential_and_evidence_isolation",
)
ERRORS = (d.DeploymentError, d.ProfileError, d.ApprovalError, *d._IO)


def _require(condition):
    if not condition:
        raise d.DeploymentError("acceptance_assertion_failed")


def _pin():
    raw = PIN.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == PIN_SHA)
    pin = d._json(raw)
    # Also bind local inspection to the precise checked-in FROM reference.
    first = (d.ROOT / "services/model-gateway/Dockerfile").read_text().splitlines()
    _require([line for line in first if line.startswith("FROM ")] == ["FROM " + pin["image"]])
    return pin


def _image(engine, ref):
    engine.check_identity()
    rows = d._json(engine._run("image", "inspect", ref, timeout=20))
    _require(type(rows) is list and len(rows) == 1 and type(rows[0]) is dict)
    item = rows[0]
    _require(type(item["Id"]) is str and DIGEST.fullmatch(item["Id"]))
    _require(item["Os"] == "linux" and item["Architecture"] in ("amd64", "arm64"))
    _layers(item)
    engine.check_identity()
    return item


def _layers(item):
    root = item["RootFS"]
    layers = root["Layers"]
    _require(root["Type"] == "layers" and type(layers) is list and 0 < len(layers) <= 256
             and all(type(x) is str and DIGEST.fullmatch(x) for x in layers))
    return layers


def _base(engine):
    pin = _pin()
    item = _image(engine, pin["image"])
    platform = "linux/" + item["Architecture"]
    platform_pin = pin["platforms"][platform]
    repo_digest = pin["image"].split(":v", 1)[0] + "@" + pin["index_digest"]
    _require(item["Id"] == platform_pin["config_digest"] and type(item["RepoDigests"]) is list
             and repo_digest in item["RepoDigests"])
    cfg = item["Config"]
    _require(cfg["User"] == pin["declared_user"] and cfg["Entrypoint"] == pin["declared_entrypoint"]
             and cfg["WorkingDir"] == "/app"
             and set(cfg["ExposedPorts"]) == {f"{p}/tcp" for p in pin["declared_ports_tcp"]})
    return item


def _runtime_images(engine, containers, base):
    ids = {}
    for role, container in containers.items():
        image_id = container["Image"]
        _require(type(image_id) is str and DIGEST.fullmatch(image_id))
        image = _image(engine, image_id)
        _require(image["Id"] == image_id and image["Architecture"] == base["Architecture"])
        config = image["Config"]
        actual = container["Config"]
        if role == "model-gateway":
            entry = ["python", "/app/agent-range-entrypoint.py"]
            cmd = []
            layers = _layers(base)
            derived = _layers(image)
            # This is a local layer relationship, not signed build provenance.
            _require(len(derived) == len(layers) + 1 and derived[:-1] == layers)
        else:
            entry = ["python", "-m", "dashboard.backend.model_runtime"]
            cmd = [role.removeprefix("model-")]
        _require(config["Entrypoint"] == entry and actual["Entrypoint"] == entry
                 and (actual.get("Cmd") or []) == cmd and config["User"] == "65532:65532"
                 and type(config.get("Env")) is list and actual.get("Env") == config["Env"])
        ids[role] = image_id
    # Two runtime images are built using the same recipe; no assumption that
    # separate builds are byte-identical. The IDs are safe artifact locators.
    return ids


def inspect(registry, engine_factory, phase, scope, generation):
    """LiteLLM-only public entry point; Bifrost has its own inspector."""
    def bases(engine):
        base = _base(engine)
        return base, {"base_image": {"id": base["Id"], "platform": "linux/" + base["Architecture"]}}
    return _inspect(registry, engine_factory, phase, scope, generation,
                    provider="litellm", profile="litellm_synthetic_candidate",
                    bases=bases, runtime_images=_runtime_images)


def _inspect(registry, engine_factory, phase, scope, generation, *,
             provider, profile, bases, runtime_images):
    """Shared ownership/readiness checks; provider-specific image verification."""
    d._scope(scope, generation)
    if phase not in CHECKS:
        raise ValueError("acceptance_phase_denied")
    report = {
        "schema_version": 1, "profile": profile, "phase": phase,
        "scope_id": scope, "generation": generation,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "source": "trusted_local_docker_inventory",
        "checks": {key: "not_run" for key in CHECKS[phase]},
        "outstanding": {key: "not_assessed" for key in OUTSTANDING},
        "control_effectiveness": "not_assessed", "qualification": "not_assessed",
        "phase_passed": False,
    }
    checks = report["checks"]
    active = next(iter(checks))
    try:
        d._posix()
        engine = engine_factory()
        with registry.locked() as db:
            row = registry._row(db, scope)
            _require(row["provider"] == provider)
            _require((phase == "preflight" or row["generation"] == generation)
                     and row["daemon"] == d._daemon(engine))
            if phase != "cleanup":
                # A running profile must still have the current approval.
                _, binding = d._profile(row["root"], scope, generation, provider=provider)
                _require(binding == row["binding"])
                checks[active] = "pass"
                active = "local_pinned_base"
                base, fields = bases(engine)
                report.update(fields)
                checks[active] = "pass"
            else:
                checks[active] = "pass"
                active = "released_lease"
                _require(row["lease"] is None)
                checks[active] = "pass"
            if phase in ("preflight", "cleanup"):
                active = "empty_project"
                _require(row["lease"] is None)
                if phase == "preflight":
                    _require(db.execute("SELECT 1 FROM deployments WHERE daemon=? AND lease IS NOT NULL",
                                        (row["daemon"],)).fetchone() is None)
                # Launch preflight checks foreign subnet overlap. Cleanup checks
                # absence of this project's resources, not another project's subnet.
                _require(not any(d._inventory(engine, row, preflight=phase == "preflight")))
                checks[active] = "pass"
                if phase == "cleanup":
                    active = "authority_retained"
                    root = Path(row["root"])
                    d._directory(root)
                    store = d.BifrostApprovalStore if provider == "bifrost" else d.ApprovalStore
                    with store(root/"authority")._transaction() as authority:
                        binding = authority.execute("SELECT binding FROM profile_scope WHERE scope=?",
                                                    (scope,)).fetchone()
                    _require(binding is not None and binding[0] == row["binding"])
                    checks[active] = "pass"
            else:
                active = "owned_runtime"
                _require(row["lease"] is not None)
                containers, networks = d._inventory(engine, row)
                _require(set(containers) == set(d.SERVICES) and set(networks) == set(d.NETS))
                checks[active] = "pass"
                active = "runtime_image_relationship"
                report["runtime_images"] = runtime_images(engine, containers, base)
                # Recheck ownership *and* exact image/container identities after
                # inspection, not a later unrelated replacement's readiness.
                current, current_nets = d._inventory(engine, row)
                _require({k:(v["Id"], v["Image"]) for k,v in current.items()} ==
                         {k:(v["Id"], v["Image"]) for k,v in containers.items()}
                         and {k:v["Id"] for k,v in current_nets.items()} ==
                         {k:v["Id"] for k,v in networks.items()})
                checks[active] = "pass"
                active = "self_readiness"
                observed = d._observation(row, current, datetime.now(timezone.utc))
                report["services"] = observed["services"]
                _require(all(s == {"deployment": "running", "readiness": "ready"}
                             for s in observed["services"].values()))
                checks[active] = "pass"
            engine.check_identity()
        report["phase_passed"] = True
    except ERRORS:
        checks[active] = "failed_or_unavailable"
    return report


def _main(inspector, description, argv=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("phase", choices=CHECKS)
    parser.add_argument("scope")
    parser.add_argument("generation")
    args = parser.parse_args(argv)
    try:
        # Nothing is pulled, built, scanned, exec'd, or started by this command.
        from dashboard.backend.free_lab_engine import Engine
        report = inspector(d.Registry(Path.home()/".agent-range-model-deployments"),
                         Engine, args.phase, args.scope, args.generation)
    except ERRORS:
        print(json.dumps({"status": "denied", "reason": "acceptance_input_denied"}))
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0 if report["phase_passed"] else 1


def main(argv=None):
    return _main(inspect, __doc__, argv)


if __name__ == "__main__":
    raise SystemExit(main())
