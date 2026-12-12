import json
from pathlib import Path

from duckbench.cli import main


def test_validate_without_assets(capsys, tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        """
name: example
model: missing.xml
policy: missing.onnx
observation_schema: microduck-61d
command_limits: {forward_min_mps: -0.3, forward_max_mps: 0.3}
fall_thresholds: {min_body_height_m: 0.12, min_upright_z: 0.5}
timestep_s: 0.002
policy_hz: 50
""",
        encoding="utf-8",
    )

    assert main(["validate", str(config), "--allow-missing-assets"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["name"] == "example"
    assert payload["policy_hz"] == 50
