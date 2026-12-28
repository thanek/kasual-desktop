"""Tests for DeferredHide — the launch→cede/hide state machine.

The window-detection and arm/cancel/guard logic was previously untested inside
the Desktop God Object. The WindowManager and AppManager are mocked; QTimers
are created but never fire (no event loop) — methods are driven directly.
"""

from unittest.mock import MagicMock

from infrastructure.common.qt.desktop.app_windows import has_mapped_window
from infrastructure.common.qt.desktop.deferred_hide import DeferredHide
from domain.catalog.app import App
from domain.catalog.window import Window


def _make(app=None, running_pid=None):
    wm = MagicMock()
    am = MagicMock()
    am.running_pid.return_value = running_pid
    app = app or App(name="Foo", command="/usr/bin/foo", id="foo")
    on_cede = MagicMock()
    on_hide = MagicMock()
    dh = DeferredHide(wm, am, on_cede=on_cede, on_hide=on_hide)
    return dh, wm, am, on_cede, on_hide, app


def _win(pid=0, rc="", df="", fullscreen=False, id="w"):
    return Window(id=id, title="", pid=pid, resource_class=rc,
                  desktop_file=df, fullscreen=fullscreen)


class TestHasMappedWindow:
    def test_matches_by_pid_subtree(self, qapp):
        _, _, am, _, _, app = _make(running_pid=1000)
        am.process_tree.return_value = {1000, 1001}
        assert has_mapped_window(app, [_win(pid=1001)], am) is True

    def test_matches_by_resource_class(self, qapp):
        _, _, am, _, _, app = _make(app=App(name="Foo", command="/usr/bin/foo", id="foo"))
        assert has_mapped_window(app, [_win(pid=9, rc="foo")], am) is True

    def test_matches_by_desktop_file(self, qapp):
        _, _, am, _, _, app = _make(app=App(name="Foo", command="foo", id="foo"))
        assert has_mapped_window(app, [_win(pid=9, df="foo.desktop")], am) is True

    def test_no_match(self, qapp):
        _, _, am, _, _, app = _make(app=App(name="Foo", command="foo", id="foo"))
        assert has_mapped_window(app, [_win(pid=9, rc="bar", df="baz.desktop")], am) is False


class TestArmCancel:
    def test_arm_sets_armed_connects_and_refreshes(self, qapp):
        dh, wm, _, _, _, app = _make()
        dh.arm(app)
        assert dh.is_armed is True
        wm.on_windows_updated.assert_called_once()
        wm.refresh_now.assert_called()

    def test_cancel_clears(self, qapp):
        dh, _, _, _, _, app = _make()
        dh.arm(app)
        dh.cancel()
        assert dh.is_armed is False

    def test_cancel_when_idle_is_noop(self, qapp):
        dh, _, _, _, _, app = _make()
        dh.cancel()
        assert dh.is_armed is False

    def test_arm_rearms_cleanly(self, qapp):
        dh, _, _, _, _, app = _make()
        dh.arm(app)
        dh.arm(app)
        assert dh.is_armed is True


