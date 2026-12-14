"""Reproducible MuJoCo video rendering for DuckBench comparisons."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import subprocess

from duckbench.config import LocomotionConfig
from duckbench.experiments import TrialSpec
from duckbench.microduck import MicroduckRunner, SimulationRun


class VideoRenderError(RuntimeError):
    """Raised when native rendering or video encoding fails."""


@dataclass(frozen=True)
class VideoSettings:
    width: int = 640
    height: int = 360
    fps: int = 25

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0 or self.fps <= 0:
            raise ValueError("video dimensions and fps must be positive")
        if self.width % 2 or self.height % 2:
            raise ValueError("video dimensions must be even for yuv420p")


class _RawVideoWriter:
    def __init__(self, path: Path, settings: VideoSettings) -> None:
        import imageio_ffmpeg

        self.path = path
        self.settings = settings
        path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-y",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{settings.width}x{settings.height}",
            "-r",
            str(settings.fps),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ]
        self.process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

    def write(self, frame) -> None:
        if self.process.stdin is None:
            raise VideoRenderError("video encoder stdin is unavailable")
        self.process.stdin.write(frame.tobytes())

    def close(self) -> None:
        if self.process.stdin is not None:
            self.process.stdin.close()
        stderr = self.process.stderr.read().decode("utf-8", errors="replace") if self.process.stderr else ""
        return_code = self.process.wait()
        if return_code:
            raise VideoRenderError(f"ffmpeg failed ({return_code}): {stderr[-2000:]}")


@lru_cache(maxsize=4)
def _font(size: int):
    from PIL import ImageFont

    candidates = (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _overlay(frame, *, label: str, elapsed_s: float, command_mps: float):
    from PIL import Image, ImageDraw

    image = Image.fromarray(frame)
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rectangle((0, 0, image.width, 58), fill=(8, 11, 15, 205))
    draw.text((18, 9), label, font=_font(24), fill=(255, 255, 255, 255))
    draw.text(
        (18, 37),
        f"command {command_mps:.2f} m/s   t={elapsed_s:.2f} s",
        font=_font(14),
        fill=(210, 219, 227, 255),
    )
    return image.convert("RGB")


def render_trial(
    config: LocomotionConfig,
    spec: TrialSpec,
    output: str | Path,
    *,
    label: str,
    settings: VideoSettings = VideoSettings(),
) -> SimulationRun:
    import mujoco

    runner = MicroduckRunner(config)
    renderer = mujoco.Renderer(runner.model, height=settings.height, width=settings.width)
    camera = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(camera)
    camera.type = mujoco.mjtCamera.mjCAMERA_FREE
    camera.lookat[:] = (0.55, 0.20, 0.10)
    camera.distance = 1.6
    camera.azimuth = 90
    camera.elevation = -24
    writer = _RawVideoWriter(Path(output), settings)
    next_frame_s = 0.0

    def capture(model, data, elapsed_s: float) -> None:
        nonlocal next_frame_s
        if elapsed_s + 1e-9 < next_frame_s:
            return
        renderer.update_scene(data, camera=camera)
        frame = renderer.render()
        writer.write(
            _overlay(
                frame,
                label=label,
                elapsed_s=elapsed_s,
                command_mps=spec.commanded_speed_mps,
            )
        )
        next_frame_s += 1 / settings.fps

    try:
        result = runner.run(spec, frame_callback=capture)
    finally:
        renderer.close()
        writer.close()
    return result


def combine_side_by_side(
    left: str | Path,
    right: str | Path,
    output: str | Path,
) -> None:
    import imageio_ffmpeg

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-y",
        "-i",
        str(left),
        "-i",
        str(right),
        "-filter_complex",
        "[0:v][1:v]hstack=inputs=2[v]",
        "-map",
        "[v]",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        raise VideoRenderError(completed.stderr[-2000:])


def extract_poster(video: str | Path, output: str | Path, *, at_s: float = 2.5) -> None:
    import imageio_ffmpeg

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-y",
        "-ss",
        str(at_s),
        "-i",
        str(video),
        "-frames:v",
        "1",
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        raise VideoRenderError(completed.stderr[-2000:])
