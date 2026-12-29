import sys
import time
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import QTimer

if sys.platform == "win32":
    pytest.skip("behavioural harness is Linux-only", allow_module_level=True)

from tests.behavioral.harness import steam_controllers, steam_ui, timeouts
from tests.behavioral.harness.report import ScenarioAborted
from tests.behavioral.harness.screen_holder import wait_until_settled
from tests.behavioral.harness.steam_ui import Focus, SteamUI
from tests.behavioral.harness.window_source import EventLog

APP = 'steam_app_1'
QUIET_S = 0.1
SETTLES_S = 1.2
CATCH_UP_S = 0.4


def _game(*, focused: bool = True) -> dict:
    return {'id': 'w1', 'app_id': APP, 'title': 'Game', 'pid': 1, 'focused': focused,
            'fullscreen': True, 'covers_screen': True, 'minimized': False}


def _timed(windows: EventLog) -> float:
    started = time.monotonic()
    wait_until_settled(windows, APP)
    return time.monotonic() - started


@pytest.fixture
def windows(qapp, monkeypatch):
    monkeypatch.setattr(timeouts, 'GAME_QUIET', QUIET_S)
    monkeypatch.setattr(timeouts, 'GAME_SETTLES', SETTLES_S)
    log = EventLog()
    log.append('init', '', [_game()])
    return log


class TestWaitUntilSettled:
    def test_a_game_that_stays_put_is_settled_after_the_quiet_spell(self, windows):
        assert _timed(windows) < CATCH_UP_S + QUIET_S + 0.2

    def test_a_change_to_the_game_window_starts_the_quiet_spell_over(self, windows,
                                                                    monkeypatch):
        quiet_s = 0.3
        monkeypatch.setattr(timeouts, 'GAME_QUIET', quiet_s)
        QTimer.singleShot(550, lambda: windows.append('focus', 'w1', [_game(focused=False)]))
        QTimer.singleShot(650, lambda: windows.append('focus', 'w1', [_game()]))
        assert 0.65 + quiet_s <= _timed(windows) < SETTLES_S

    def test_other_windows_coming_and_going_do_not_unsettle_the_game(self, windows):
        other = {**_game(), 'id': 'w2', 'app_id': 'steam', 'focused': False}
        QTimer.singleShot(450, lambda: windows.append('map', 'w2', [_game(), other]))
        assert _timed(windows) < CATCH_UP_S + QUIET_S + 0.2

    def test_a_game_without_the_screen_is_waited_for_only_as_long_as_the_budget(self, qapp,
                                                                               monkeypatch):
        monkeypatch.setattr(timeouts, 'GAME_QUIET', QUIET_S)
        monkeypatch.setattr(timeouts, 'GAME_SETTLES', SETTLES_S)
        windows = EventLog()
        windows.append('init', '', [_game(focused=False)])
        assert SETTLES_S <= _timed(windows) < SETTLES_S + 0.3


class TestWaitUntilStack:
    @staticmethod
    def _focused(stack: list[dict]) -> bool:
        return any(w['focused'] for w in stack)

    def test_a_state_an_earlier_wait_already_read_past_is_still_seen(self, windows):
        windows.wait_for(lambda event: True, 0.1, 'the only event')
        windows.wait_until_stack(self._focused, 0.1, 'the game focused')

    def test_a_state_yet_to_come_is_waited_for(self, qapp):
        windows = EventLog()
        windows.append('init', '', [_game(focused=False)])
        QTimer.singleShot(600, lambda: windows.append('focus', 'w1', [_game()]))
        windows.wait_until_stack(self._focused, 1.0, 'the game focused')

    def test_a_state_that_has_passed_does_not_count(self, windows):
        windows.append('focus', '', [_game(focused=False)])
        with pytest.raises(TimeoutError):
            windows.wait_until_stack(self._focused, 0.1, 'the game focused')


class _ScriptedSteam(SteamUI):
    def __init__(self, focus_after_presses: list[str]) -> None:
        super().__init__()
        self._script = focus_after_presses
        self.presses = 0

    def press(self) -> None:
        self.presses += 1

    def focused(self) -> Focus:
        return Focus(self._script[min(self.presses, len(self._script) - 1)], '')


@pytest.fixture
def no_pumping(monkeypatch):
    monkeypatch.setattr(steam_ui, '_pump', lambda seconds: None)


