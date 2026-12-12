# Lateral-push baseline

This experiment measures survival probability as lateral impulse increases for
the official public Microduck walking and roller configurations.

## Conditions

- Upstream revision: `a0d6bdcb515a73dbcae72ef6b5d281f18cf5da7d`
- MuJoCo: 3.11.0
- ONNX Runtime: 1.24.4
- Physics timestep: 0.005 s
- Policy frequency: 50 Hz
- Forward command: 0.25 m/s
- Push body: `trunk_base`
- Local application point: `(0, 0, 0.05)` m
- World direction: lateral `+Y`
- Force duration: 0.1 s
- Impulses: 0.05, 0.10, 0.20, 0.30, and 0.40 N·s
- 20 deterministic push phases per configuration and impulse
- Fall: trunk below 0.02 m or local-up/world-Z alignment below 0.5

## Results

| Impulse (N·s) | Walking survival | Roller survival |
|---:|---:|---:|
| 0.05 | 20/20 | 20/20 |
| 0.10 | 20/20 | 20/20 |
| 0.20 | 18/20 | 20/20 |
| 0.30 | 10/20 | 14/20 |
| 0.40 | 6/20 | 11/20 |

## Interpretation limits

The trials vary push timing deterministically to sample different locomotion
phases; they are not independent random draws from real-world conditions.
Survival means the locomotion policy never crossed the fall thresholds during
the six-second trial. Automatic stand-up recovery is deliberately excluded.
These results compare complete hardware-policy configurations in native
simulation and do not establish physical-robot robustness.

Files:

- `results.csv`: all 200 raw trial outcomes
- `survival.csv`: aggregated survival probabilities
- `summary.json`: exact conditions, asset hashes, and runtime versions
- `survival.svg`: generated probability chart
