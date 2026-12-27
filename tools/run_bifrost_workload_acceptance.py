"""H04.3d2: explicit one-time Bifrost synthetic workload acceptance, trusted host only."""
import time

from tools import inspect_bifrost_acceptance as inventory
from tools import manage_model_deployment as d
from tools import run_model_workload_acceptance as common


def _exec(engine, cid, operation, data=None):
    return common._exec_fixed(engine, cid, operation, data, provider="bifrost")


def _effects(value):
    common._require(type(value) is dict and set(value)=={"epoch","dispatches","attempts"})
    epoch,count=common._effects({k:value[k] for k in ("epoch","dispatches")})
    attempts=value["attempts"]
    common._require(type(attempts) is int and count<=attempts<=2**63-1)
    return epoch,count,attempts


def _vendor_denials(value):
    # Only normalized positive observations from the fixed native probe.
    return (type(value) is dict and value=={
        "unauthenticated_inference":"denied", "direct_key_inference":"denied",
        "virtual_key_management":"denied", "local_storage":"observed"})


def run(registry, engine_factory, scope, generation, *, execute=_exec, wait=time.sleep):
    return common._run(registry, engine_factory, scope, generation, execute=execute, wait=wait,
                       provider="bifrost", profile_type=d.BifrostModelProfile,
                       store_type=d.BifrostApprovalStore, runtime_images=lambda engine, containers:
                       inventory._runtime_images(engine, containers, inventory._bases(engine)[0]),
                       vendor_denials=_vendor_denials, effects=_effects)


def retained(registry, engine_factory, scope, generation):
    return common._retained(registry, engine_factory, scope, generation, provider="bifrost",
                            profile_type=d.BifrostModelProfile, store_type=d.BifrostApprovalStore)


def main(argv=None):
    return common._main(run, retained, __doc__, argv)


if __name__=="__main__":
    raise SystemExit(main())
