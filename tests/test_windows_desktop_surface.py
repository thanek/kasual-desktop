import sys
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from domain.catalog.app import App
from infrastructure.windows.qt.desktop_surface import (
    _DESKTOP_WIN_CLASSES, WindowsDesktopSurface, WindowsLaunchHide, TimedLaunchHide,
)


def _make_surface(widget=None, visible=False):
    surface = WindowsDesktopSurface(MagicMock())
    if widget is None:
        widget = MagicMock()
    # MagicMock.isVisible() returns a truthy Mock by default, which breaks
    # guards like ``if self.is_visible()``. Set an explicit bool return.
    if isinstance(widget, MagicMock):
        widget.isVisible.return_value = visible
    surface.install(widget)
    return surface


class TestInstall:
    def test_sets_frameless_and_topmost_hints(self, qapp):
        widget = QWidget()
        surface = WindowsDesktopSurface(MagicMock())
        surface.install(widget)
        assert widget.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert widget.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
        assert surface._widget is widget


class TestForeground:
    @pytest.mark.parametrize("come_forward", ["show_fullscreen", "activate"])
    def test_the_desktop_keeps_the_foreground_like_an_overlay(self, come_forward):
        keeper, widget = MagicMock(), MagicMock()
        surface = WindowsDesktopSurface(keeper)
        surface.install(widget)
        getattr(surface, come_forward)()
        keeper.take.assert_called_once_with(widget)


class TestIsVisible:
    def test_returns_false_when_no_widget(self):
        assert WindowsDesktopSurface(MagicMock()).is_visible() is False

    def test_delegates_to_widget(self, qapp):
        widget = QWidget()
        surface = WindowsDesktopSurface(MagicMock())
        surface.install(widget)
        assert surface.is_visible() is False
        widget.show()
        assert surface.is_visible() is True


class TestStopRestoreMonitor:
    @pytest.fixture(autouse=True)
    def _mock_qtimer(self, monkeypatch):
        from infrastructure.windows.qt import desktop_surface as mod
        monkeypatch.setattr(mod, "QTimer", lambda parent: MagicMock())


    def test_noop_when_no_timer(self, qapp):
        WindowsDesktopSurface(MagicMock())._stop_restore_monitor()


class TestCheckForeground:
    def test_desktop_class_triggers_reactivate(self, qapp):
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="Progman")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        cb.assert_called_once()

    def test_workerw_triggers_reactivate(self, qapp):
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="WorkerW")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        cb.assert_called_once()

    def test_tray_class_triggers_reactivate(self, qapp):
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="Shell_TrayWnd")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        cb.assert_called_once()

    def test_empty_class_when_no_hwnd_triggers_reactivate(self, qapp):
        """No foreground window (hwnd=0) → win_class="" → in _DESKTOP_WIN_CLASSES."""
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll:
            windll.user32.GetForegroundWindow.return_value = 0
            surface._check_foreground()
        cb.assert_called_once()

    def test_other_class_does_not_trigger(self, qapp):
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="NotDesktopClass")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        cb.assert_not_called()

    def test_stops_monitor_on_desktop_class(self, qapp):
        surface = _make_surface(visible=False)
        surface._on_reactivate = MagicMock()
        timer = MagicMock()
        surface._restore_timer = timer
        buf = MagicMock(value="Progman")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        timer.stop.assert_called_once()

    def test_keeps_watching_while_the_desktop_stays_down(self, qapp):
        surface = _make_surface(visible=False)
        surface._on_reactivate = MagicMock(return_value=False)
        surface._restore_timer = timer = MagicMock()
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll:
            windll.user32.GetForegroundWindow.return_value = 0
            surface._check_foreground()
        timer.stop.assert_not_called()

    def test_stops_monitor_when_already_visible(self, qapp):
        surface = _make_surface(visible=True)
        surface._on_reactivate = MagicMock()
        timer = MagicMock()
        surface._restore_timer = timer
        surface._check_foreground()
        timer.stop.assert_called_once()
        surface._on_reactivate.assert_not_called()

    def test_noop_when_no_callback(self, qapp):
        """Desktop class but no _on_reactivate set — must not raise."""
        surface = _make_surface(visible=False)
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="Progman")
        with patch("infrastructure.windows.qt.desktop_surface.ctypes.windll") as windll, \
             patch("infrastructure.windows.qt.desktop_surface.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()


class TestTimedLaunchHide:
    def test_is_armed_false_initially(self, qapp):
        assert TimedLaunchHide(on_hide=MagicMock()).is_armed is False

    def test_arm_sets_is_armed(self, qapp):
        tlh = TimedLaunchHide(on_hide=MagicMock())
        tlh.arm(0)
        assert tlh.is_armed is True

    def test_cancel_clears_is_armed(self, qapp):
        tlh = TimedLaunchHide(on_hide=MagicMock())
        tlh.arm(0)
        tlh.cancel()
        assert tlh.is_armed is False

    def test_cancel_noop_when_not_armed(self, qapp):
        TimedLaunchHide(on_hide=MagicMock()).cancel()


    def test_fire_calls_on_hide_and_clears_armed(self, qapp):
        on_hide = MagicMock()
        tlh = TimedLaunchHide(on_hide=on_hide)
        tlh.arm(0)
        tlh._fire()
        on_hide.assert_called_once()
        assert tlh.is_armed is False


class TestWindowsLaunchHide:
    def _armed_for(self, command, *args):
        mapped, delayed = MagicMock(), MagicMock()
        app = App(name="Foo", command=command, args=args, id="foo")
        WindowsLaunchHide(once_the_window_maps=mapped, after_a_delay=delayed).arm(app)
        return [watch.arm.called for watch in (mapped, delayed)]

    def test_a_steam_launch_waits_for_its_window(self):
        assert self._armed_for("steam") == [True, False]

    @pytest.mark.parametrize("command, url", [
        ("heroic", "heroic://launch?appName=Min&runner=gog"),
        ("epicgameslauncher", "com.epicgames.launcher://apps/ns%3Aitem%3AMin?action=launch"),
    ])
    def test_a_game_of_another_store_waits_for_its_window(self, command, url):
        assert self._armed_for(command, url) == [True, False]

    def test_any_other_app_gets_the_fixed_delay(self):
        assert self._armed_for("ms-settings:") == [False, True]


class TestHideForLaunch:
    def test_the_whole_desktop_view_withdraws_not_just_its_window(self, monkeypatch):
        from infrastructure.windows.qt import desktop_surface as mod
        timer = MagicMock()
        monkeypatch.setattr(mod, "QTimer", timer)
        surface, withdraw = _make_surface(), MagicMock()
        surface.hide_for_launch(withdraw)
        withdraw.assert_called_once_with()
        timer.singleShot.assert_called_once_with(1500, surface._start_restore_monitor)
