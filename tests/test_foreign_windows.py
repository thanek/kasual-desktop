"""ForeignWindows: the desktop environment's own windows, out of sight while an app owns the screen."""

from unittest.mock import MagicMock

from domain.catalog.window import Window
from domain.catalog.window_rules import ProcessTree
from domain.lifecycle.foreign_windows import ForeignWindows

_KASUAL_APP_PID = 500
_CHILD_OF_KASUAL_APP = 501


def _window(window_id, pid=100, in_sight=True):
    return Window(id=window_id, title="", pid=pid, in_sight=in_sight)


def _make(windows, launched_pids=()):
    wm = MagicMock()
    wm.cached_windows.return_value = list(windows)
    am = MagicMock()
    am.all_running_pids.return_value = list(launched_pids)
    parents = {_CHILD_OF_KASUAL_APP: _KASUAL_APP_PID}
    return ForeignWindows(wm, am, ProcessTree(parent_of=parents.get)), wm


def _nothing_kept(_window):
    return False


def _put_away(wm):
    return [c.args[0] for c in wm.put_away_window.call_args_list]


def _brought_back(wm):
    return [c.args[0] for c in wm.bring_back_window.call_args_list]


class TestPuttingAway:
    def test_puts_away_every_window_in_sight(self):
        foreign, wm = _make([_window("a"), _window("b")])
        foreign.put_away_all_but(_nothing_kept)
        assert _put_away(wm) == ["a", "b"]

    def test_leaves_the_kept_windows(self):
        foreign, wm = _make([_window("app"), _window("other")])
        foreign.put_away_all_but(lambda w: w.id == "app")
        assert _put_away(wm) == ["other"]

    def test_leaves_windows_already_out_of_sight(self):
        foreign, wm = _make([_window("minimized", in_sight=False)])
        foreign.put_away_all_but(_nothing_kept)
        assert _put_away(wm) == []

    def test_leaves_the_windows_of_apps_kasual_launched(self):
        foreign, wm = _make(
            [_window("launched", pid=_CHILD_OF_KASUAL_APP), _window("foreign")],
            launched_pids=[_KASUAL_APP_PID])
        foreign.put_away_all_but(_nothing_kept)
        assert _put_away(wm) == ["foreign"]

    def test_puts_each_window_away_once(self):
        foreign, wm = _make([_window("a")])
        foreign.put_away_all_but(_nothing_kept)
        foreign.put_away_all_but(_nothing_kept)
        assert _put_away(wm) == ["a"]


class TestBringingBack:
    def test_brings_back_what_it_put_away(self):
        foreign, wm = _make([_window("a"), _window("b")])
        foreign.put_away_all_but(_nothing_kept)
        foreign.bring_back()
        assert _brought_back(wm) == ["a", "b"]

    def test_skips_windows_closed_meanwhile(self):
        foreign, wm = _make([_window("a"), _window("b")])
        foreign.put_away_all_but(_nothing_kept)
        wm.cached_windows.return_value = [_window("b")]
        foreign.bring_back()
        assert _brought_back(wm) == ["b"]

    def test_brings_back_only_once(self):
        foreign, wm = _make([_window("a")])
        foreign.put_away_all_but(_nothing_kept)
        foreign.bring_back()
        foreign.bring_back()
        assert _brought_back(wm) == ["a"]

    def test_never_touches_windows_the_user_had_minimized(self):
        foreign, wm = _make([_window("minimized", in_sight=False)])
        foreign.put_away_all_but(_nothing_kept)
        foreign.bring_back()
        assert _brought_back(wm) == []
