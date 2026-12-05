"""Tests for choosing how round the corners of Kasual Desktop's chrome are."""

import pytest

from domain.appearance.roundness import Roundness, RoundnessSelection


class FakePreference:
    def __init__(self, chosen=Roundness.MAXIMAL):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, roundness):
        self.stored = roundness


class FakeRestart:
    def __init__(self):
        self.restarts = 0

    def restart(self):
        self.restarts += 1


class FakeUser:
    def __init__(self):
        self.questions = []

    def ask(self, question, on_agreed):
        self.questions.append(on_agreed)

    def agrees(self):
        self.questions.pop()()

    def declines(self):
        self.questions.pop()


def build(chosen=Roundness.MAXIMAL):
    preference, restart, user = FakePreference(chosen), FakeRestart(), FakeUser()
    return RoundnessSelection(preference, restart, user.ask), preference, restart, user


@pytest.mark.parametrize("roundness, scale", [
    (Roundness.OFF, 0.0), (Roundness.MINIMAL, 1 / 3), (Roundness.MEDIUM, 2 / 3),
    (Roundness.MAXIMAL, 1.0),
])
def test_the_levels_lie_evenly_between_square_and_the_themes_own(roundness, scale):
    assert roundness.scale == pytest.approx(scale)


def test_adjusting_stops_at_square_corners():
    assert Roundness.OFF.adjusted(-1) is Roundness.OFF


def test_adjusting_stops_at_the_themes_own_corners():
    assert Roundness.MAXIMAL.adjusted(+1) is Roundness.MAXIMAL


def test_adjusting_steps_one_level():
    assert Roundness.MEDIUM.adjusted(-1) is Roundness.MINIMAL


def test_every_level_is_named():
    assert [level.label for level in Roundness] == ["Off", "Minimal", "Medium", "Maximal"]


def test_choosing_remembers_the_level_without_asking_yet():
    selection, preference, _restart, user = build()
    assert selection.choose(Roundness.MEDIUM)
    assert (preference.stored, user.questions) == (Roundness.MEDIUM, [])


def test_choosing_the_same_level_changes_nothing():
    selection, _preference, _restart, _user = build()
    assert not selection.choose(Roundness.MAXIMAL)


def test_a_new_level_asks_before_restarting_once_settled():
    selection, _preference, restart, user = build()
    selection.choose(Roundness.OFF)
    selection.offer_restart()
    user.agrees()
    assert restart.restarts == 1


def test_declining_keeps_the_level_for_the_next_start():
    selection, preference, restart, user = build()
    selection.choose(Roundness.OFF)
    selection.offer_restart()
    user.declines()
    assert (preference.stored, restart.restarts) == (Roundness.OFF, 0)


def test_coming_back_to_the_worn_level_asks_nothing():
    selection, _preference, _restart, user = build()
    selection.choose(Roundness.MEDIUM)
    selection.choose(Roundness.MAXIMAL)
    selection.offer_restart()
    assert user.questions == []


def test_asks_only_once_for_one_change():
    selection, _preference, _restart, user = build()
    selection.choose(Roundness.OFF)
    selection.offer_restart()
    user.declines()
    selection.offer_restart()
    assert user.questions == []


def test_untouched_corners_ask_nothing():
    selection, _preference, _restart, user = build(Roundness.MINIMAL)
    selection.offer_restart()
    assert (selection.worn, user.questions) == (Roundness.MINIMAL, [])
