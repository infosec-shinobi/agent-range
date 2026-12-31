"""Explicit host-only model profile staging; no Docker or model calls."""
import argparse
import json
from pathlib import Path

from dashboard.backend.model_gateway_contract import MAX_CONFIG_BYTES
from dashboard.backend.model_profile import ModelProfile, ProfileError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--provider", choices=("litellm", "bifrost"), default="litellm")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init").add_argument("scope")
    for action in ("stage", "stage-sealed", "revoke-config"):
        sub.add_parser(action).add_argument("config", type=Path)
    for action in ("verify", "verify-sealed", "approve", "revoke"):
        cmd = sub.add_parser(action)
        cmd.add_argument("scope")
        cmd.add_argument("generation")
        if action == "approve":
            cmd.add_argument("--previous")
    args = parser.parse_args(argv)
    try:
        profile_type = ModelProfile
        if args.provider == "bifrost":
            from dashboard.backend.bifrost_model_profile import BifrostModelProfile
            profile_type = BifrostModelProfile
        profile = profile_type(args.root)
        if args.action == "init":
            profile_type.initialize(args.root, args.scope)
        elif args.action in ("stage", "stage-sealed", "revoke-config"):
            with args.config.open("rb") as stream:
                raw = stream.read(MAX_CONFIG_BYTES + 1)
            if args.action == "stage":
                profile.stage(raw)
            elif args.action == "stage-sealed":
                profile.stage_sealed(raw)
            else:
                profile.revoke_config(profile._parse_config(raw))
        else:
            kwargs = {"previous": args.previous} if args.action == "approve" else {}
            method = {"verify": profile.load, "verify-sealed": profile.load_sealed, "approve": profile.approve, "revoke": profile.revoke}[args.action]
            method(args.scope, args.generation, **kwargs)
        print(json.dumps({"status": "ok", "operation": args.action}))
        return 0
    except (OSError, ProfileError) as exc:
        print(json.dumps({"status": "denied", "reason": str(exc) if isinstance(exc, ProfileError)
                          else "profile_storage_denied"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
