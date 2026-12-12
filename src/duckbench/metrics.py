"""Pure metric functions used by benchmark runners and analysis."""

from __future__ import annotations

from math import sqrt
from statistics import fmean
from typing import Iterable


def velocity_tracking_rmse(
    commanded_mps: Iterable[float], actual_mps: Iterable[float]
) -> float:
    commanded = list(commanded_mps)
    actual = list(actual_mps)
    if len(commanded) != len(actual):
        raise ValueError("commanded and actual samples must have equal length")
    if not commanded:
        raise ValueError("at least one velocity sample is required")
    return sqrt(fmean((target - measured) ** 2 for target, measured in zip(commanded, actual)))


def is_fallen(
    *, body_height_m: float, upright_z: float, min_body_height_m: float, min_upright_z: float
) -> bool:
    """Return whether either explicit fall threshold has been crossed.

    ``upright_z`` is the world-Z component of the trunk's local up vector:
    1 is upright, 0 is horizontal, and -1 is upside down.
    """

    return body_height_m < min_body_height_m or upright_z < min_upright_z


def survival_probability(outcomes: Iterable[bool]) -> float:
    values = list(outcomes)
    if not values:
        raise ValueError("at least one outcome is required")
    return sum(values) / len(values)
