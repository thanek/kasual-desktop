"""Tests for keeping the scale of Windows and the scale of Kasual Desktop apart."""

import os
import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows display scale")

from infrastructure.windows.catalog.app_manager import WindowsAppManager  # noqa: E402
from infrastructure.windows.display.scaling import (  # noqa: E402
    leave_the_scale_to_windows, scale_left_to_windows, set_the_scale_of_windows_aside,
)

OURS = {
    "QT_SCREEN_SCALE_FACTORS": "DELL U2717D=1.33", "KD_SCREEN_SCALE_FACTORS": "DELL U2717D=1.33",
    "QT_FONT_DPI": "96", "KD_FONT_DPI": "96",
}
SCALING = (*OURS, "QT_SCALE_FACTOR", "QT_ENABLE_HIGHDPI_SCALING")


@pytest.fixture(autouse=True)
def scaled_by_kasual_desktop():
    others = {name: value for name, value in os.environ.items() if name not in SCALING}
    with patch.dict(os.environ, {**others, **OURS}, clear=True):
        yield


def _scaling_in(environment):
    return {name: environment[name] for name in SCALING if name in environment}


def test_kasual_desktop_draws_at_an_unscaled_dpi():
    environment = {}
    set_the_scale_of_windows_aside(environment)
    assert environment == {"QT_FONT_DPI": "96", "KD_FONT_DPI": "96"}


def test_a_dpi_chosen_by_the_user_reaches_kasual_desktop_and_the_apps():
    environment = {"QT_FONT_DPI": "144"}
    set_the_scale_of_windows_aside(environment)
    leave_the_scale_to_windows(environment)
    assert environment == {"QT_FONT_DPI": "144"}


def test_a_foreign_app_is_scaled_by_windows():
    environment = WindowsAppManager()._build_env(r"C:\Games\game.exe", None)
    assert _scaling_in(environment) == {}


def test_an_app_of_kasual_desktop_keeps_its_scale():
    environment = WindowsAppManager()._build_env(sys.executable, None)
    assert _scaling_in(environment) == OURS


def test_what_the_shell_starts_does_not_inherit_the_scale():
    with scale_left_to_windows():
        assert _scaling_in(os.environ) == {}
    assert _scaling_in(os.environ) == OURS
