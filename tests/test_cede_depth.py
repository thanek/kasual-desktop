"""Tests for CedeDepthWatcher — how deep the ceded Desktop sits while an app runs.

The WindowManager and AppManager are mocked; the window list is fed in directly.
"""

from unittest.mock import MagicMock

from domain.catalog.app import App
from domain.catalog.window import Window
from infrastructure.common.qt.desktop.cede_depth import CedeDepthWatcher


def _make():
    wm = MagicMock()
    am = MagicMock()
    am.running_pid.return_value = None   # identity-matched windows, no pid subtree
    on_sink = MagicMock()
    app = App(name="Steam", command="steam", id="steam")
    return CedeDepthWatcher(wm, am, on_sink=on_sink, on_reveal=MagicMock()), wm, on_sink, app


def _make_revealing():
    am = MagicMock()
    am.running_pid.return_value = None
    on_reveal = MagicMock()
    app = App(name="Steam", command="steam", id="steam")
    return CedeDepthWatcher(MagicMock(), am, on_sink=MagicMock(), on_reveal=on_reveal), on_reveal, app


def _revealed(on_reveal):
    return [c.args[0] for c in on_reveal.call_args_list]


def _game(active=True):
    """Steam Big Picture / a game: covers the screen."""
    return Window(id="game", title="", pid=9, resource_class="steam",
                  active=active, fullscreen=True, covers_screen=True)


def _launcher():
    """The app's launcher or splash: an ordinary window, and it holds focus."""
    return Window(id="launcher", title="", pid=9, resource_class="steam",
                  active=True, fullscreen=False, covers_screen=False)


class TestArmCancel:
    def test_arm_subscribes(self):
        cd, wm, _, app = _make()
        cd.arm(app)
        assert cd.is_armed is True
        wm.on_windows_updated.assert_called_once()

    def test_cancel_unsubscribes(self):
        cd, wm, _, app = _make()
        unsub = MagicMock()
        wm.on_windows_updated.return_value = unsub
        cd.arm(app)
        cd.cancel()
        assert cd.is_armed is False
        unsub.assert_called_once()

    def test_cancel_is_idempotent(self):
        cd, _, on_sink, _ = _make()
        cd.cancel()
        on_sink.assert_not_called()

    def test_cancel_floats_a_sunk_desktop_back(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd.cancel()
        assert [c.args[0] for c in on_sink.call_args_list] == [True, False]


class TestDepth:
    def test_focused_covering_window_keeps_the_desktop_on_top(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_game()])
        on_sink.assert_not_called()

    def test_launcher_sinks_the_desktop(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_launcher()])
        on_sink.assert_called_once_with(True)

    def test_unfocused_covering_window_sinks_the_desktop(self):
        """Kingdom Come: the splash is no normal window, so it never reaches the
        list — it shows up only as Big Picture losing focus, which already drops
        the whole app under the ceded Desktop."""
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_game(active=False)])
        on_sink.assert_called_once_with(True)

    def test_game_taking_the_screen_floats_the_desktop_back(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd._on_windows([_game()])
        assert [c.args[0] for c in on_sink.call_args_list] == [True, False]

    def test_window_less_app_leaves_the_desktop_on_top(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([])
        on_sink.assert_not_called()

    def test_app_dropping_its_last_window_floats_the_desktop_back(self):
        """Revealed on TOP, the Desktop comes back without the DE's panels over it."""
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd._on_windows([])
        assert [c.args[0] for c in on_sink.call_args_list] == [True, False]

    def test_depth_is_only_reported_on_change(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd._on_windows([_launcher()])
        on_sink.assert_called_once_with(True)

    def test_another_apps_window_does_not_sink_the_desktop(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([
            _game(),
            Window(id="term", title="", pid=77, resource_class="konsole"),
        ])
        on_sink.assert_not_called()


class TestReveal:
    def test_a_launcher_reveals_the_desktop_around_it(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_launcher()])
        assert _revealed(on_reveal) == [True]

    def test_an_app_with_no_window_yet_reveals_the_desktop(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([])
        assert _revealed(on_reveal) == [True]

    def test_a_covering_game_keeps_the_desktop_covered(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_game()])
        on_reveal.assert_not_called()

    def test_an_unfocused_covering_window_still_covers_the_sunk_desktop(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_launcher(), _game(active=False)])
        on_reveal.assert_not_called()

    def test_the_game_taking_the_screen_covers_the_desktop_again(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd._on_windows([_game()])
        assert _revealed(on_reveal) == [True, False]

    def test_cancel_takes_the_reveal_back(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_launcher()])
        cd.cancel()
        assert _revealed(on_reveal) == [True, False]

    def test_cancel_of_a_covered_desktop_reports_nothing(self):
        cd, on_reveal, app = _make_revealing()
        cd.arm(app)
        cd._on_windows([_game()])
        cd.cancel()
        on_reveal.assert_not_called()


class TestStoreClient:
    def _steam_game(self):
        return App(name="W3", command="steam", args=("steam://rungameid/292030",),
                   id="steam_292030")

    def _steam_client_window(self, active=True):
        return Window(id="steam", title="Steam", pid=500, resource_class="steam",
                      active=active)

    def test_store_client_window_sinks_the_desktop(self):
        cd, _, on_sink, _ = _make()
        cd.arm(self._steam_game())
        cd._on_windows([self._steam_client_window()])
        on_sink.assert_called_once_with(True)

    def test_game_taking_the_screen_floats_the_desktop_over_the_client(self):
        cd, _, on_sink, _ = _make()
        cd.arm(self._steam_game())
        cd._on_windows([self._steam_client_window()])
        cd._on_windows([
            self._steam_client_window(active=False),
            Window(id="game", title="", pid=600, resource_class="steam_app_292030",
                   active=True, fullscreen=True, covers_screen=True),
        ])
        assert [c.args[0] for c in on_sink.call_args_list] == [True, False]


class TestFocusOnAnOrdinaryWindow:
    def test_a_focused_window_the_tile_does_not_know_sinks_the_desktop(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([Window(id="ff", title="", pid=77, resource_class="firefox",
                               active=True)])
        on_sink.assert_called_once_with(True)

    def test_an_unfocused_unknown_window_leaves_the_desktop_on_top(self):
        cd, _, on_sink, app = _make()
        cd.arm(app)
        cd._on_windows([Window(id="ff", title="", pid=77, resource_class="firefox")])
        on_sink.assert_not_called()

