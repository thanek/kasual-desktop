import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="XWayland")

from domain.catalog.window import Window  # noqa: E402
from infrastructure.linux.wm import steam_focus  # noqa: E402
from infrastructure.linux.wm.steam_focus import SteamFocusRecovery  # noqa: E402

STEAM = Window(id="s", title="Steam", resource_class="steam")
GAME = Window(id="g", title="Game", resource_class="steam_app_620")


class FakeFocus:
    def __init__(self):
        self.stuck = True
        self.asked = 0
        self.passed_on = 0
        self.given_back = 0

    def is_stuck_outside_the_interface(self):
        self.asked += 1
        return self.stuck

    def take_away(self):
        self.passed_on += 1

    def give_back_if_nobody_did(self):
        self.given_back += 1


@pytest.fixture
def focus():
    return FakeFocus()


@pytest.fixture
def recovery(qapp, focus):
    recovery = SteamFocusRecovery(lambda: [STEAM], focus)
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


def test_a_focus_taken_away_is_given_back_a_moment_later(recovery, focus, qtbot):
    _check(recovery, 2)
    assert focus.given_back == 0
    qtbot.waitUntil(lambda: focus.given_back == 1, timeout=1000)


def test_a_screen_taken_back_meanwhile_keeps_the_focus_from_steam(recovery, focus, qtbot):
    _check(recovery, 2)
    recovery.stop()
    qtbot.wait(steam_focus._COMPOSITOR_GIVES_IT_BACK_MS + 50)
    assert focus.given_back == 0


@pytest.mark.parametrize("windows", [[], [GAME]])
def test_xwayland_is_not_asked_without_steam(qapp, focus, windows):
    recovery = SteamFocusRecovery(lambda: windows, focus)
    recovery.start()
    _check(recovery, 3)
    recovery.stop()
    assert focus.asked == 0


class _Reply:
    def __init__(self, **fields):
        self.__dict__.update(fields)


class FakeWindow:
    def __init__(self, window_id, wm_class=("steamwebhelper", "steam"), child_state=2,
                 child_under_pointer=0):
        self.id = window_id
        self._wm_class = wm_class
        self._child = _Reply(get_attributes=lambda: _Reply(map_state=child_state))
        self._child_under_pointer = child_under_pointer

    def get_wm_class(self):
        return self._wm_class

    def query_tree(self):
        return _Reply(children=[self._child])

    def query_pointer(self):
        return _Reply(child=self._child_under_pointer)


class FakeConnection:
    def __init__(self, focused, active=1):
        self.focused = focused
        self._active = active

    def get_input_focus(self):
        return _Reply(focus=self.focused)

    def set_input_focus(self, target, _revert_to, _time):
        self.focused = target

    def create_resource_object(self, _kind, window_id):
        return FakeWindow(window_id)

    def sync(self):
        pass

    def intern_atom(self, name):
        return name

    def screen(self):
        return _Reply(root=self)

    def get_full_property(self, _name, _kind):
        return _Reply(value=[self._active])


@pytest.mark.parametrize("connection, stuck", [
    (FakeConnection(FakeWindow(1)), True),
    (FakeConnection(FakeWindow(1, child_under_pointer=FakeWindow(9))), False),
    (FakeConnection(FakeWindow(2), active=1), False),
    (FakeConnection(FakeWindow(1, wm_class=("game.exe", "steam_app_620"))), False),
    (FakeConnection(FakeWindow(1, wm_class=None)), False),
    (FakeConnection(FakeWindow(1, child_state=0)), False),
    (FakeConnection(0), False),
])
def test_what_counts_as_stuck(connection, stuck):
    pytest.importorskip("Xlib")
    assert steam_focus._steam_holds_the_focus_outside_its_interface(connection) is stuck


@pytest.fixture
def xwayland(monkeypatch):
    pytest.importorskip("Xlib")
    connection = FakeConnection(FakeWindow(1))
    monkeypatch.setattr(steam_focus, "_ask_xwayland",
                        lambda question, otherwise: question(connection))
    return connection


def test_the_focus_goes_back_to_the_window_it_was_taken_from(xwayland):
    focus = steam_focus.XWaylandSteamFocus()
    focus.take_away()
    assert xwayland.focused == 0
    focus.give_back_if_nobody_did()
    assert xwayland.focused.id == 1


def test_a_focus_the_compositor_gave_back_itself_is_left_alone(xwayland):
    focus = steam_focus.XWaylandSteamFocus()
    focus.take_away()
    given_by_the_compositor = xwayland.focused = FakeWindow(1)
    focus.give_back_if_nobody_did()
    assert xwayland.focused is given_by_the_compositor
