"""Experiment definitions independent of a specific simulator adapter."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Push:
    impulse_ns: float
    duration_s: float
    body: str
    point_m: tuple[float, float, float]
    direction: tuple[float, float, float] = (0.0, 1.0, 0.0)

    def __post_init__(self) -> None:
        if self.impulse_ns <= 0:
            raise ValueError("impulse_ns must be positive")
        if self.duration_s <= 0:
            raise ValueError("duration_s must be positive")
        if not self.body.strip():
            raise ValueError("body must not be empty")
        norm = sum(component * component for component in self.direction) ** 0.5
        if norm == 0:
            raise ValueError("direction must be non-zero")

    @property
    def force_n(self) -> float:
        return self.impulse_ns / self.duration_s

    @property
    def unit_direction(self) -> tuple[float, float, float]:
        norm = sum(component * component for component in self.direction) ** 0.5
        return tuple(component / norm for component in self.direction)  # type: ignore[return-value]


@dataclass(frozen=True)
class TrialSpec:
    trial_id: str
    seed: int
    commanded_speed_mps: float
    duration_s: float
    warmup_s: float = 0.0
    push: Push | None = None
    push_time_s: float | None = None

    def __post_init__(self) -> None:
        if self.duration_s <= 0:
            raise ValueError("duration_s must be positive")
        if not 0 <= self.warmup_s < self.duration_s:
            raise ValueError("warmup_s must be non-negative and shorter than duration_s")
        if (self.push is None) != (self.push_time_s is None):
            raise ValueError("push and push_time_s must be provided together")
        if self.push_time_s is not None and not 0 < self.push_time_s < self.duration_s:
            raise ValueError("push_time_s must fall inside the trial")
