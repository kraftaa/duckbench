# Velocity baseline

This is DuckBench's first native headless comparison of the official public
Microduck walking and roller configurations.

## Conditions

- Upstream snapshot: `pollen-robotics/microduck-simulator`
- Upstream revision: `a0d6bdcb515a73dbcae72ef6b5d281f18cf5da7d`
- MuJoCo: 3.11.0
- ONNX Runtime: 1.24.4
- Physics timestep: 0.005 s
- Policy frequency: 50 Hz
- Settle phase: 2 s
- Trial duration: 5 s
- Measurement warmup: 1 s
- Commands: 0.10, 0.15, 0.20, and 0.25 m/s
- One deterministic run per configuration and command

## Results

| Configuration | Command (m/s) | Measured mean (m/s) | RMSE (m/s) | Survived |
|---|---:|---:|---:|---:|
| Walking | 0.10 | -0.000 | 0.100 | yes |
| Walking | 0.15 | 0.000 | 0.150 | yes |
| Walking | 0.20 | 0.000 | 0.200 | yes |
| Walking | 0.25 | 0.115 | 0.136 | yes |
| Roller | 0.10 | 0.072 | 0.038 | yes |
| Roller | 0.15 | 0.106 | 0.048 | yes |
| Roller | 0.20 | 0.115 | 0.087 | yes |
| Roller | 0.25 | 0.696 | 0.466 | yes |

The reported velocity is the trunk's world velocity projected onto its local
forward axis. Full-precision values are in `results.csv`.

## Interpretation limits

The abrupt transitions are observations that need further investigation. They
must not be presented as real-robot performance or as isolated policy quality:
the walking and roller tests use different physical models. Numerical parity
with the official browser's WebAssembly runtime has not yet been independently
verified.

Files:

- `results.csv`: one row per configuration and command
- `summary.json`: exact asset hashes, runtime versions, and conditions
- `velocity_tracking.svg`: generated comparison chart
