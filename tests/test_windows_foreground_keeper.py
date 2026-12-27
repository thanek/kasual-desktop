"""Which window coming forward over an open overlay is sent back, and which is let through."""

from unittest.mock import MagicMock

import pytest

from infrastructure.windows.qt import foreground_keeper
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper

STEAM, NOTEPAD, MENU, HINTS = 0x10, 0x20, 0x30, 0x40


class Windows:
    def __init__(self):
        self.front = STEAM
        self.taken = []

    def current_window(self):
        return self.front

    def is_ours(self, hwnd):
        return hwnd in (MENU, HINTS)

    def take_foreground(self, hwnd):
        self.taken.append(hwnd)
        self.front = hwnd


@pytest.fixture
def windows(monkeypatch):
    fake = Windows()
    monkeypatch.setattr(foreground_keeper, "foreground", fake)
    return fake


@pytest.fixture
def menu():
    widget = MagicMock()
    widget.winId.return_value = MENU
    widget.isVisible.return_value = True
    return widget


@pytest.fixture
def keeper(windows, menu, qapp):
    keeper = ForegroundKeeper()
    keeper.take(menu)
    yield keeper
    keeper.pad_holder_changed(False)


def _comes_forward(keeper, windows, hwnd):
    windows.front = hwnd
    keeper._check()


def test_the_app_beneath_does_not_get_it_back(keeper, windows):
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == MENU


@pytest.mark.parametrize("other", [NOTEPAD, HINTS, 0])
def test_any_other_window_may_come_forward(keeper, windows, other):
    _comes_forward(keeper, windows, other)
    assert windows.front == other


def test_the_timer_does_the_checking(keeper, windows, qtbot):
    windows.front = STEAM
    qtbot.waitUntil(lambda: windows.front == MENU, timeout=1000)


def test_giving_the_pad_back_gives_the_foreground_back(keeper, windows, qtbot):
    keeper.pad_holder_changed(False)
    windows.front = STEAM
    qtbot.wait(100)
    assert windows.front == STEAM


def test_a_hidden_overlay_claims_nothing(keeper, windows, menu):
    menu.isVisible.return_value = False
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == STEAM


def test_an_app_that_insists_gets_it_in_the_end(keeper, windows):
    for _ in range(foreground_keeper._MAX_RETAKES + 1):
        _comes_forward(keeper, windows, STEAM)
    assert windows.front == STEAM


def test_an_overlay_opened_over_the_menu_is_kept_in_front_of_the_same_app(keeper, windows):
    dialog = MagicMock()
    dialog.winId.return_value = HINTS
    dialog.isVisible.return_value = True
    keeper.take(dialog)
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == HINTS


def test_the_app_beneath_is_known_when_the_overlay_is_already_in_front(windows, menu, qapp):
    keeper = ForegroundKeeper()
    keeper.other_window_in_front(STEAM)
    windows.front = MENU
    keeper.take(menu)
    _comes_forward(keeper, windows, STEAM)
    keeper.pad_holder_changed(False)
    assert windows.front == MENU


def test_a_window_someone_switches_to_is_not_mistaken_for_the_app_beneath(keeper, windows):
    keeper.other_window_in_front(NOTEPAD)
    _comes_forward(keeper, windows, NOTEPAD)
    assert windows.front == NOTEPAD