class TestCedeHideTrigger:
    def test_cedes_when_fullscreen_window_appears(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make()
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="foo", fullscreen=True)])
        on_cede.assert_called_once()
        on_hide.assert_not_called()
        assert dh.is_armed is False

    def test_cedes_to_an_ordinary_window(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make(
            app=App(name="Foo", command="foo", id="foo"))
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="foo")])
        on_cede.assert_called_once()
        on_hide.assert_not_called()
        assert dh.is_armed is False

    def test_hides_for_a_tile_that_minimizes_on_launch(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make(
            app=App(name="Foo", command="foo", id="foo", minimizes_on_launch=True))
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="foo")])
        on_hide.assert_called_once()
        on_cede.assert_not_called()

    def test_a_fullscreen_window_covers_the_desktop_whatever_the_tile_shows(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make(
            app=App(name="Foo", command="foo", id="foo", minimizes_on_launch=True))
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="foo", fullscreen=True)])
        on_cede.assert_called_once()
        on_hide.assert_not_called()

    def test_cedes_to_a_store_client_window(self, qapp):
        dh, _, am, on_cede, on_hide, app = _make(
            app=App(name="W3", command="steam", args=("steam://rungameid/292030",),
                    id="steam_292030"),
            running_pid=1)
        dh.arm(app)
        am.process_tree.return_value = {1, 2}
        dh._on_windows([_win(pid=2, rc="steam")])
        on_cede.assert_called_once()
        on_hide.assert_not_called()

    def test_activates_a_window_known_by_identity_from_outside_the_launch(self, qapp):
        dh, wm, am, _, _, app = _make(
            app=App(name="Foo", command="foo", id="foo", wm_class="foo-game"),
            running_pid=1)
        dh.arm(app)
        am.process_tree.return_value = {1}
        dh._on_windows([_win(pid=0, rc="foo-game", id="launcher")])
        wm.activate_windows_for_pids.assert_called_once_with({1})
        wm.activate_window.assert_called_once_with("launcher")

    def test_leaves_the_store_client_window_unactivated(self, qapp):
        dh, wm, am, _, _, app = _make(
            app=App(name="W3", command="steam", args=("steam://rungameid/292030",),
                    id="steam_292030"),
            running_pid=1)
        dh.arm(app)
        am.process_tree.return_value = {1, 2}
        dh._on_windows([_win(pid=2, rc="steam", id="steam-client")])
        wm.activate_window.assert_not_called()

    def test_defers_when_grace_configured(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make(
            app=App(name="Foo", command="foo", id="foo", launch_hide_grace_ms=500))
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="foo")])
        on_hide.assert_not_called()
        on_cede.assert_not_called()

    def test_no_action_while_window_absent(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make()
        dh.arm(app)
        dh._on_windows([_win(pid=1, rc="bar")])
        on_cede.assert_not_called()
        on_hide.assert_not_called()
        assert dh.is_armed is True

    def test_guard_cedes_without_a_window(self, qapp):
        dh, _, _, on_cede, on_hide, app = _make()
        dh.arm(app)
        dh._force()
        on_cede.assert_called_once()
        on_hide.assert_not_called()
        assert dh.is_armed is False


class TestSettling:
    def _armed(self, in_front=lambda: False):
        app = App(name="Foo", command="foo", id="foo")
        wm, am, on_cede = MagicMock(), MagicMock(), MagicMock()
        am.running_pid.return_value = None
        dh = DeferredHide(wm, am, on_cede=on_cede, on_hide=MagicMock(), settle_ms=700,
                          unattributed_window_in_front=in_front)
        dh.arm(app)
        return dh, on_cede

    def test_a_window_smaller_than_the_screen_is_given_time_to_grow(self, qapp):
        dh, on_cede = self._armed()
        dh._on_windows([_win(pid=1, rc="foo")])
        on_cede.assert_not_called()
        dh._on_windows([_win(pid=1, rc="foo", fullscreen=True)])
        on_cede.assert_called_once()

    def test_a_window_that_stays_small_is_revealed_once_settled(self, qapp):
        dh, on_cede = self._armed()
        dh._on_windows([_win(pid=1, rc="foo")])
        dh._window_settled()
        on_cede.assert_called_once()
        assert dh.is_armed is False

    def test_a_window_that_vanishes_does_not_settle(self, qapp):
        dh, on_cede = self._armed()
        dh._on_windows([_win(pid=1, rc="foo")])
        dh._on_windows([])
        assert not dh._settle.isActive()
        assert dh.is_armed is True

    def test_a_window_of_no_known_app_counts_once_in_front(self, qapp):
        in_front = MagicMock(return_value=False)
        dh, _ = self._armed(in_front)
        dh._on_windows([])
        assert not dh._settle.isActive()
        in_front.return_value = True
        dh._on_windows([])
        assert dh._settle.isActive()

    def test_cancel_stops_settling(self, qapp):
        dh, _ = self._armed()
        dh._on_windows([_win(pid=1, rc="foo")])
        dh.cancel()
        assert not dh._settle.isActive()
