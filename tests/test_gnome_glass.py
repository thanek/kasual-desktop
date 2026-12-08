import json
import os
from unittest.mock import MagicMock, patch

from PyQt6.QtCore import QRect

from infrastructure.common.qt.ui.glass import Pane
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.gnome.qt import glass as gnome_glass


def _window_on(screen_name: str) -> MagicMock:
    window = MagicMock()
    window.windowTitle.return_value = "Kasual Home"
    window.screen.return_value.name.return_value = screen_name
    return window


def _panes_sent_for(window: MagicMock) -> list[dict[str, int]]:
    look = MagicMock(spec=Glass)
    with patch.object(gnome_glass, "asdict", return_value={}), \
         patch.object(gnome_glass, "set_glass") as set_glass:
        gnome_glass.GnomeBackdrop(look).frost(window, (Pane(QRect(10, 20, 300, 40), 12),))
    return json.loads(set_glass.call_args.args[1])["panes"]


def test_panes_reach_the_extension_in_the_compositors_pixels():
    scales = {"QT_SCREEN_SCALE_FACTORS": "HDMI-1=2", "KD_SCREEN_SCALE_FACTORS": "HDMI-1=2"}
    with patch.dict(os.environ, scales):
        panes = _panes_sent_for(_window_on("HDMI-1"))
    assert panes == [{"x": 20, "y": 40, "w": 600, "h": 80, "r": 24}]


def test_panes_on_an_unscaled_screen_go_as_they_are():
    with patch.dict(os.environ, {"QT_SCREEN_SCALE_FACTORS": "", "KD_SCREEN_SCALE_FACTORS": ""}):
        panes = _panes_sent_for(_window_on("DP-1"))
    assert panes == [{"x": 10, "y": 20, "w": 300, "h": 40, "r": 12}]