class TestStepPastTheIntro:
    def test_presses_swallowed_by_the_intro_are_pressed_again(self, no_pumping):
        steam = _ScriptedSteam(['Library', 'Library', 'Library', 'Store'])
        steam.intro_ends_at = time.monotonic() + 5
        assert steam.step_past_the_intro(steam.press) == Focus('Store', '')
        assert steam.presses == 3

    def test_a_press_that_lands_at_once_is_pressed_once(self, no_pumping):
        steam = _ScriptedSteam(['Library', 'Store'])
        steam.intro_ends_at = time.monotonic() + 5
        steam.step_past_the_intro(steam.press)
        assert steam.presses == 1

    def test_a_focus_steam_sets_by_itself_does_not_count_as_a_landed_press(self, no_pumping):
        steam = _ScriptedSteam(['', 'Library', 'Library', 'Store'])
        steam.intro_ends_at = time.monotonic() + 5
        assert steam.step_past_the_intro(steam.press) == Focus('Store', '')
        assert steam.presses == 3

    def test_once_the_intro_is_over_a_press_that_moved_nothing_is_not_repeated(self,
                                                                              no_pumping):
        steam = _ScriptedSteam(['Library'])
        steam.intro_ends_at = time.monotonic() - 1
        assert steam.step_past_the_intro(steam.press) == Focus('Library', '')
        assert steam.presses == 1


class TestOpenGamePage:
    @pytest.fixture(autouse=True)
    def no_waiting(self, no_pumping, monkeypatch):
        monkeypatch.setattr(timeouts, 'STEAM_TAKES_A_PRESS', 0.0)
        monkeypatch.setattr(timeouts, 'STEAM_PAGE', 0.0)

    @staticmethod
    def _open(steam: _ScriptedSteam) -> None:
        steam_ui.open_game_page(steam, SimpleNamespace(confirm=steam.press), 'Portal')

    def test_a_press_that_opens_the_page_is_pressed_once(self):
        steam = _ScriptedSteam(['Portal', 'Play'])
        self._open(steam)
        assert steam.presses == 1

    def test_a_press_steam_lost_is_pressed_again_and_reported(self, capsys):
        steam = _ScriptedSteam(['Portal', 'Portal', 'Play'])
        self._open(steam)
        assert steam.presses == 2
        assert 'A pressed again in Steam' in capsys.readouterr().out

    def test_a_press_is_not_repeated_once_the_focus_left_the_tile(self):
        steam = _ScriptedSteam(['Portal', 'Install'])
        with pytest.raises(ScenarioAborted):
            self._open(steam)
        assert steam.presses == 1

    def test_a_steam_that_never_answers_is_given_up_on(self):
        steam = _ScriptedSteam(['Portal'])
        with pytest.raises(ScenarioAborted):
            self._open(steam)
        assert steam.presses == 1 + steam_ui.MAX_REPEATED_CONFIRMS


class _SteamHoldingFocus(_ScriptedSteam):
    def __init__(self, holds: bool) -> None:
        super().__init__([''])
        self._holds = holds

    def has_window_focus(self) -> bool:
        return self._holds

    def where(self) -> str:
        return ''


class _Presses:
    def __getattr__(self, _direction: str):
        return lambda: None


_SESSION = SimpleNamespace(pad=_Presses())


@pytest.fixture
def searched_for_the_focus(no_pumping, monkeypatch):
    searches = []
    monkeypatch.setattr(steam_ui, '_where_the_focus_is', lambda steam, session: '')
    monkeypatch.setattr(steam_ui, '_find_what_brings_the_focus_back',
                        lambda steam, session: searches.append(steam))
    return searches


@pytest.fixture
def asked_about_the_controllers(monkeypatch):
    sessions = []
    monkeypatch.setattr(steam_controllers, 'explain_a_pad_steam_ignores', sessions.append)
    return sessions


@pytest.mark.parametrize('press_the_pad', [
    lambda steam: steam_ui.expect_pad_moves_the_focus(steam, _SESSION),
    lambda steam: steam_ui.focus_game(steam, _SESSION, '10', 'Portal'),
])
class TestAnUnansweredPad:
    def test_a_steam_that_lost_the_focus_is_diagnosed(self, searched_for_the_focus,
                                                      asked_about_the_controllers,
                                                      press_the_pad):
        with pytest.raises(ScenarioAborted):
            press_the_pad(_SteamHoldingFocus(False))
        assert len(searched_for_the_focus) == 1
        assert asked_about_the_controllers == []

    def test_a_steam_that_still_has_it_is_asked_about_its_controllers(
            self, searched_for_the_focus, asked_about_the_controllers, press_the_pad):
        with pytest.raises(ScenarioAborted):
            press_the_pad(_SteamHoldingFocus(True))
        assert searched_for_the_focus == []
        assert asked_about_the_controllers == [_SESSION]
