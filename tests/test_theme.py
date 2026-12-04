"""Tests for choosing the theme Kasual Desktop wears."""

from domain.appearance.theme import LIQUID_GLASS, SIMPLE, ThemeSelection


class FakePreference:
    def __init__(self, chosen=SIMPLE):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, theme):
        self.stored = theme


class FakeRelaunch:
    def __init__(self):
        self.relaunches = 0

    def relaunch_into_another_theme(self):
        self.relaunches += 1


def build(chosen=SIMPLE):
    preference, relaunch = FakePreference(chosen), FakeRelaunch()
    return ThemeSelection(preference, relaunch), preference, relaunch


def test_offers_every_theme_with_the_worn_one_marked():
    selection, _preference, _relaunch = build(LIQUID_GLASS)
    assert [(choice.value, choice.chosen) for choice in selection.choices()] == [
        (SIMPLE, False), (LIQUID_GLASS, True)]


def test_another_theme_is_remembered_and_worn_after_a_restart():
    selection, preference, relaunch = build()
    selection.choose(LIQUID_GLASS)
    assert (preference.stored, relaunch.relaunches) == (LIQUID_GLASS, 1)


def test_the_worn_theme_needs_no_restart():
    selection, _preference, relaunch = build()
    selection.choose(SIMPLE)
    assert relaunch.relaunches == 0


def test_returning_to_the_worn_theme_before_the_restart_needs_none():
    selection, preference, relaunch = build()
    selection.choose(LIQUID_GLASS)
    selection.choose(SIMPLE)
    assert (preference.stored, relaunch.relaunches) == (SIMPLE, 1)
