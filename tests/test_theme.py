"""Tests for choosing the theme Kasual Desktop wears."""

from domain.appearance.theme import LIQUID_GLASS, SIMPLE, SYSTEM, ThemeSelection


class FakePreference:
    def __init__(self, chosen=SIMPLE):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, theme):
        self.stored = theme


def build(chosen=SIMPLE):
    preference = FakePreference(chosen)
    return ThemeSelection(preference), preference


def test_offers_every_theme_with_the_worn_one_marked():
    selection, _preference = build(LIQUID_GLASS)
    assert [(choice.value, choice.chosen) for choice in selection.choices()] == [
        (SIMPLE, False), (LIQUID_GLASS, True), (SYSTEM, False)]


def test_another_theme_is_kept_for_a_restart():
    selection, preference = build()
    selection.choose(LIQUID_GLASS)
    assert (preference.stored, selection.worn, selection.awaits_restart()) == (
        LIQUID_GLASS, SIMPLE, True)


def test_the_new_theme_is_marked_as_chosen():
    selection, _preference = build()
    selection.choose(LIQUID_GLASS)
    assert [choice.chosen for choice in selection.choices()] == [False, True, False]


def test_the_worn_theme_awaits_no_restart():
    selection, _preference = build()
    selection.choose(SIMPLE)
    assert not selection.awaits_restart()


def test_coming_back_to_the_worn_theme_awaits_no_restart():
    selection, _preference = build()
    selection.choose(LIQUID_GLASS)
    selection.choose(SIMPLE)
    assert not selection.awaits_restart()
