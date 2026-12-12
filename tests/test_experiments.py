import pytest

from duckbench.experiments import Push, TrialSpec


def test_push_records_force_and_normalizes_direction() -> None:
    push = Push(
        impulse_ns=0.4,
        duration_s=0.1,
        body="trunk_base",
        point_m=(0.0, 0.0, 0.05),
        direction=(0.0, 2.0, 0.0),
    )

    assert push.force_n == pytest.approx(4.0)
    assert push.unit_direction == pytest.approx((0.0, 1.0, 0.0))


def test_trial_requires_push_and_time_together() -> None:
    with pytest.raises(ValueError, match="provided together"):
        TrialSpec(
            trial_id="trial-1",
            seed=0,
            commanded_speed_mps=0.2,
            duration_s=5.0,
            push_time_s=2.0,
        )
