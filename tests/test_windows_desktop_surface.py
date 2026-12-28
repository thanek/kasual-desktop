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
from domain.catalog.window import Window
from infrastructure.windows.qt import desktop_surface
from infrastructure.windows.qt.desktop_surface import (
    _DESKTOP_WIN_CLASSES, WindowsDesktopSurface, WindowsLaunchHide,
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll:
            windll.user32.GetForegroundWindow.return_value = 0
            surface._check_foreground()
        cb.assert_called_once()

    def test_other_class_does_not_trigger(self, qapp):
        surface = _make_surface(visible=False)
        cb = MagicMock()
        surface._on_reactivate = cb
        surface._restore_timer = MagicMock()
        buf = MagicMock(value="NotDesktopClass")
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()
        timer.stop.assert_called_once()

    def test_keeps_watching_while_the_desktop_stays_down(self, qapp):
        surface = _make_surface(visible=False)
        surface._on_reactivate = MagicMock(return_value=False)
        surface._restore_timer = timer = MagicMock()
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll:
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
        with patch("infrastructure.windows.wm.foreground.ctypes.windll") as windll, \
             patch("infrastructure.windows.wm.foreground.ctypes.create_unicode_buffer",
                   return_value=buf):
            windll.user32.GetForegroundWindow.return_value = 0x100
            surface._check_foreground()


class TestWindowsLaunchHide:
    def _armed_for(self, command, *args):
        store, other = MagicMock(), MagicMock()
        app = App(name="Foo", command=command, args=args, id="foo")
        WindowsLaunchHide(for_a_store=store, for_an_app=other).arm(app)
        return [watch.arm.called for watch in (store, other)]

    @pytest.mark.parametrize("command, url", [
        ("steam", "steam://rungameid/1"),
        ("heroic", "heroic://launch?appName=Min&runner=gog"),
        ("epicgameslauncher", "com.epicgames.launcher://apps/ns%3Aitem%3AMin?action=launch"),
    ])
    def test_a_store_launch(self, command, url):
        assert self._armed_for(command, url) == [True, False]

    @pytest.mark.parametrize("command", ["ms-settings:", "firefox"])
    def test_any_other_app(self, command):
        assert self._armed_for(command) == [False, True]

    def test_the_desktop_stays_until_the_app_covers_the_screen(self, qapp):
        wm, processes, reveal = MagicMock(), MagicMock(), MagicMock()
        processes.running_pid.return_value = None
        hide = WindowsLaunchHide.build(wm, processes, on_cede=reveal, on_hide=MagicMock())
        hide.arm(App(name="Foo", command="foo", id="foo"))
        windows_updated = wm.on_windows_updated.call_args.args[0]
        with patch.object(desktop_surface.foreground, "current_window", return_value=0):
            windows_updated([])
            reveal.assert_not_called()
            windows_updated([Window(id="1", title="Foo", pid=9, resource_class="foo", covers_screen=True)])
        reveal.assert_called_once_with()


class TestAnotherAppInFront:
    @pytest.mark.parametrize("window, ours, on_screen, window_class, expected", [
        (1, False, True, "ApplicationFrameWindow", True),
        (0, False, True, "ApplicationFrameWindow", False),
        (1, True, True, "Qt", False),
        (1, False, False, "MozillaWindowClass", False),
        (1, False, True, "Progman", False),
    ])
    def test_only_a_visible_window_of_another_app_counts(
            self, window, ours, on_screen, window_class, expected):
        with patch.multiple(desktop_surface.foreground, current_window=lambda: window,
                            is_ours=lambda _w: ours, is_on_screen=lambda _w: on_screen,
                            window_class=lambda _w: window_class):
            assert desktop_surface.another_app_in_front() is expected


class TestCeding:
    @pytest.fixture
    def surface(self, qapp):
        surface = WindowsDesktopSurface(MagicMock())
        surface._bottom = MagicMock()
        widget = QWidget()
        surface.install(widget)
        widget.show()
        yield surface
        widget.close()

    def test_the_ceded_desktop_stays_on_screen_beneath_the_app(self, surface):
        surface.drop_below()
        assert (surface.is_visible(), surface.is_on_screen(), surface.is_sunk()) == (False, True, True)
        surface._bottom.pin.assert_called_once_with(int(surface.widget.winId()))
        surface._keeper.leave.assert_called_once_with(surface.widget)

    def test_it_comes_back_over_the_app(self, surface):
        surface.drop_below()
        surface.show_fullscreen()
        assert (surface.is_visible(), surface.is_sunk()) == (True, False)
        surface._bottom.release.assert_called_once_with()

    def test_a_withdrawn_desktop_leaves_the_screen(self, surface):
        surface.drop_below()
        surface.hide()
        assert (surface.is_on_screen(), surface.is_sunk()) == (False, False)

    def test_a_hidden_desktop_does_not_show_up_by_ceding(self, surface):
        surface.hide()
        surface.drop_below()
        assert (surface.is_on_screen(), surface.is_sunk()) == (False, False)

    def test_it_returns_when_left_alone_in_front(self, surface):
        surface.on_reactivate(returned := MagicMock())
        surface.drop_below()
        surface._restore_timer = MagicMock()
        with patch.object(desktop_surface.foreground, "current_window",
                          return_value=int(surface.widget.winId())):
            surface._check_foreground()
        returned.assert_called_once_with()


class TestGiveWayToLaunch:
    def test_the_whole_desktop_view_gives_way_not_just_its_window(self, monkeypatch):
        from infrastructure.windows.qt import desktop_surface as mod
        timer = MagicMock()
        monkeypatch.setattr(mod, "QTimer", timer)
        surface, cede = _make_surface(), MagicMock()
        surface.give_way_to_launch(cede)
        cede.assert_called_once_with()
        timer.singleShot.assert_called_once_with(1500, surface._start_restore_monitor)
