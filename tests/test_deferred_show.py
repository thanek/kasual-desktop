"""Tests for DeferredShow — the app-windows-gone → show-Desktop state machine.

The KWinWindowManager and AppManager are mocked; QTimers are created but never
fire (no event loop) — the confirm step is asserted on timer state and driven
directly.
"""

from unittest.mock import MagicMock

import pytest

from infrastructure.linux.qt.desktop.deferred_show import DeferredShow
from domain.catalog.app import App
from domain.catalog.window import Window


def _make():
    wm = MagicMock()
    wm.cached_windows.return_value = []
    am = MagicMock()
    am.running_pid.return_value = None
    app = App(name="Foo", command="/usr/bin/foo", id="foo")
    on_show = MagicMock()
    return DeferredShow(wm, am, on_show=on_show), wm, am, on_show, app


def _win(rc="foo"):
    return Window(id="w", title="", pid=9, resource_class=rc, desktop_file="")


class TestArmCancel:
    def test_arm_subscribes(self, qapp):
        ds, wm, _, _, app = _make()
        ds.arm(app)
        assert ds.is_armed is True
        wm.on_windows_updated.assert_called_once()

    def test_cancel_unsubscribes_without_showing(self, qapp):
        ds, wm, _, on_show, app = _make()
        unsub = MagicMock()
        wm.on_windows_updated.return_value = unsub
        ds.arm(app)
        ds.cancel()
        assert ds.is_armed is False
        unsub.assert_called_once()
        on_show.assert_not_called()

    def test_cancel_is_idempotent(self, qapp):
        ds, _, _, _, _ = _make()
        ds.cancel()
        assert ds.is_armed is False


class TestRearmOverAMappedWindow:
    def test_a_window_already_up_counts_as_seen(self, qapp):
        ds, wm, _, _, app = _make()
        wm.cached_windows.return_value = [_win()]
        ds.arm(app)
        assert ds.has_seen_window is True

    def test_the_window_closing_after_a_rearm_shows_the_desktop(self, qapp):
        ds, wm, _, _, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        wm.cached_windows.return_value = [_win()]
        ds.arm(app)
        ds._on_windows([])
        assert ds._confirm.isActive() is True


class TestConfirm:
    def test_empty_list_before_any_window_does_not_confirm(self, qapp):
        """A launch that has not drawn yet is window-less too."""
        ds, _, _, _, app = _make()
        ds.arm(app)
        ds._on_windows([])
        assert ds._confirm.isActive() is False

    def test_window_gone_starts_confirm(self, qapp):
        ds, _, _, _, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        ds._on_windows([])
        assert ds._confirm.isActive() is True
        assert ds._poll.isActive() is True

    def test_returning_window_aborts_confirm(self, qapp):
        ds, _, _, on_show, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        ds._on_windows([])
        ds._on_windows([_win()])
        assert ds._confirm.isActive() is False
        assert ds._poll.isActive() is False
        on_show.assert_not_called()

    def test_other_apps_window_does_not_count(self, qapp):
        ds, _, _, _, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        ds._on_windows([_win(rc="bar")])
        assert ds._confirm.isActive() is True

    def test_confirm_elapsed_shows_and_disarms(self, qapp):
        ds, wm, _, on_show, app = _make()
        unsub = MagicMock()
        wm.on_windows_updated.return_value = unsub
        ds.arm(app)
        ds._on_windows([_win()])
        ds._on_windows([])
        ds._show_now()
        on_show.assert_called_once()
        assert ds.is_armed is False
        unsub.assert_called_once()

    def test_updates_after_disarm_are_ignored(self, qapp):
        ds, _, _, on_show, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        ds.cancel()
        ds._on_windows([])
        assert ds._confirm.isActive() is False
        on_show.assert_not_called()


class TestHandover:
    @pytest.fixture(autouse=True)
    def launch_tree(self, monkeypatch):
        from infrastructure.linux.qt.desktop import app_windows
        monkeypatch.setattr(app_windows, "expand_pid_tree", lambda _pids: {4242})

    def _launch_running_with_windows_from(self, pid_of_window, qapp):
        ds, wm, am, on_show, app = _make()
        am.running_pid.return_value = 4242
        ds.arm(app)
        ds._on_windows([Window(id="w", title="", pid=pid_of_window, resource_class="foo",
                               desktop_file="")])
        ds._on_windows([])
        ds._confirm.timeout.emit()
        return ds, on_show

    def test_a_launcher_window_from_outside_the_launch_waits_for_the_next_window(self, qapp):
        ds, on_show = self._launch_running_with_windows_from(9, qapp)
        on_show.assert_not_called()
        assert ds._handover.isActive() is True

    def test_the_window_it_hands_over_to_keeps_the_desktop_down(self, qapp):
        ds, on_show = self._launch_running_with_windows_from(9, qapp)
        ds._on_windows([_win()])
        assert ds._handover.isActive() is False
        on_show.assert_not_called()

    def test_no_window_by_the_end_of_the_handover_shows_the_desktop(self, qapp):
        ds, on_show = self._launch_running_with_windows_from(9, qapp)
        ds._handover.timeout.emit()
        on_show.assert_called_once()

    def test_windows_of_the_launch_itself_show_the_desktop_at_once(self, qapp, monkeypatch):
        from infrastructure.linux.qt.desktop import app_windows
        monkeypatch.setattr(app_windows, "expand_pid_tree", lambda _pids: {4242, 9})
        _ds, on_show = self._launch_running_with_windows_from(9, qapp)
        on_show.assert_called_once()

    def test_a_launch_that_ended_shows_the_desktop_at_once(self, qapp):
        ds, wm, am, on_show, app = _make()
        ds.arm(app)
        ds._on_windows([_win()])
        ds._on_windows([])
        ds._confirm.timeout.emit()
        on_show.assert_called_once()


class TestSteamGameStartingTheClient:
    """The tile's `steam steam://rungameid/…` found Steam off, so the process it
    tracks is the Steam client itself, alive long after the game."""

    @pytest.fixture(autouse=True)
    def client_tree(self, monkeypatch):
        from infrastructure.linux.qt.desktop import app_windows
        monkeypatch.setattr(app_windows, "expand_pid_tree", lambda _pids: {4242})

    def _armed(self):
        ds, wm, am, on_show, app = _make()
        am.running_pid.return_value = 4242
        game = App(name="Fable", command="steam", id="steam_288470",
                   args=("steam://rungameid/288470",))
        ds.arm(game)
        return ds, on_show

    def _client_window(self):
        return Window(id="c", title="Steam", pid=4242, resource_class="steam", desktop_file="")

    def _game_window(self):
        return Window(id="g", title="Fable", pid=5000, resource_class="steam_app_288470",
                      desktop_file="", fullscreen=True)

    def test_the_client_window_is_not_the_game(self, qapp):
        ds, _ = self._armed()
        ds._on_windows([self._client_window()])
        assert ds.has_seen_window is False

    def test_the_game_leaving_the_client_behind_shows_the_desktop(self, qapp):
        ds, on_show = self._armed()
        ds._on_windows([self._client_window(), self._game_window()])
        ds._on_windows([self._client_window()])
        ds._confirm.timeout.emit()
        on_show.assert_called_once()
