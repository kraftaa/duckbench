from duckbench.report import survival_rows, write_results_csv, write_velocity_svg
from duckbench.results import TrialResult


def result(name: str, commanded: float, actual: float) -> TrialResult:
    return TrialResult(
        trial_id=f"{name}-{commanded}",
        configuration=name,
        seed=0,
        commanded_speed_mps=commanded,
        average_speed_mps=actual,
        velocity_rmse_mps=abs(commanded - actual),
        completed=True,
        survived=True,
        fall_time_s=None,
        push_impulse_ns=None,
        push_force_n=None,
        push_duration_s=None,
        push_body=None,
        push_point_m=None,
    )


def test_writes_comparison_outputs(tmp_path) -> None:
    results = [result("walking", 0.1, 0.08), result("roller", 0.1, 0.12)]
    write_results_csv(tmp_path / "results.csv", results)
    write_velocity_svg(tmp_path / "chart.svg", results)

    assert "walking" in (tmp_path / "results.csv").read_text()
    svg = (tmp_path / "chart.svg").read_text()
    assert "Microduck velocity tracking" in svg
    assert "roller" in svg


def test_aggregates_survival_probability() -> None:
    first = result("walking", 0.1, 0.08)
    second = TrialResult(
        **{
            **first.__dict__,
            "trial_id": "walking-push-2",
            "survived": False,
            "push_impulse_ns": 0.2,
        }
    )
    first = TrialResult(**{**first.__dict__, "push_impulse_ns": 0.2})
    rows = survival_rows([first, second])
    assert rows[0]["survival_probability"] == 0.5
