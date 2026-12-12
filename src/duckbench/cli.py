"""DuckBench command-line entry point."""

from __future__ import annotations

import argparse
import json

from duckbench import __version__
from duckbench.config import ConfigurationError, load_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="duckbench")
    parser.add_argument("--version", action="version", version=f"duckbench {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate a locomotion configuration")
    validate.add_argument("config")
    validate.add_argument(
        "--allow-missing-assets",
        action="store_true",
        help="validate fields without requiring model and policy files",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        try:
            config = load_config(args.config, require_assets=not args.allow_missing_assets)
        except ConfigurationError as exc:
            raise SystemExit(f"configuration error: {exc}") from exc
        payload: dict[str, object] = {
            "name": config.name,
            "model": str(config.model_path),
            "policy": str(config.policy_path),
            "observation_schema": config.observation_schema,
            "timestep_s": config.timestep_s,
            "policy_hz": config.policy_hz,
        }
        if not args.allow_missing_assets:
            payload.update(config.asset_hashes())
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
