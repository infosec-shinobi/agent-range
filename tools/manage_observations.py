"""Trusted host-only registration CLI. Never launches or stops a container."""
import argparse
import json

from dashboard.backend.observation_registry import Registry, RegistryError, PROFILES
from dashboard.backend.service_observation import ObservationError, SERVICES
from tools.validate_manifest import ROOT


def main(argv=None, registry=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("register", "rotate"):
        cmd = commands.add_parser(action)
        cmd.add_argument("scope")
        cmd.add_argument("--profile", choices=sorted(PROFILES), required=True)
        cmd.add_argument("--enable", action="append", choices=sorted(SERVICES), default=[])
        cmd.add_argument("--disable", action="append", choices=sorted(SERVICES), default=[])
        if action == "rotate":
            cmd.add_argument("--expected-generation", required=True)
    revoke = commands.add_parser("revoke")
    revoke.add_argument("scope")
    revoke.add_argument("--expected-generation", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("scope")
    inspect.add_argument("--expected-generation", required=True)
    show = commands.add_parser("show")
    show.add_argument("scope")
    commands.add_parser("list")
    args = parser.parse_args(argv)
    registry = registry or Registry(ROOT/"data"/"observations")
    try:
        if args.command == "inspect":
            from tools.inspect_observation_deployment import inspect
            result = inspect(registry, args.scope, args.expected_generation)
            print(json.dumps(result, indent=2))
            return 0 if result["result"] == "observed" else 1
        elif args.command == "list":
            result = {"scopes": [scope.public() for scope in registry.list()]}
        elif args.command == "revoke":
            registry.revoke(args.scope, args.expected_generation)
            result = {"status": "revoked", "scope_id": args.scope}
        else:
            if args.command == "show":
                scope = registry.get(args.scope)
                if scope is None:
                    raise RegistryError("scope_unknown")
            else:
                scope = registry.register(args.scope, args.profile, enabled=args.enable,
                                          disabled=args.disable,
                                          previous=getattr(args, "expected_generation", None))
            result = scope.public()
            # The path is for the trusted terminal operator only. Not in the API.
            result["collector_directory"] = str(registry.directory_for(scope))
        print(json.dumps(result, indent=2))
        return 0
    except (ObservationError, RegistryError) as error:
        print(str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
