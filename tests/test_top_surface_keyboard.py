"""A menu opened by a command takes the keyboard the way each windowing system hands it out."""

from unittest.mock import MagicMock, patch

import pytest

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.layer_shell import Keyboard
from infrastructure.linux.compositor import Compositor

_LAYER_SHELL_COMPOSITORS = [
    Compositor.KDE, Compositor.SWAY, Compositor.HYPRLAND, Compositor.COSMIC]


@pytest.fixture
def wayland():
    with patch.object(top_surface.QGuiApplication, "platformName", return_value="wayland"), \
         patch("infrastructure.linux.compositor.layer_shell_available",
               side_effect=lambda compositor: compositor is not Compositor.GNOME):
        yield


@pytest.mark.parametrize("compositor", _LAYER_SHELL_COMPOSITORS)
def test_a_layer_surface_holds_the_keyboard_exclusively_until_it_gives_it_up(wayland, compositor):
    widget = MagicMock()
    with patch("infrastructure.linux.wayland.layer_shell.set_keyboard") as set_keyboard:
        top_surface.take_keyboard(widget, compositor)
        set_keyboard.assert_called_with(widget, Keyboard.EXCLUSIVE)
        top_surface.give_up_keyboard(widget, compositor)
        set_keyboard.assert_called_with(widget, Keyboard.NONE)


def test_on_gnome_the_extension_focuses_the_surface_by_title(wayland):
    widget = MagicMock()
    widget.windowTitle.return_value = "Kasual Home"
    with patch("infrastructure.gnome.helper.activate_surface") as activate:
        top_surface.take_keyboard(widget, Compositor.GNOME)
    activate.assert_called_once_with("Kasual Home")


def test_without_wayland_the_window_is_activated():
    widget = MagicMock()
    with patch.object(top_surface.QGuiApplication, "platformName", return_value="offscreen"):
        top_surface.take_keyboard(widget)
    widget.activateWindow.assert_called_once_with()
