"""Tests for ForegroundFocus: giving focus back to the app the Desktop surface kept it from."""

from dataclasses import dataclass, field

import pytest

from infrastructure.cosmic.wm import foreground_focus
from infrastructure.cosmic.wm.foreground_focus import ForegroundFocus
from infrastructure.cosmic.wm.toplevels import Toplevel


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(foreground_focus.time, "monotonic", clock)
    return clock


@dataclass
class Focus:
    activated: list[str] = field(default_factory=list)
    rechecks: list[None] = field(default_factory=list)
    kept_by_ceded_surface: bool = False

    def __post_init__(self):
        self.rule = ForegroundFocus(self.activated.append,
                                    lambda: self.rechecks.append(None),
                                    lambda: self.kept_by_ceded_surface)

    def screen_given_to_app(self):
        self.rule.screen_given_to_app()

    def screen_taken_back(self):
        self.rule.screen_taken_back()

    def keyboard_lent_to_menu(self):
        self.rule.keyboard_lent_to_menu()

    def keyboard_back_from_menu(self):
        self.rule.keyboard_back_from_menu()

    def apply(self, toplevels):
        self.rule.apply(toplevels)


@pytest.fixture
def focus(clock):
    return Focus()


def _browser(**state):
    return Toplevel(identifier="fb", app_id="kasual-file-browser", fullscreen=True, **state)


def _game(**state):
    return Toplevel(identifier="game", app_id="game", fullscreen=True, **state)


def _terminal(**state):
    return Toplevel(identifier="term", app_id="com.system76.CosmicTerm", **state)


def test_the_app_that_lost_focus_gets_it_back(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(activated=True), _terminal()])
    focus.apply([_browser(), _terminal()])
    assert focus.activated == ["fb"]


def test_the_only_fullscreen_window_gets_focus_it_was_never_seen_with(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(), _terminal()])
    assert focus.activated == ["fb"]


def test_without_a_last_focused_window_two_fullscreen_ones_are_ambiguous(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(), _game()])
    assert focus.activated == []


def test_the_last_focused_window_wins_over_another_fullscreen_one(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(activated=True), _game()])
    focus.apply([_browser(), _game()])
    assert focus.activated == ["fb"]


def test_focus_on_a_window_is_left_alone(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(), _terminal(activated=True)])
    assert focus.activated == []


def test_an_activated_window_gets_the_keyboard_the_ceded_surface_keeps(focus):
    focus.kept_by_ceded_surface = True
    focus.screen_given_to_app()
    focus.apply([_browser(), _terminal(activated=True)])
    assert focus.activated == ["term"]


def test_an_activated_window_is_left_alone_once_it_has_the_keyboard(focus, clock):
    focus.kept_by_ceded_surface = True
    focus.screen_given_to_app()
    focus.apply([_terminal(activated=True)])
    focus.kept_by_ceded_surface = False
    clock.now += foreground_focus._RETRY_S + 0.01
    focus.apply([_terminal(activated=True)])
    assert focus.activated == ["term"]


def test_a_menu_over_an_activated_window_keeps_the_keyboard(focus):
    focus.kept_by_ceded_surface = True
    focus.screen_given_to_app()
    focus.keyboard_lent_to_menu()
    focus.apply([_browser(activated=True)])
    assert focus.activated == []


def test_nothing_is_asked_before_the_screen_is_given_to_an_app(focus):
    focus.apply([_browser()])
    assert focus.activated == []


def test_a_minimized_app_is_not_brought_back(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(minimized=True)])
    assert focus.activated == []


def test_kasual_taking_the_screen_back_ends_it(focus):
    focus.screen_given_to_app()
    focus.screen_taken_back()
    focus.apply([_browser()])
    assert focus.activated == []


def test_asks_are_spaced_out(focus, clock):
    focus.screen_given_to_app()
    focus.apply([_browser()])
    focus.apply([_browser()])
    clock.now += foreground_focus._RETRY_S + 0.01
    focus.apply([_browser()])
    assert focus.activated == ["fb", "fb"]


def test_asking_stops_after_the_last_attempt(focus, clock):
    focus.screen_given_to_app()
    for _ in range(foreground_focus._ATTEMPTS + 2):
        focus.apply([_browser()])
        clock.now += foreground_focus._RETRY_S + 0.01
    assert len(focus.activated) == foreground_focus._ATTEMPTS


def test_focus_lost_after_the_handover_is_the_users_choice(focus, clock):
    focus.screen_given_to_app()
    clock.now += foreground_focus._HANDOVER_S + 0.01
    focus.apply([_browser()])
    assert focus.activated == []


def test_every_ask_schedules_another_look(focus):
    focus.screen_given_to_app()
    focus.apply([_browser()])
    assert len(focus.rechecks) == 2


def test_the_menu_keeps_the_keyboard_it_was_lent(focus):
    focus.screen_given_to_app()
    focus.apply([_browser(activated=True)])
    focus.keyboard_lent_to_menu()
    focus.apply([_browser()])
    assert focus.activated == []


def test_the_window_the_menu_covered_gets_the_keyboard_back(focus, clock):
    focus.screen_given_to_app()
    clock.now += foreground_focus._HANDOVER_S + 0.01
    focus.apply([_browser(), _terminal(activated=True)])
    focus.keyboard_lent_to_menu()
    focus.apply([_browser(), _terminal()])
    focus.keyboard_back_from_menu()
    focus.apply([_browser(), _terminal()])
    assert focus.activated == ["term"]


def test_a_closing_menu_that_had_no_keyboard_changes_nothing(focus):
    focus.keyboard_back_from_menu()
    focus.apply([_browser()])
    assert focus.activated == []


def test_kasual_desktop_taking_the_screen_back_from_the_menu_ends_the_loan(focus):
    focus.keyboard_lent_to_menu()
    focus.screen_taken_back()
    focus.keyboard_back_from_menu()
    focus.apply([_browser()])
    assert focus.activated == []
