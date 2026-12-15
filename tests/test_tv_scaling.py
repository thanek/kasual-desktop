import os
from fractions import Fraction
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import QRect

from infrastructure.common.qt.ui.tv_scaling import (
    keep_the_interface_size_from, kasual_desktop_scale_is_stale, kasual_desktop_scale_on, scale_to_the_screens,
    scaled_by_the_user,
)

_A_THIRD = Fraction(1, 3)
_A_QUARTER = Fraction(1, 4)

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
    scale_to_the_screens(_app_with(("HDMI-1", 3840, 2160)), _A_THIRD, restart)
    restart.assert_called_once()
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "HDMI-1=2"


def test_a_full_hd_television_needs_no_restart():
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 1920, 1080)), _A_THIRD, restart)
    restart.assert_not_called()
    assert "QT_SCREEN_SCALE_FACTORS" not in os.environ


def test_already_scaled_screens_are_left_as_they_are():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 1920, 1080)), _A_THIRD, restart)
    restart.assert_not_called()


def test_a_television_switched_down_to_full_hd_drops_the_scale():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = os.environ["KD_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 960, 540)), _A_THIRD, restart)
    restart.assert_called_once()
    assert "QT_SCREEN_SCALE_FACTORS" not in os.environ


def test_the_restart_that_rescaled_does_not_rescale_again():
    os.environ["KD_RESTARTED_TO_RESCALE"] = "1"
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 3840, 2160)), _A_THIRD, restart)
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
    scale_to_the_screens(_app_with(("HDMI-1", 3840, 2160)), _A_THIRD, restart)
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
    assert kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1280, 720)), _A_THIRD)


def test_a_screen_kept_in_its_resolution_keeps_the_scale():
    _scaled_by_kasual_desktop("HDMI-1=2")
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1920, 1080)), _A_THIRD)


@pytest.mark.parametrize("width, height", [(1925, 1083), (1924, 1082)])
def test_rounding_of_a_fractional_scale_does_not_make_it_stale(width, height):
    _scaled_by_kasual_desktop("HDMI-1=1.33")
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", width, height)), _A_THIRD)


def test_scaling_chosen_by_the_user_never_goes_stale():
    os.environ["QT_SCREEN_SCALE_FACTORS"] = "HDMI-1=2"
    assert not kasual_desktop_scale_is_stale(_app_with(("HDMI-1", 1280, 720)), _A_THIRD)


def test_a_smaller_interface_draws_a_4k_television_at_one_and_a_half():
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 3840, 2160)), _A_QUARTER, restart)
    restart.assert_called_once()
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "HDMI-1=1.5"


def test_a_start_with_another_interface_size_replaces_the_inherited_scale():
    _scaled_by_kasual_desktop("HDMI-1=2")
    restart = MagicMock()
    scale_to_the_screens(_app_with(("HDMI-1", 1920, 1080)), _A_QUARTER, restart)
    restart.assert_called_once()
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "HDMI-1=1.5"


_A_FIFTH = Fraction(1, 5)


def test_a_scale_below_one_goes_through_the_factor_qt_does_not_raise_to_one():
    scale_to_the_screens(_app_with(("HDMI-1", 3840, 2160), ("DP-1", 2560, 1440)), _A_FIFTH, MagicMock())
    assert os.environ["QT_SCALE_FACTOR"] == "0.8"
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "HDMI-1=1.5;DP-1=1"
    assert kasual_desktop_scale_on(_screen("DP-1", 3200, 1800)) == 0.8
    assert kasual_desktop_scale_on(_screen("HDMI-1", 3200, 1800)) == 1.2


def _shrunk_to_a_fifth() -> MagicMock:
    scale_to_the_screens(_app_with(("DP-1", 2560, 1440)), _A_FIFTH, MagicMock())
    os.environ.pop("KD_RESTARTED_TO_RESCALE")
    return _app_with(("DP-1", 3200, 1800))


def test_a_shrunk_interface_is_not_mistaken_for_scaling_by_the_user_nor_stale():
    shrunk = _shrunk_to_a_fifth()
    assert not scaled_by_the_user()
    assert not kasual_desktop_scale_is_stale(shrunk, _A_FIFTH)


def test_going_back_from_a_shrunk_interface_enlarges_it_from_the_true_resolution():
    scale_to_the_screens(_shrunk_to_a_fifth(), _A_THIRD, MagicMock())
    assert os.environ["QT_SCREEN_SCALE_FACTORS"] == "DP-1=1.33"
    assert "QT_SCALE_FACTOR" not in os.environ


def test_a_screen_joining_a_shrunk_interface_is_shrunk_along_and_makes_it_stale():
    _shrunk_to_a_fifth()
    assert kasual_desktop_scale_on(_screen("HDMI-1", 4800, 2700)) == 0.8
    assert kasual_desktop_scale_is_stale(
        _app_with(("DP-1", 3200, 1800), ("HDMI-1", 4800, 2700)), _A_FIFTH)


def test_a_scale_factor_changed_by_the_user_wins_over_the_shrunk_one():
    _shrunk_to_a_fifth()
    os.environ["QT_SCALE_FACTOR"] = "2"
    assert scaled_by_the_user()


@pytest.mark.parametrize("width, height, scales", [
    (3840, 2160, "DP-1=2"), (2560, 1440, "DP-1=1.33"), (1920, 1080, None), (1280, 720, None)])
def test_a_foreign_app_is_scaled_to_the_screen_whatever_the_interface_size(width, height, scales):
    scale_to_the_screens(_app_with(("DP-1", width, height)), _A_FIFTH, MagicMock())
    shrink = kasual_desktop_scale_on(_screen("DP-1", width, height))
    env = dict(os.environ)
    keep_the_interface_size_from(env, _app_with(("DP-1", round(width / shrink), round(height / shrink))))
    assert "QT_SCALE_FACTOR" not in env
    assert env.get("QT_SCREEN_SCALE_FACTORS") == scales


def test_a_foreign_app_keeps_the_scaling_chosen_by_the_user():
    os.environ["QT_SCALE_FACTOR"] = "1.5"
    env = dict(os.environ)
    keep_the_interface_size_from(env, _app_with(("DP-1", 2560, 1440)))
    assert env == dict(os.environ)
