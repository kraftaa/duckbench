"""Serializable raw-trial result contract."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import csv
import json
from pathlib import Path


@dataclass(frozen=True)
class TrialResult:
    trial_id: str
    configuration: str
    seed: int
    commanded_speed_mps: float
    average_speed_mps: float
    velocity_rmse_mps: float
    completed: bool
    survived: bool
    fall_time_s: float | None
    push_impulse_ns: float | None
    push_force_n: float | None
    push_duration_s: float | None
    push_body: str | None
    push_point_m: tuple[float, float, float] | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def write_summary(path: str | Path, payload: dict[str, object]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_timeseries(path: str | Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("cannot write an empty timeseries")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
