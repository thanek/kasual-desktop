import os
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import QRect

from infrastructure.common.qt.ui.tv_scaling import (
    kasual_desktop_scale_is_stale, kasual_desktop_scale_on, scale_like_a_full_hd_tv,
)

_KD_ENV = ("QT_SCREEN_SCALE_FACTORS", "KD_SCREEN_SCALE_FACTORS", "KD_RESTARTED_TO_RESCALE",
           "QT_SCALE_FACTOR", "QT_ENABLE_HIGHDPI_SCALING")


@pytest.fixture(autouse=True)
def clean_env():
    saved = {name: os.environ.pop(name) for name in _KD_ENV if name in os.environ}
    with patch.dict(os.environ):
        yield
    os.environ.update(saved)


def _app_with(*screens: tuple[str, int, int]) -> MagicMock:
    app = MagicMock()
    app.screens.return_value = [_screen(*screen) for screen in screens]
    return app


def _screen(name: str, width: int, height: int) -> MagicMock:
    screen = MagicMock()
    screen.name.return_value = name
    screen.geometry.return_value = QRect(0, 0, width, height)
    return screen


def test_a_4k_television_restarts_kasual_desktop_at_twice_the_size():
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 3840, 2160)), restart)
    restart.assert_called_once()
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "HDMI-1=2"


def test_a_full_hd_television_needs_no_restart():
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 1920, 1080)), restart)
    restart.assert_not_called()
    assert "QT_SCREEN_SCALE_FACTORS" not in os.environ


def test_already_scaled_screens_are_left_as_they_are():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 1920, 1080)), restart)
    restart.assert_not_called()


def test_a_television_switched_down_to_full_hd_drops_the_scale():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 960, 540)), restart)
    restart.assert_called_once()
    assert "QT_SCREEN_SCALE_FACTORS" not in os.environ


def test_the_restart_that_rescaled_does_not_rescale_again():
    os.environ["KD_RESTARTED_TO_RESCALE"] = "1"
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 3840, 2160)), restart)
    restart.assert_not_called()
    assert "KD_RESTARTED_TO_RESCALE" not in os.environ


@pytest.mark.parametrize("name, value", [
    ("QT_SCREEN_SCALE_FACTORS", "HDMI-1=1.5"),
    ("QT_SCALE_FACTOR", "1.5"),
    ("QT_ENABLE_HIGHDPI_SCALING", "0"),
])
def test_scaling_chosen_by_the_user_wins(name, value):
    os.environ[name] = value
    restart = MagicMock()
    scale_like_a_full_hd_tv(_app_with(("HDMI-1", 3840, 2160)), restart)
    restart.assert_not_called()


def test_the_scale_on_a_screen_is_the_one_kasual_desktop_asked_for():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2;DP-1=1.25"
    assert kasual_desktop_scale_on(_screen("DP-1", 2048, 1152)) == 1.25


def test_a_screen_kasual_desktop_did_not_scale_stays_unscaled():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    assert kasual_desktop_scale_on(_screen("DP-1", 1920, 1080)) == 1.0


def test_scaling_by_the_user_is_none_of_kasual_desktops_business():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    assert kasual_desktop_scale_on(_screen("HDMI-1", 1920, 1080)) == 1.0


def _scaled_by_kasual_desktop(value: str) -> None:
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = value


def test_a_4k_television_switched_down_to_1440p_makes_the_scale_stale():
    _scaled_by_kasual_desktop("HDMI-1=2")
    assert kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1280, 720)))


def test_a_screen_kept_in_its_resolution_keeps_the_scale():
    _scaled_by_kasual_desktop("HDMI-1=2")
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1920, 1080)))


@pytest.mark.parametrize("width, height", [(1925, 1083), (1924, 1082)])
def test_rounding_of_a_fractional_scale_does_not_make_it_stale(width, height):
    _scaled_by_kasual_desktop("HDMI-1=1.33")
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", width, height)))


def test_scaling_chosen_by_the_user_never_goes_stale():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1280, 720)))
