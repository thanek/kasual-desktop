import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows toasts", allow_module_level=True)

from infrastructure.windows.notifications import popups as module
from infrastructure.windows.notifications.popups import WindowsNotificationPopups


class Toasts:
    def __init__(self, shown, in_line=0, stuck=False):
        self.shown, self.in_line, self.stuck = shown, in_line, stuck
        self.moved = 0

    def on_screen(self):
        return [self] if self.shown else []

    def move_first_to_action_center(self):
        self.moved += 1
        if self.stuck:
            return True
        self.shown -= 1
        if self.in_line:
            self.in_line -= 1
            self.shown += 1
        return True


@pytest.fixture(autouse=True)
def impatient(monkeypatch):
    monkeypatch.setattr(module, "_NEXT_IN_LINE_COMES_WITHIN_S", 0.02)
    monkeypatch.setattr(module, "_GIVE_UP_AFTER_S", 0.2)
    monkeypatch.setattr(module, "_CHECK_EVERY_S", 0.001)


def test_popups_on_screen_and_those_in_line_are_dismissed():
    toasts = Toasts(shown=2, in_line=3)
    WindowsNotificationPopups(toasts.on_screen).dismiss_until_none_is_left()
    assert (toasts.moved, toasts.shown) == (5, 0)


def test_nothing_happens_without_popups():
    toasts = Toasts(shown=0)
    WindowsNotificationPopups(toasts.on_screen).dismiss_until_none_is_left()
    assert toasts.moved == 0


def test_a_popup_that_will_not_leave_is_given_up_on():
    WindowsNotificationPopups(Toasts(shown=1, stuck=True).on_screen).dismiss_until_none_is_left()


def test_dismissing_does_not_hold_up_the_caller(qtbot):
    toasts = Toasts(shown=1)
    popups = WindowsNotificationPopups(toasts.on_screen)
    popups.dismiss_all()
    qtbot.waitUntil(lambda: toasts.shown == 0, timeout=2000)
    qtbot.waitUntil(lambda: not popups._dismissing.locked(), timeout=2000)
