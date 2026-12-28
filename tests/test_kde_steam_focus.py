import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="XWayland under KWin")

from infrastructure.kde.wm import steam_focus  # noqa: E402
from infrastructure.kde.wm.steam_focus import SteamFocusRecovery  # noqa: E402


class FakeFocus:
    def __init__(self):
        self.stuck = True
        self.asked = 0
        self.passed_on = 0

    def is_stuck_outside_the_interface(self):
        self.asked += 1
        return self.stuck

    def make_steam_pass_it_on(self):
        self.passed_on += 1


@pytest.fixture
def focus():
    return FakeFocus()


@pytest.fixture
def recovery(qapp, focus):
    recovery = SteamFocusRecovery(lambda: True, focus)
    recovery.start()
    yield recovery
    recovery.stop()


def _check(recovery, times):
    for _ in range(times):
        recovery.check()


def test_a_focus_that_stays_stuck_is_passed_on_once(recovery, focus):
    _check(recovery, 2)
    assert focus.passed_on == 1
    assert not recovery.is_watching()


def test_a_focus_seen_stuck_only_for_a_moment_is_left_alone(recovery, focus):
    recovery.check()
    focus.stuck = False
    recovery.check()
    focus.stuck = True
    recovery.check()
    assert focus.passed_on == 0


def test_a_healthy_steam_is_watched_only_for_a_while(recovery, focus):
    focus.stuck = False
    _check(recovery, steam_focus._CHECKS_PER_HANDOVER)
    assert focus.passed_on == 0
    assert not recovery.is_watching()


def test_the_next_handover_watches_again(recovery, focus):
    _check(recovery, 2)
    recovery.start()
    _check(recovery, 2)
    assert focus.passed_on == 2


def test_xwayland_is_not_asked_without_steam(qapp, focus):
    recovery = SteamFocusRecovery(lambda: False, focus)
    recovery.start()
    _check(recovery, 3)
    recovery.stop()
    assert focus.asked == 0


class FakeWindow:
    def __init__(self, window_id, wm_class=("steamwebhelper", "steam"), child_state=2):
        self.id = window_id
        self._wm_class = wm_class
        self._child_state = child_state

    def get_wm_class(self):
        return self._wm_class

    def query_tree(self):
        return _Reply(children=[FakeChild(self._child_state)])


class FakeChild:
    def __init__(self, map_state):
        self._map_state = map_state

    def get_attributes(self):
        return _Reply(map_state=self._map_state)


class _Reply:
    def __init__(self, **fields):
        self.__dict__.update(fields)


class FakeConnection:
    def __init__(self, focused, active=1, beneath_pointer=0):
        self._focused = focused
        self._active = active
        self._beneath_pointer = beneath_pointer

    def get_input_focus(self):
        return _Reply(focus=self._focused)

    def intern_atom(self, name):
        return name

    def screen(self):
        return _Reply(root=self)

    def get_full_property(self, _name, _kind):
        return _Reply(value=[self._active])

    def query_pointer(self):
        return _Reply(child=self._beneath_pointer)


@pytest.mark.parametrize("connection, stuck", [
    (FakeConnection(FakeWindow(1)), True),
    (FakeConnection(FakeWindow(1), beneath_pointer=FakeWindow(9)), True),
    (FakeConnection(FakeWindow(1), beneath_pointer=FakeWindow(1)), False),
    (FakeConnection(FakeWindow(2), active=1), False),
    (FakeConnection(FakeWindow(1, wm_class=("game.exe", "steam_app_620"))), False),
    (FakeConnection(FakeWindow(1, wm_class=None)), False),
    (FakeConnection(FakeWindow(1, child_state=0)), False),
    (FakeConnection(0), False),
])
def test_what_counts_as_stuck(connection, stuck):
    pytest.importorskip("Xlib")
    assert steam_focus._steam_holds_the_focus_outside_its_interface(connection) is stuck
