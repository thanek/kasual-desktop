import pytest
from PyQt6 import sip
from PyQt6.QtWidgets import QWidget

from infrastructure.windows.qt import foreground_keeper
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper

STEAM, NOTEPAD, MENU, HINTS = 0x10, 0x20, 0x30, 0x40


class Windows:
    def __init__(self):
        self.front = STEAM
        self.taken = []
        self.our_topmost = None
        self.moved_beneath = []
        self.closed = {0}

    def is_open(self, hwnd):
        return hwnd not in self.closed

    def put_beneath(self, hwnd, other):
        self.moved_beneath.append((hwnd, other))

    def current_window(self):
        return self.front

    def is_ours(self, hwnd):
        return hwnd in (MENU, HINTS)

    def our_topmost_window(self):
        return self.our_topmost

    def take_foreground(self, hwnd):
        self.taken.append(hwnd)
        self.front = hwnd


class Overlay(QWidget):
    def __init__(self, hwnd):
        super().__init__()
        self.hwnd = hwnd
        self.visible = True

    def winId(self):
        return self.hwnd

    def isVisible(self):
        return self.visible


class Guide:
    def __init__(self, held=False, in_use=False, pressed_over=0):
        self.held, self.in_use, self.pressed_over = held, in_use, pressed_over

    def window_guide_was_pressed_over(self):
        return self.pressed_over

    def guide_held(self):
        return self.held

    def guide_in_use(self):
        return self.held or self.in_use


@pytest.fixture
def windows(monkeypatch):
    fake = Windows()
    monkeypatch.setattr(foreground_keeper, "foreground", fake)
    return fake


@pytest.fixture
def menu(qapp):
    return Overlay(MENU)


@pytest.fixture
def keeper(windows, menu, qapp):
    keeper = ForegroundKeeper()
    keeper.take(menu)
    yield keeper
    keeper._let_go()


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
    menu.visible = False
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == STEAM


def test_an_app_that_insists_gets_it_in_the_end(keeper, windows):
    for _ in range(foreground_keeper._RETAKES_BEFORE_YIELDING_TO_AN_INSISTENT_APP + 1):
        _comes_forward(keeper, windows, STEAM)
    assert windows.front == STEAM


def test_it_is_taken_back_by_our_window_already_on_top(keeper, windows):
    windows.our_topmost = HINTS
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == HINTS


def test_takes_far_apart_are_not_insisting(keeper, windows, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(foreground_keeper.time, "monotonic", lambda: clock[0])
    for _ in range(3 * foreground_keeper._RETAKES_BEFORE_YIELDING_TO_AN_INSISTENT_APP):
        clock[0] += foreground_keeper._IN_A_ROW_S + 1
        _comes_forward(keeper, windows, STEAM)
        assert windows.front == MENU


def test_an_overlay_opened_over_the_menu_is_kept_in_front_of_the_same_app(keeper, windows):
    dialog = Overlay(HINTS)
    keeper.take(dialog)
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == HINTS


def test_a_deleted_overlay_leaves_the_foreground_to_the_one_under_it(keeper, windows):
    dialog = Overlay(HINTS)
    keeper.take(dialog)
    sip.delete(dialog)
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == MENU


def test_the_last_overlay_deleted_ends_the_keeping(keeper, windows, menu):
    sip.delete(menu)
    _comes_forward(keeper, windows, STEAM)
    assert windows.front == STEAM
    assert not keeper._timer.isActive()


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


@pytest.mark.parametrize("guide_in_use, front", [(True, MENU), (False, NOTEPAD)])
def test_no_window_comes_forward_on_the_guide_button(keeper, windows, guide_in_use, front):
    keeper.watch_guide(Guide(in_use=guide_in_use))
    _comes_forward(keeper, windows, NOTEPAD)
    assert windows.front == front


def test_our_own_windows_may_come_forward_on_the_guide_button(keeper, windows):
    keeper.watch_guide(Guide(held=True))
    _comes_forward(keeper, windows, HINTS)
    assert windows.front == HINTS


class TestClosingWithTheGuideButton:
    @pytest.fixture
    def guide(self, keeper, windows, menu):
        windows.front = NOTEPAD
        keeper.take(menu)
        guide = Guide(held=True)
        keeper.watch_guide(guide)
        keeper.pad_holder_changed(False)
        windows.front = NOTEPAD
        return guide

    def test_steam_does_not_cover_the_app_the_menu_was_open_over(self, keeper, windows, guide):
        guide.held, guide.in_use = False, True
        _comes_forward(keeper, windows, STEAM)
        assert windows.front == NOTEPAD

    def test_the_app_itself_is_left_in_front(self, keeper, windows, guide):
        windows.taken.clear()
        keeper._check()
        assert windows.taken == []

    def test_once_the_button_settles_any_window_may_come_forward(self, keeper, windows, guide):
        guide.held = False
        _comes_forward(keeper, windows, STEAM)
        assert windows.front == STEAM
        assert not keeper._timer.isActive()

    def test_opening_the_menu_again_keeps_it_for_the_menu(self, keeper, windows, menu, guide):
        keeper.take(menu)
        _comes_forward(keeper, windows, STEAM)
        assert windows.front == MENU


def test_an_app_launched_just_after_the_guide_button_may_come_forward(keeper, windows):
    keeper.watch_guide(Guide(in_use=True))
    keeper.pad_holder_changed(False)
    assert not keeper._timer.isActive()


def test_a_refused_window_is_not_taken_for_the_app_beneath_the_next_overlay(keeper, windows, menu):
    keeper.watch_guide(Guide(held=True))
    keeper.other_window_in_front(NOTEPAD)
    windows.front = MENU
    keeper.take(menu)
    assert keeper._app_beneath == STEAM


class TestSteamComingForwardOnTheGuidePressThatOpensTheMenu:
    @pytest.fixture
    def opening(self, windows, qapp):
        keeper = ForegroundKeeper()
        keeper.watch_guide(Guide(held=True, pressed_over=NOTEPAD))
        windows.front = NOTEPAD
        yield keeper
        keeper._let_go()

    def test_after_the_menu_it_goes_beneath_the_app(self, opening, windows, menu):
        opening.take(menu)
        opening.other_window_in_front(STEAM)
        assert windows.moved_beneath == [(STEAM, NOTEPAD)]

    def test_just_before_the_menu_it_goes_beneath_the_app(self, opening, windows, menu):
        windows.front = STEAM
        opening.other_window_in_front(STEAM)
        opening.take(menu)
        assert windows.moved_beneath == [(STEAM, NOTEPAD)]
        assert opening._app_beneath == NOTEPAD

    def test_the_app_itself_is_not_moved(self, opening, windows, menu):
        opening.take(menu)
        opening.other_window_in_front(NOTEPAD)
        assert windows.moved_beneath == []

    def test_a_window_that_replaced_the_app_is_the_app_beneath(self, opening, windows, menu):
        windows.closed.add(NOTEPAD)
        windows.front = STEAM
        opening.take(menu)
        assert windows.moved_beneath == []
        assert opening._app_beneath == STEAM


def test_a_window_in_front_without_the_guide_button_is_the_app_beneath(windows, menu, qapp):
    keeper = ForegroundKeeper()
    keeper.watch_guide(Guide(pressed_over=NOTEPAD))
    keeper.take(menu)
    assert windows.moved_beneath == []
    assert keeper._app_beneath == STEAM
    keeper._let_go()
