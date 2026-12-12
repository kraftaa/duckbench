from pathlib import Path

import pytest

from duckbench.config import ConfigurationError, load_config


def test_loads_relative_assets_and_hashes(tmp_path: Path) -> None:
    (tmp_path / "robot.xml").write_text("<mujoco/>", encoding="utf-8")
    (tmp_path / "policy.onnx").write_bytes(b"policy")
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
name: test-walker
model: robot.xml
policy: policy.onnx
observation_schema: microduck-61d
command_limits:
  forward_min_mps: -0.3
  forward_max_mps: 0.3
fall_thresholds:
  min_body_height_m: 0.12
  min_upright_z: 0.5
timestep_s: 0.002
policy_hz: 50
""",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.model_path == tmp_path / "robot.xml"
    assert config.policy_path == tmp_path / "policy.onnx"
    assert len(config.asset_hashes()["policy_sha256"]) == 64


def test_rejects_non_integral_policy_period(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
name: invalid
model: missing.xml
policy: missing.onnx
observation_schema: microduck-61d
command_limits: {forward_min_mps: -0.3, forward_max_mps: 0.3}
fall_thresholds: {min_body_height_m: 0.12, min_upright_z: 0.5}
timestep_s: 0.003
policy_hz: 50
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="integer number"):
        load_config(config_path, require_assets=False)
