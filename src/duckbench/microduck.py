"""Headless MuJoCo/ONNX execution for legacy public Microduck policies."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
import tempfile
from typing import Any, Callable
import xml.etree.ElementTree as ET

from duckbench.config import LocomotionConfig
from duckbench.experiments import TrialSpec
from duckbench.metrics import is_fallen, velocity_tracking_rmse
from duckbench.results import TrialResult


JOINT_NAMES = (
    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle",
    "neck_pitch",
    "head_pitch",
    "head_yaw",
    "head_roll",
    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle",
)
DEFAULT_POSE = (
    0.0,
    -0.08726646259971647,
    -0.457924,
    -0.004940,
    0.452984,
    0.3490658503988659,
    0.3490658503988659,
    0.0,
    0.0,
    0.0,
    0.08726646259971647,
    0.457924,
    0.004940,
    -0.452984,
)
OBS_SIZE = 61
ACTION_SIZE = 14
COMMAND_SIZE = 13


class SimulationContractError(RuntimeError):
    """Raised when an asset does not match the public Microduck contract."""


@dataclass(frozen=True)
class SimulationRun:
    result: TrialResult
    samples: list[dict[str, object]]
    provenance: dict[str, object]


FrameCallback = Callable[[Any, Any, float], None]


def runtime_versions() -> dict[str, str]:
    return {
        "mujoco": version("mujoco"),
        "numpy": version("numpy"),
        "onnxruntime": version("onnxruntime"),
    }


class MicroduckRunner:
    """Execute a public 61D/14-action Microduck policy headlessly."""

    def __init__(self, config: LocomotionConfig) -> None:
        import mujoco
        import numpy as np
        import onnxruntime as ort

        config.validate_assets()
        if config.observation_schema != "microduck-61d":
            raise SimulationContractError(
                f"unsupported observation schema: {config.observation_schema}"
            )
        self.config = config
        self.mujoco = mujoco
        self.np = np
        self.model = self._load_model_with_floor(config.model_path)
        self.model.opt.timestep = config.timestep_s
        self.data = mujoco.MjData(self.model)
        self.session = ort.InferenceSession(
            str(config.policy_path), providers=["CPUExecutionProvider"]
        )
        input_meta = self.session.get_inputs()[0]
        output_meta = self.session.get_outputs()[0]
        if input_meta.shape[-1] != OBS_SIZE or output_meta.shape[-1] != ACTION_SIZE:
            raise SimulationContractError(
                f"policy shape {input_meta.shape}->{output_meta.shape}, expected "
                f"[1,{OBS_SIZE}]->[1,{ACTION_SIZE}]"
            )
        self.input_name = input_meta.name
        self.output_name = output_meta.name
        self.decimation = round((1 / config.policy_hz) / config.timestep_s)
        self.qpos_adr = [self._joint_qpos_address(name) for name in JOINT_NAMES]
        self.dof_adr = [self._joint_dof_address(name) for name in JOINT_NAMES]
        self.free_joint_id = self._named_id(mujoco.mjtObj.mjOBJ_JOINT, "trunk_base_freejoint")
        self.free_qpos_adr = int(self.model.jnt_qposadr[self.free_joint_id])
        self.free_dof_adr = int(self.model.jnt_dofadr[self.free_joint_id])
        self.trunk_id = self._named_id(mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
        gyro_id = self._named_id(mujoco.mjtObj.mjOBJ_SENSOR, "imu_ang_vel")
        self.gyro_adr = int(self.model.sensor_adr[gyro_id])
        self.last_action = np.zeros(ACTION_SIZE, dtype=np.float32)

    def _load_model_with_floor(self, model_path: Path):
        root = ET.parse(model_path).getroot()
        # The browser snapshot keeps its decimated simulator meshes in
        # ``meshes/`` and supplies them through a WASM VFS, while the upstream
        # MJCF retains the training repository's original ``assets`` meshdir.
        # Native MuJoCo resolves files from disk, so point the generated scene
        # at the snapshot's actual directory without modifying the source XML.
        compiler = root.find("compiler")
        if compiler is None:
            raise SimulationContractError("MJCF has no compiler element")
        simulator_meshes = model_path.parent / "meshes"
        if simulator_meshes.is_dir():
            compiler.set("meshdir", "meshes")
        worldbody = root.find("worldbody")
        if worldbody is None:
            raise SimulationContractError("MJCF has no worldbody")
        floor = ET.Element(
            "geom",
            {
                "name": "duckbench_floor",
                "type": "plane",
                "size": "0 0 0.05",
                "pos": "0 0 0",
                "friction": "1 0.005 0.0001",
                "rgba": "0.24 0.27 0.31 1",
            },
        )
        worldbody.insert(0, floor)
        # Visual-only half-metre markers make fixed-camera velocity videos
        # legible without changing contacts or dynamics.
        for index, marker_x in enumerate(
            (-0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5)
        ):
            worldbody.insert(
                1 + index,
                ET.Element(
                    "geom",
                    {
                        "name": f"duckbench_marker_{index}",
                        "type": "box",
                        "pos": f"{marker_x} 0 0.001",
                        "size": "0.008 1.6 0.001",
                        "contype": "0",
                        "conaffinity": "0",
                        "group": "2",
                        "rgba": "0.72 0.76 0.80 0.65",
                    },
                ),
            )
        with tempfile.NamedTemporaryFile(
            mode="wb", suffix=".xml", dir=model_path.parent, delete=False
        ) as handle:
            scene_path = Path(handle.name)
            ET.ElementTree(root).write(handle, encoding="utf-8", xml_declaration=True)
        try:
            return self.mujoco.MjModel.from_xml_path(str(scene_path))
        finally:
            scene_path.unlink(missing_ok=True)

    def _named_id(self, object_type, name: str) -> int:
        object_id = self.mujoco.mj_name2id(self.model, object_type, name)
        if object_id < 0:
            raise SimulationContractError(f"MJCF is missing {name}")
        return int(object_id)

    def _joint_qpos_address(self, name: str) -> int:
        joint_id = self._named_id(self.mujoco.mjtObj.mjOBJ_JOINT, name)
        return int(self.model.jnt_qposadr[joint_id])

    def _joint_dof_address(self, name: str) -> int:
        joint_id = self._named_id(self.mujoco.mjtObj.mjOBJ_JOINT, name)
        return int(self.model.jnt_dofadr[joint_id])

    def reset(self) -> None:
        self.mujoco.mj_resetData(self.model, self.data)
        qpos = self.data.qpos
        base = self.free_qpos_adr
        qpos[base : base + 7] = (0.0, 0.0, 0.12, 1.0, 0.0, 0.0, 0.0)
        # The public browser simulator constructs its STAND keyframe from the
        # same reference pose and keeps input locked while the policy settles.
        for address, target in zip(self.qpos_adr, DEFAULT_POSE):
            qpos[address] = target
        self.data.ctrl[:] = DEFAULT_POSE
        self.last_action.fill(0)
        self.mujoco.mj_forward(self.model, self.data)

    def _orientation(self):
        return self.data.xmat[self.trunk_id].reshape(3, 3)

    def _upright_z(self) -> float:
        return float(self._orientation()[2, 2])

    def _forward_speed(self) -> float:
        rotation = self._orientation()
        forward_world = rotation[:, 0]
        world_velocity = self.data.qvel[self.free_dof_adr : self.free_dof_adr + 3]
        return float(self.np.dot(forward_world, world_velocity))

    def _observation(self, commanded_speed_mps: float):
        rotation = self._orientation()
        projected_gravity = rotation.T @ self.np.array([0.0, 0.0, -1.0])
        joint_pos = self.np.array(
            [self.data.qpos[address] for address in self.qpos_adr]
        ) - self.np.asarray(DEFAULT_POSE)
        joint_vel = self.np.array([self.data.qvel[address] for address in self.dof_adr])
        command = self.np.zeros(COMMAND_SIZE, dtype=self.np.float32)
        command[0] = commanded_speed_mps
        observation = self.np.concatenate(
            (
                self.data.sensordata[self.gyro_adr : self.gyro_adr + 3],
                projected_gravity,
                joint_pos,
                joint_vel,
                self.last_action,
                command,
            )
        ).astype(self.np.float32)
        if observation.shape != (OBS_SIZE,):
            raise SimulationContractError(f"constructed observation shape {observation.shape}")
        return observation

    def _apply_push(self, spec: TrialSpec, time_s: float) -> bool:
        if spec.push is None or spec.push_time_s is None:
            return False
        active = spec.push_time_s <= time_s < spec.push_time_s + spec.push.duration_s
        body_id = self._named_id(self.mujoco.mjtObj.mjOBJ_BODY, spec.push.body)
        self.data.xfrc_applied[body_id, :] = 0
        if not active:
            return False
        direction = self.np.asarray(spec.push.unit_direction)
        force = direction * spec.push.force_n
        rotation = self.data.xmat[body_id].reshape(3, 3)
        arm_world = rotation @ self.np.asarray(spec.push.point_m)
        torque = self.np.cross(arm_world, force)
        self.data.xfrc_applied[body_id, :3] = force
        self.data.xfrc_applied[body_id, 3:] = torque
        return True

    def run(
        self, spec: TrialSpec, *, frame_callback: FrameCallback | None = None
    ) -> SimulationRun:
        if not (
            self.config.command_limits.forward_min_mps
            <= spec.commanded_speed_mps
            <= self.config.command_limits.forward_max_mps
        ):
            raise ValueError("commanded speed is outside the configuration limits")
        self.reset()

        def step_policy(commanded_speed_mps: float, elapsed_s: float) -> bool:
            observation = self._observation(commanded_speed_mps)
            action = self.session.run(
                [self.output_name], {self.input_name: observation.reshape(1, -1)}
            )[0][0].astype(self.np.float32)
            if not self.np.isfinite(action).all():
                raise SimulationContractError("policy produced a non-finite action")
            self.last_action[:] = action
            self.data.ctrl[:] = self.np.asarray(DEFAULT_POSE) + action
            push_active = False
            for substep in range(self.decimation):
                substep_elapsed = elapsed_s + substep * self.config.timestep_s
                push_active = self._apply_push(spec, substep_elapsed) or push_active
                self.mujoco.mj_step(self.model, self.data)
            return push_active

        settle_end = float(self.data.time) + self.config.settle_s
        while self.data.time < settle_end:
            step_policy(0.0, -1.0)
            height = float(self.data.qpos[self.free_qpos_adr + 2])
            if is_fallen(
                body_height_m=height,
                upright_z=self._upright_z(),
                min_body_height_m=self.config.fall_thresholds.min_body_height_m,
                min_upright_z=self.config.fall_thresholds.min_upright_z,
            ):
                raise SimulationContractError("configuration fell during the settle phase")

        trial_start_s = float(self.data.time)
        samples: list[dict[str, object]] = []
        fallen = False
        fall_time_s: float | None = None
        while self.data.time - trial_start_s < spec.duration_s:
            elapsed_s = float(self.data.time) - trial_start_s
            push_active = step_policy(spec.commanded_speed_mps, elapsed_s)
            height = float(self.data.qpos[self.free_qpos_adr + 2])
            upright_z = self._upright_z()
            forward_speed = self._forward_speed()
            fallen = is_fallen(
                body_height_m=height,
                upright_z=upright_z,
                min_body_height_m=self.config.fall_thresholds.min_body_height_m,
                min_upright_z=self.config.fall_thresholds.min_upright_z,
            )
            samples.append(
                {
                    "time_s": round(float(self.data.time) - trial_start_s, 9),
                    "commanded_speed_mps": spec.commanded_speed_mps,
                    "forward_speed_mps": forward_speed,
                    "body_height_m": height,
                    "upright_z": upright_z,
                    "fallen": fallen,
                    "push_active": push_active,
                    "x_m": float(self.data.qpos[self.free_qpos_adr]),
                    "y_m": float(self.data.qpos[self.free_qpos_adr + 1]),
                }
            )
            if frame_callback is not None:
                frame_callback(self.model, self.data, float(self.data.time) - trial_start_s)
            if fallen:
                fall_time_s = float(self.data.time) - trial_start_s
                break

        measured = [row for row in samples if float(row["time_s"]) >= spec.warmup_s]
        if not measured:
            raise SimulationContractError("trial produced no post-warmup samples")
        actual = [float(row["forward_speed_mps"]) for row in measured]
        commanded = [spec.commanded_speed_mps] * len(actual)
        average = sum(actual) / len(actual)
        push = spec.push
        result = TrialResult(
            trial_id=spec.trial_id,
            configuration=self.config.name,
            seed=spec.seed,
            commanded_speed_mps=spec.commanded_speed_mps,
            average_speed_mps=average,
            velocity_rmse_mps=velocity_tracking_rmse(commanded, actual),
            completed=not fallen and self.data.time - trial_start_s >= spec.duration_s,
            survived=not fallen,
            fall_time_s=fall_time_s,
            push_impulse_ns=push.impulse_ns if push else None,
            push_force_n=push.force_n if push else None,
            push_duration_s=push.duration_s if push else None,
            push_body=push.body if push else None,
            push_point_m=push.point_m if push else None,
        )
        provenance: dict[str, object] = {
            **runtime_versions(),
            **self.config.asset_hashes(),
            "source_repository": self.config.source_repository,
            "source_revision": self.config.source_revision,
            "timestep_s": self.config.timestep_s,
            "policy_hz": self.config.policy_hz,
            "decimation": self.decimation,
            "settle_s": self.config.settle_s,
            "trial": asdict(spec),
        }
        return SimulationRun(result=result, samples=samples, provenance=provenance)
