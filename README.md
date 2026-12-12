# DuckBench

Reproducible locomotion policy benchmarking for Microduck.

DuckBench evaluates a complete locomotion configuration—robot model, ONNX
policy, observation contract, command limits, and simulation settings—rather
than treating a neural-network file as a standalone robot controller.

The MVP compares the official walking and roller configurations in two suites:

1. **Velocity tracking:** how closely actual forward speed follows commanded
   speed.
2. **Push resistance:** survival probability as lateral impulse increases.

## Status

The configuration, experiment, metric, and result contracts are implemented.
The next milestone is the headless MuJoCo/ONNX adapter for the official
Microduck models and policies.

## Design constraints

- Python 3.11–3.13 for the MVP.
- Headless, deterministic batch execution.
- Pushes recorded as impulse (N·s), force (N), duration (s), application body,
  and local application point (m).
- Falls detected by explicit trunk-height and upright-orientation thresholds.
- Raw trial rows retained; aggregate survival probabilities are derived rather
  than replacing the underlying evidence.
- Simulation results are not claims about physical-robot performance.
- Walking and roller results compare complete hardware-policy configurations,
  not isolated policy quality.

## Planned CLI

```bash
duckbench validate configs/walking.yaml
duckbench compare \
  --config-a configs/walking.yaml \
  --config-b configs/roller.yaml \
  --suite mvp \
  --trials 10 \
  --output results/mvp
```

## MVP completion criteria

- Both official configurations run headlessly.
- At least three common commanded speeds are measured.
- A lateral-impulse sweep produces survival probability curves.
- Runs pin MuJoCo, ONNX Runtime, timestep, policy frequency, model hashes, and
  policy hashes.
- One command produces trial CSV, summary JSON, charts, and representative
  videos.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pytest
```

DuckBench is licensed under the MIT License.
