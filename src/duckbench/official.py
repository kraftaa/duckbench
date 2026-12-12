"""Pinned access to the official public Microduck simulator assets."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess


OFFICIAL_REPOSITORY = "https://huggingface.co/spaces/pollen-robotics/microduck-simulator"
OFFICIAL_REVISION = "a0d6bdcb515a73dbcae72ef6b5d281f18cf5da7d"


class AssetFetchError(RuntimeError):
    """Raised when the pinned upstream snapshot cannot be prepared."""


def fetch_official_assets(destination: str | Path) -> Path:
    """Fetch the exact public simulator revision used by DuckBench.

    Git LFS is required because the ONNX policies and meshes are LFS objects.
    Existing destinations are accepted only when they are Git repositories at
    the pinned revision.
    """

    destination = Path(destination).resolve()
    if destination.exists():
        revision = _git(destination, "rev-parse", "HEAD").strip()
        if revision != OFFICIAL_REVISION:
            raise AssetFetchError(
                f"existing asset checkout is {revision}, expected {OFFICIAL_REVISION}"
            )
        return destination

    if shutil.which("git") is None or shutil.which("git-lfs") is None:
        raise AssetFetchError("git and git-lfs are required to fetch official assets")

    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", str(destination)], check=True)
    _git(destination, "remote", "add", "origin", OFFICIAL_REPOSITORY)
    _git(destination, "fetch", "--depth", "1", "origin", OFFICIAL_REVISION)
    _git(destination, "checkout", "--detach", "FETCH_HEAD")
    _git(destination, "lfs", "pull")
    revision = _git(destination, "rev-parse", "HEAD").strip()
    if revision != OFFICIAL_REVISION:
        raise AssetFetchError(f"fetched {revision}, expected {OFFICIAL_REVISION}")
    return destination


def _git(cwd: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or exc.stdout.strip() or str(exc)
        raise AssetFetchError(detail) from exc
    return result.stdout
