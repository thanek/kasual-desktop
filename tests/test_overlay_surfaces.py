"""How overlays get above everything and take the keyboard, the way each windowing system allows."""

from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces
from infrastructure.gnome.qt.overlay_surfaces import GnomeOverlays
from infrastructure.linux.wayland.overlay_surfaces import LayerShellOverlays, OrdinaryOverlays
from infrastructure.windows.qt.overlay_surfaces import TopmostOverlays

_BINDINGS = "infrastructure.linux.wayland.layer_shell"
_HELPER = "infrastructure.gnome.helper"


@pytest.fixture
def widget():
    window = MagicMock()
    window.windowTitle.return_value = "Kasual Home"
    return window


def _promote(widget, surfaces, **role):
    with patch.object(top_surface, "_surfaces", surfaces), \
         patch.object(top_surface, "place_on_target_screen") as place:
        top_surface.promote_overlay_surface(widget, **role)
    place.assert_called_once_with(widget)


class TestKeyboard:
    def test_a_layer_surface_holds_it_exclusively_until_it_gives_it_up(self, widget):
        surfaces = LayerShellOverlays(stay_mapped=False)
        with patch(f"{_BINDINGS}.set_keyboard") as set_keyboard:
            surfaces.take_keyboard(widget)
            set_keyboard.assert_called_with(widget, Keyboard.EXCLUSIVE)
            surfaces.give_up_keyboard(widget)
            set_keyboard.assert_called_with(widget, Keyboard.NONE)

    def test_on_gnome_the_extension_focuses_the_surface_by_title(self, widget):
        with patch(f"{_HELPER}.activate_surface") as activate:
            GnomeOverlays().take_keyboard(widget)
        activate.assert_called_once_with("Kasual Home")

    @pytest.mark.parametrize("surfaces", [OverlaySurfaces(), OrdinaryOverlays()])
    def test_an_ordinary_window_is_activated(self, widget, surfaces):
        surfaces.take_keyboard(widget)
        widget.activateWindow.assert_called_once_with()

    def test_on_windows_it_takes_the_foreground(self, widget):
        keeper = MagicMock()
        TopmostOverlays(keeper, lambda: None).take_keyboard(widget)
        keeper.take.assert_called_once_with(widget)

    def test_only_on_windows_does_the_pad_follow_the_focus(self):
        assert TopmostOverlays(MagicMock(), lambda: None).pad_follows_focus
        for surfaces in (OverlaySurfaces(), OrdinaryOverlays(), LayerShellOverlays(stay_mapped=False),
                         GnomeOverlays()):
            assert not surfaces.pad_follows_focus


class TestLifting:
    def test_a_layer_surface_is_made_with_the_asked_role(self, widget):
        with patch(f"{_BINDINGS}.make_layer_surface") as make:
            _promote(widget, LayerShellOverlays(stay_mapped=False),
                     anchors=Anchor.TOP, keyboard=Keyboard.EXCLUSIVE)
        make.assert_called_once_with(widget, layer=Layer.OVERLAY, anchors=Anchor.TOP,
                                     exclusive_zone=-1, keyboard=Keyboard.EXCLUSIVE)

    def test_on_gnome_the_role_carries_the_keyboard_mode(self, widget):
        """Mutter focuses whatever it maps, and a game that loses the focus minimizes itself."""
        with patch(f"{_HELPER}.helper_present", return_value=True), \
             patch(f"{_HELPER}.set_surface_role") as role, \
             patch(f"{_HELPER}.show_overlay") as take_the_screen:
            _promote(widget, GnomeOverlays(), keyboard=Keyboard.NONE)
        role.assert_called_once_with("Kasual Home", Layer.OVERLAY, Anchor.ALL, Keyboard.NONE)
        take_the_screen.assert_not_called()

    def test_on_gnome_without_the_helper_there_is_nobody_to_tell(self, widget):
        with patch(f"{_HELPER}.helper_present", return_value=False), \
             patch(f"{_HELPER}.set_surface_role") as role:
            _promote(widget, GnomeOverlays())
        role.assert_not_called()

    def test_on_windows_it_stays_on_top(self, widget):
        _promote(widget, TopmostOverlays(MagicMock(), lambda: None))
        widget.setWindowFlag.assert_called_once_with(Qt.WindowType.WindowStaysOnTopHint, True)


class TestStayingAboveTheDesktopOnWindows:
    def test_an_overlay_is_owned_by_the_desktop(self, qapp):
        desktop, bar = QWidget(), QWidget()
        TopmostOverlays(MagicMock(), lambda: desktop).lift(
            bar, Layer.OVERLAY, Anchor.ALL, -1, Keyboard.NONE)
        assert bar.windowHandle().transientParent() is desktop.windowHandle()

    def test_an_overlay_lifted_before_the_desktop_exists_stands_alone(self, qapp):
        curtain = QWidget()
        TopmostOverlays(MagicMock(), lambda: None).lift(
            curtain, Layer.OVERLAY, Anchor.ALL, -1, Keyboard.NONE)
        assert curtain.windowFlags() & Qt.WindowType.WindowStaysOnTopHint

    @pytest.mark.parametrize("keyboard, waits", [(Keyboard.NONE, True), (Keyboard.EXCLUSIVE, False)])
    def test_a_surface_without_the_keyboard_does_not_take_the_foreground_when_shown(
            self, qapp, keyboard, waits):
        surface = QWidget()
        TopmostOverlays(MagicMock(), lambda: None).lift(
            surface, Layer.OVERLAY, Anchor.ALL, -1, keyboard)
        assert surface.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating) is waits


class TestClicksBesideTheCard:
    def _backdrop_alpha(self, mock_gamepad, surfaces, dim):
        from infrastructure.common.qt.overlays.base_overlay import BaseOverlay
        with patch.object(top_surface, "_surfaces", surfaces):
            overlay = BaseOverlay(mock_gamepad, lambda _: None, MagicMock(), dim=dim)
        overlay.resize(400, 300)
        return overlay.grab().toImage().pixelColor(390, 290).alpha()

    def test_on_windows_an_undimmed_overlay_keeps_them(self, mock_gamepad):
        surfaces = TopmostOverlays(MagicMock(), lambda: None)
        assert self._backdrop_alpha(mock_gamepad, surfaces, dim=False) == 1

    def test_elsewhere_the_backdrop_stays_clear(self, mock_gamepad):
        assert self._backdrop_alpha(mock_gamepad, OverlaySurfaces(), dim=False) == 0
