# DuckBench

Reproducible locomotion policy benchmarking for Microduck.

DuckBench evaluates a complete locomotion configuration—robot model, ONNX
policy, observation contract, command limits, and simulation settings—rather
than treating a neural-network file as a standalone robot controller.

The MVP compares the official walking and roller configurations in two suites:

1. **Velocity tracking:** how closely actual forward speed follows commanded
   speed.
2. **Push resistance:** survival probability as lateral impulse increases.

## Preliminary native-simulation results

DuckBench now contains two reproducible baseline experiments using the official
public simulator assets pinned at commit
`a0d6bdcb515a73dbcae72ef6b5d281f18cf5da7d`.

![Commanded versus measured speed](evidence/velocity-baseline/velocity_tracking.svg)

The walking configuration remained almost stationary at commands from 0.10 to
0.20 m/s, then averaged 0.115 m/s at a 0.25 m/s command. The roller
configuration moved at every tested command and showed a sharp, poorly tracked
increase at 0.25 m/s. These are measurements, not yet an explanation of the
policy behavior.

![Survival probability versus lateral impulse](evidence/push-baseline/survival.svg)

At 0.25 m/s, both configurations survived every 0.05 and 0.10 N·s lateral
push. Across 20 deterministic push phases per impulse, survival fell as impulse
increased. At 0.40 N·s, rollers survived 11/20 trials and walking survived 6/20.

These are native headless MuJoCo results, not physical-robot results. Numerical
parity with the browser's WebAssembly execution path has not yet been
independently established. See the evidence READMEs for exact conditions and
limitations.

### Split-screen simulation

`duckbench render-video` produces a local split-screen MP4 and poster showing
both official configurations at the same command. It uses a shared fixed
camera and visual-only half-metre track markers. The media is generated from
the same benchmark runner and policies as the CSV evidence, not from a
separate animation. Generated MP4 and poster files are intentionally ignored
by Git; attach them directly to LinkedIn or another publishing platform.

## Status

The configuration, experiment, metric, result contracts, and headless
MuJoCo/ONNX runner are implemented. The official public simulator snapshot is
pinned by commit and fetched separately because its models and policies are
large upstream assets.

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
python -m pip install -e '.[dev,sim,video]'
pytest

duckbench fetch-official
duckbench run \
  --config configs/walking.example.yaml \
  --speed 0.2 \
  --duration 5 \
  --warmup 1 \
  --output results/walking-020

duckbench compare \
  --config-a configs/walking.example.yaml \
  --config-b configs/roller.example.yaml \
  --speeds 0.10,0.15,0.20,0.25 \
  --output results/velocity-comparison

duckbench push-sweep \
  --config-a configs/walking.example.yaml \
  --config-b configs/roller.example.yaml \
  --speed 0.25 \
  --impulses 0.05,0.10,0.20,0.30,0.40 \
  --trials 5 \
  --output results/push-comparison

duckbench render-video \
  --config-a configs/walking.example.yaml \
  --config-b configs/roller.example.yaml \
  --speed 0.25 \
  --duration 2.5 \
  --output results/walk-vs-roll.mp4
```

DuckBench is licensed under the MIT License.
