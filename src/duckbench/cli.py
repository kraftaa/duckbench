"""DuckBench command-line entry point."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from duckbench import __version__
from duckbench.config import ConfigurationError, load_config
from duckbench.experiments import Push, TrialSpec
from duckbench.official import AssetFetchError, fetch_official_assets
from duckbench.results import write_summary, write_timeseries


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
    fetch = commands.add_parser("fetch-official", help="fetch pinned official simulator assets")
    fetch.add_argument(
        "--destination",
        default="assets/upstream/microduck-simulator",
        help="asset checkout destination",
    )
    run = commands.add_parser("run", help="run one headless locomotion trial")
    run.add_argument("--config", required=True)
    run.add_argument("--speed", type=float, required=True, help="forward command in m/s")
    run.add_argument("--duration", type=float, default=5.0)
    run.add_argument("--warmup", type=float, default=1.0)
    run.add_argument("--seed", type=int, default=0)
    run.add_argument("--trial-id", default="trial-000")
    run.add_argument("--output", default="results/trial-000")
    compare = commands.add_parser("compare", help="compare configurations across speeds")
    compare.add_argument("--config-a", required=True)
    compare.add_argument("--config-b", required=True)
    compare.add_argument(
        "--speeds",
        default="0.10,0.15,0.20,0.25",
        help="comma-separated forward commands in m/s",
    )
    compare.add_argument("--duration", type=float, default=5.0)
    compare.add_argument("--warmup", type=float, default=1.0)
    compare.add_argument("--output", default="results/velocity-comparison")
    push = commands.add_parser("push-sweep", help="compare survival over lateral impulses")
    push.add_argument("--config-a", required=True)
    push.add_argument("--config-b", required=True)
    push.add_argument("--speed", type=float, default=0.25)
    push.add_argument("--impulses", default="0.05,0.10,0.20,0.30,0.40")
    push.add_argument("--trials", type=int, default=5)
    push.add_argument("--duration", type=float, default=6.0)
    push.add_argument("--warmup", type=float, default=1.0)
    push.add_argument("--push-time", type=float, default=2.0)
    push.add_argument("--push-duration", type=float, default=0.1)
    push.add_argument("--output", default="results/push-comparison")
    video = commands.add_parser("render-video", help="render a split-screen comparison MP4")
    video.add_argument("--config-a", required=True)
    video.add_argument("--config-b", required=True)
    video.add_argument("--speed", type=float, default=0.25)
    video.add_argument("--duration", type=float, default=5.0)
    video.add_argument("--output", default="results/walk-vs-roll.mp4")
    video.add_argument("--poster", default=None)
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
    if args.command == "fetch-official":
        try:
            destination = fetch_official_assets(args.destination)
        except AssetFetchError as exc:
            raise SystemExit(f"asset fetch error: {exc}") from exc
        print(destination)
        return 0
    if args.command == "run":
        from duckbench.microduck import MicroduckRunner

        config = load_config(args.config)
        trial = TrialSpec(
            trial_id=args.trial_id,
            seed=args.seed,
            commanded_speed_mps=args.speed,
            duration_s=args.duration,
            warmup_s=args.warmup,
        )
        simulation = MicroduckRunner(config).run(trial)
        output = Path(args.output)
        write_timeseries(output / "timeseries.csv", simulation.samples)
        write_summary(
            output / "summary.json",
            {
                "result": asdict(simulation.result),
                "provenance": simulation.provenance,
            },
        )
        print(json.dumps(asdict(simulation.result), indent=2, sort_keys=True))
        return 0
    if args.command == "compare":
        from duckbench.microduck import MicroduckRunner
        from duckbench.report import write_results_csv, write_velocity_svg

        try:
            speeds = [float(value.strip()) for value in args.speeds.split(",") if value.strip()]
        except ValueError as exc:
            raise SystemExit(f"invalid --speeds value: {args.speeds}") from exc
        if not speeds:
            raise SystemExit("--speeds must contain at least one value")
        output = Path(args.output)
        results = []
        provenance: dict[str, object] = {}
        for config_path in (args.config_a, args.config_b):
            config = load_config(config_path)
            runner = MicroduckRunner(config)
            config_results = []
            for speed in speeds:
                if not (
                    config.command_limits.forward_min_mps
                    <= speed
                    <= config.command_limits.forward_max_mps
                ):
                    continue
                trial_id = f"{config.name}-v{speed:.3f}-s0"
                simulation = runner.run(
                    TrialSpec(
                        trial_id=trial_id,
                        seed=0,
                        commanded_speed_mps=speed,
                        duration_s=args.duration,
                        warmup_s=args.warmup,
                    )
                )
                results.append(simulation.result)
                config_results.append(asdict(simulation.result))
                write_timeseries(output / "trials" / trial_id / "timeseries.csv", simulation.samples)
                config_provenance = dict(simulation.provenance)
                config_provenance.pop("trial", None)
                provenance[config.name] = config_provenance
            if not config_results:
                raise SystemExit(f"no requested speeds are valid for {config.name}")
        write_results_csv(output / "results.csv", results)
        write_velocity_svg(output / "velocity_tracking.svg", results)
        write_summary(
            output / "summary.json",
            {
                "experiment": "velocity-comparison",
                "duration_s": args.duration,
                "warmup_s": args.warmup,
                "requested_speeds_mps": speeds,
                "results": [asdict(result) for result in results],
                "provenance": provenance,
            },
        )
        print(json.dumps([asdict(result) for result in results], indent=2, sort_keys=True))
        return 0
    if args.command == "push-sweep":
        from duckbench.microduck import MicroduckRunner
        from duckbench.report import (
            survival_rows,
            write_results_csv,
            write_survival_csv,
            write_survival_svg,
        )

        try:
            impulses = [
                float(value.strip()) for value in args.impulses.split(",") if value.strip()
            ]
        except ValueError as exc:
            raise SystemExit(f"invalid --impulses value: {args.impulses}") from exc
        if not impulses or any(value <= 0 for value in impulses):
            raise SystemExit("--impulses must contain positive values")
        if args.trials <= 0:
            raise SystemExit("--trials must be positive")
        output = Path(args.output)
        results = []
        provenance: dict[str, object] = {}
        for config_path in (args.config_a, args.config_b):
            config = load_config(config_path)
            runner = MicroduckRunner(config)
            for impulse in impulses:
                for seed in range(args.trials):
                    # Shift by two policy periods per trial to sample distinct
                    # gait phases while keeping the schedule deterministic.
                    push_time = args.push_time + seed * (2 / config.policy_hz)
                    trial_id = f"{config.name}-j{impulse:.3f}-s{seed}"
                    simulation = runner.run(
                        TrialSpec(
                            trial_id=trial_id,
                            seed=seed,
                            commanded_speed_mps=args.speed,
                            duration_s=args.duration,
                            warmup_s=args.warmup,
                            push=Push(
                                impulse_ns=impulse,
                                duration_s=args.push_duration,
                                body="trunk_base",
                                point_m=(0.0, 0.0, 0.05),
                                direction=(0.0, 1.0, 0.0),
                            ),
                            push_time_s=push_time,
                        )
                    )
                    results.append(simulation.result)
                    write_timeseries(
                        output / "trials" / trial_id / "timeseries.csv",
                        simulation.samples,
                    )
                    config_provenance = dict(simulation.provenance)
                    config_provenance.pop("trial", None)
                    provenance[config.name] = config_provenance
        aggregate = survival_rows(results)
        write_results_csv(output / "results.csv", results)
        write_survival_csv(output / "survival.csv", aggregate)
        write_survival_svg(output / "survival.svg", aggregate)
        write_summary(
            output / "summary.json",
            {
                "experiment": "lateral-push-survival",
                "speed_mps": args.speed,
                "duration_s": args.duration,
                "warmup_s": args.warmup,
                "push_duration_s": args.push_duration,
                "push_body": "trunk_base",
                "push_point_m": [0.0, 0.0, 0.05],
                "push_direction_world": [0.0, 1.0, 0.0],
                "impulses_ns": impulses,
                "trials_per_impulse": args.trials,
                "survival": aggregate,
                "provenance": provenance,
            },
        )
        print(json.dumps(aggregate, indent=2, sort_keys=True))
        return 0
    if args.command == "render-video":
        from duckbench.video import (
            VideoSettings,
            combine_side_by_side,
            extract_poster,
            render_trial,
        )

        config_a = load_config(args.config_a)
        config_b = load_config(args.config_b)
        settings = VideoSettings()
        output = Path(args.output)
        with tempfile.TemporaryDirectory(prefix="duckbench-video-") as temp_dir:
            temp = Path(temp_dir)
            left = temp / "left.mp4"
            right = temp / "right.mp4"
            first = render_trial(
                config_a,
                TrialSpec(
                    trial_id=f"{config_a.name}-video",
                    seed=0,
                    commanded_speed_mps=args.speed,
                    duration_s=args.duration,
                ),
                left,
                label=config_a.name,
                settings=settings,
            )
            second = render_trial(
                config_b,
                TrialSpec(
                    trial_id=f"{config_b.name}-video",
                    seed=0,
                    commanded_speed_mps=args.speed,
                    duration_s=args.duration,
                ),
                right,
                label=config_b.name,
                settings=settings,
            )
            combine_side_by_side(left, right, output)
        poster = Path(args.poster) if args.poster else output.with_suffix(".png")
        extract_poster(output, poster, at_s=min(2.5, args.duration / 2))
        summary = {
            "output": str(output),
            "poster": str(poster),
            "speed_mps": args.speed,
            "duration_s": args.duration,
            "fps": settings.fps,
            "left": asdict(first.result),
            "right": asdict(second.result),
            "left_provenance": first.provenance,
            "right_provenance": second.provenance,
        }
        write_summary(output.with_suffix(".json"), summary)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
