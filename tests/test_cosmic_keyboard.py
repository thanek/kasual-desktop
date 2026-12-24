from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Keyboard, Layer
from infrastructure.cosmic import keyboard
from infrastructure.cosmic.keyboard import (
    CosmicKeyboardRecovery, ceded_surface_keeps_the_keyboard, focus_and_drop_a_bufferless_surface,
)
from infrastructure.cosmic.wm import protocol
from infrastructure.linux.wayland import layer_shell, wire
from wayland_fake import FakeCompositor, pump

_GLOBALS = {
    keyboard.COMPOSITOR: 6,
    keyboard.LAYER_SHELL: keyboard.LAYER_SHELL_VERSION,
    protocol.OUTPUT: protocol.OUTPUT_VERSION,
}


@pytest.fixture
def quick_attempts(monkeypatch):
    monkeypatch.setattr(keyboard, "_INTERACTIVITY_COMMITTED_MS", 1)


@pytest.fixture
def focus_window():
    with patch.object(keyboard.QGuiApplication, "focusWindow", return_value=None) as focus:
        yield focus


class TestKeyboardRecovery:
    def test_leaves_the_compositor_alone_while_the_keyboard_is_ours(
            self, qapp, quick_attempts, focus_window):
        focus_window.return_value = MagicMock()
        refocus = MagicMock()
        recovery = CosmicKeyboardRecovery(refocus)
        recovery.start()
        assert pump(lambda: not recovery._timer.isActive())
        refocus.assert_not_called()

    def test_stops_asking_once_the_keyboard_is_back(
            self, qapp, quick_attempts, focus_window):
        def refocus():
            refocus.calls += 1
            focus_window.return_value = MagicMock()
        refocus.calls = 0
        recovery = CosmicKeyboardRecovery(refocus)
        recovery.start()
        assert pump(lambda: not recovery._timer.isActive())
        assert refocus.calls == 1

    def test_gives_up_after_a_few_attempts(self, qapp, quick_attempts, focus_window):
        refocus = MagicMock()
        recovery = CosmicKeyboardRecovery(refocus)
        recovery.start()
        assert pump(lambda: not recovery._timer.isActive())
        assert refocus.call_count == keyboard._ATTEMPTS

    def test_stopped_recovery_asks_nothing(self, qapp, quick_attempts, focus_window):
        refocus = MagicMock()
        recovery = CosmicKeyboardRecovery(refocus)
        recovery.start()
        recovery.stop()
        pump(lambda: False, timeout_s=0.05)
        refocus.assert_not_called()


class TestCededSurfaceKeepsTheKeyboard:
    @pytest.fixture
    def surface(self, qapp, monkeypatch):
        widget = QWidget()
        widget.winId()
        monkeypatch.setattr(layer_shell, "_ls_handle", lambda _widget: (MagicMock(), 1))
        layer_shell.make_layer_surface(widget, keyboard=Keyboard.EXCLUSIVE)
        return widget

    def test_a_surface_in_front_holds_the_keyboard_by_right(self, surface, focus_window):
        focus_window.return_value = surface.windowHandle()
        assert not ceded_surface_keeps_the_keyboard()

    def test_a_surface_that_gave_the_keyboard_up_should_not_have_it(
            self, surface, focus_window):
        layer_shell.set_keyboard(surface, Keyboard.NONE)
        focus_window.return_value = surface.windowHandle()
        assert ceded_surface_keeps_the_keyboard()

    def test_a_surface_without_the_keyboard_keeps_nothing(self, surface, focus_window):
        layer_shell.set_keyboard(surface, Keyboard.NONE)
        assert not ceded_surface_keeps_the_keyboard()


class TestFocusAndDropABufferlessSurface:
    @pytest.fixture
    def compositor(self, qapp, monkeypatch):
        fake = FakeCompositor(dict(_GLOBALS))
        fake.install(monkeypatch)
        yield fake
        fake.close()

    def test_commits_a_focusable_overlay_without_a_buffer_then_destroys_it(self, compositor):
        focus_and_drop_a_bufferless_surface()

        create, = compositor.requests_to(compositor.bound(keyboard.COMPOSITOR))
        surface = wire.Reader(create.payload).new_id()
        get_layer_surface, = compositor.requests_to(compositor.bound(keyboard.LAYER_SHELL))
        reader = wire.Reader(get_layer_surface.payload)
        layer_surface = reader.new_id()
        assert reader.object_id() == surface
        reader.object_id()
        assert reader.uint() == Layer.OVERLAY

        set_size, set_interactivity, destroy = compositor.requests_to(layer_surface)
        assert set_size.opcode == keyboard.LAYER_SURFACE_SET_SIZE
        assert set_interactivity.opcode == keyboard.LAYER_SURFACE_SET_KEYBOARD_INTERACTIVITY
        assert wire.Reader(set_interactivity.payload).uint() == Keyboard.ON_DEMAND
        assert destroy.opcode == keyboard.LAYER_SURFACE_DESTROY
        assert [request.opcode for request in compositor.requests_to(surface)] == [
            keyboard.SURFACE_COMMIT, keyboard.SURFACE_DESTROY]

    def test_a_compositor_without_layer_shell_is_survived(self, qapp, monkeypatch):
        fake = FakeCompositor({keyboard.COMPOSITOR: 6})
        fake.install(monkeypatch)
        focus_and_drop_a_bufferless_surface()
        fake.close()


def test_the_surface_lands_on_the_screen_kasual_desktop_uses():
    screen = MagicMock()
    screen.name.return_value = "HDMI-A-1"
    client = MagicMock()

    def bind_outputs(_interface, _version, handler):
        for output, name in ((11, "DP-1"), (12, "HDMI-A-1")):
            handler(output)(protocol.OUTPUT_EVENT_NAME, wire.Reader(wire.string(name)))

    client.bind_all.side_effect = bind_outputs
    with patch.object(keyboard, "target_screen", return_value=screen):
        assert keyboard._output_of_kasual_desktop(client) == 12
