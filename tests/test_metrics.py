import pytest

from duckbench.metrics import is_fallen, survival_probability, velocity_tracking_rmse


def test_velocity_tracking_rmse() -> None:
    assert velocity_tracking_rmse([0.2, 0.2], [0.1, 0.3]) == pytest.approx(0.1)


def test_fall_detection_uses_height_or_orientation() -> None:
    thresholds = {"min_body_height_m": 0.12, "min_upright_z": 0.5}
    assert not is_fallen(body_height_m=0.2, upright_z=0.9, **thresholds)
    assert is_fallen(body_height_m=0.1, upright_z=0.9, **thresholds)
    assert is_fallen(body_height_m=0.2, upright_z=0.4, **thresholds)


def test_survival_probability() -> None:
    assert survival_probability([True, False, True, True]) == pytest.approx(0.75)
