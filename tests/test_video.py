import pytest

from duckbench.video import VideoSettings


def test_video_settings_require_even_dimensions() -> None:
    with pytest.raises(ValueError, match="even"):
        VideoSettings(width=641)


def test_video_settings_defaults_are_valid() -> None:
    assert VideoSettings().fps == 25
