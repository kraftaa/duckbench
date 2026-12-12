"""Configuration contracts for complete locomotion configurations."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml


class ConfigurationError(ValueError):
    """Raised when a benchmark configuration is incomplete or inconsistent."""


@dataclass(frozen=True)
class CommandLimits:
    forward_min_mps: float
    forward_max_mps: float

    def __post_init__(self) -> None:
        if self.forward_min_mps >= self.forward_max_mps:
            raise ConfigurationError("forward_min_mps must be below forward_max_mps")


@dataclass(frozen=True)
class FallThresholds:
    min_body_height_m: float
    min_upright_z: float

    def __post_init__(self) -> None:
        if self.min_body_height_m <= 0:
            raise ConfigurationError("min_body_height_m must be positive")
        if not 0 <= self.min_upright_z <= 1:
            raise ConfigurationError("min_upright_z must be between 0 and 1")


@dataclass(frozen=True)
class LocomotionConfig:
    name: str
    model_path: Path
    policy_path: Path
    observation_schema: str
    command_limits: CommandLimits
    fall_thresholds: FallThresholds
    timestep_s: float
    policy_hz: float
    settle_s: float = 2.0
    source_repository: str | None = None
    source_revision: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ConfigurationError("name must not be empty")
        if not self.observation_schema.strip():
            raise ConfigurationError("observation_schema must not be empty")
        if self.timestep_s <= 0:
            raise ConfigurationError("timestep_s must be positive")
        if self.policy_hz <= 0:
            raise ConfigurationError("policy_hz must be positive")
        if self.settle_s < 0:
            raise ConfigurationError("settle_s must be non-negative")
        ratio = (1 / self.policy_hz) / self.timestep_s
        if abs(ratio - round(ratio)) > 1e-9:
            raise ConfigurationError(
                "policy period must be an integer number of simulation timesteps"
            )

    def validate_assets(self) -> None:
        for label, path in (("model", self.model_path), ("policy", self.policy_path)):
            if not path.is_file():
                raise ConfigurationError(f"{label} asset does not exist: {path}")

    def asset_hashes(self) -> dict[str, str]:
        self.validate_assets()
        return {
            "model_sha256": _file_sha256(self.model_path),
            "policy_sha256": _file_sha256(self.policy_path),
        }


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_config(path: str | Path, *, require_assets: bool = True) -> LocomotionConfig:
    config_path = Path(path).resolve()
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigurationError(f"configuration does not exist: {config_path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"invalid YAML in {config_path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigurationError("configuration root must be a mapping")

    def required(mapping: dict[str, Any], key: str) -> Any:
        if key not in mapping:
            raise ConfigurationError(f"missing required field: {key}")
        return mapping[key]

    limits_raw = required(raw, "command_limits")
    fall_raw = required(raw, "fall_thresholds")
    if not isinstance(limits_raw, dict) or not isinstance(fall_raw, dict):
        raise ConfigurationError("command_limits and fall_thresholds must be mappings")

    base = config_path.parent
    config = LocomotionConfig(
        name=str(required(raw, "name")),
        model_path=(base / str(required(raw, "model"))).resolve(),
        policy_path=(base / str(required(raw, "policy"))).resolve(),
        observation_schema=str(required(raw, "observation_schema")),
        command_limits=CommandLimits(
            forward_min_mps=float(required(limits_raw, "forward_min_mps")),
            forward_max_mps=float(required(limits_raw, "forward_max_mps")),
        ),
        fall_thresholds=FallThresholds(
            min_body_height_m=float(required(fall_raw, "min_body_height_m")),
            min_upright_z=float(required(fall_raw, "min_upright_z")),
        ),
        timestep_s=float(required(raw, "timestep_s")),
        policy_hz=float(required(raw, "policy_hz")),
        settle_s=float(raw.get("settle_s", 2.0)),
        source_repository=(
            str(raw["source_repository"]) if raw.get("source_repository") else None
        ),
        source_revision=(str(raw["source_revision"]) if raw.get("source_revision") else None),
    )
    if require_assets:
        config.validate_assets()
    return config
