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


def build(chosen=Roundness.MAXIMAL):
    preference = FakePreference(chosen)
    return RoundnessSelection(preference), preference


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


def test_choosing_remembers_the_level_for_a_restart():
    selection, preference = build()
    assert selection.choose(Roundness.MEDIUM)
    assert (preference.stored, selection.worn) == (Roundness.MEDIUM, Roundness.MAXIMAL)
    assert selection.awaits_restart()


def test_choosing_the_same_level_changes_nothing():
    selection, _preference = build()
    assert not selection.choose(Roundness.MAXIMAL)
    assert not selection.awaits_restart()


def test_coming_back_to_the_worn_level_awaits_no_restart():
    selection, _preference = build()
    selection.choose(Roundness.MEDIUM)
    selection.choose(Roundness.MAXIMAL)
    assert not selection.awaits_restart()
