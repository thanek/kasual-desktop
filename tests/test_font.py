"""Tests for choosing the typeface Kasual Desktop writes with."""

from domain.appearance.font import OUTFIT, SATOSHI, SYSTEM_FONT, FontSelection


class FakePreference:
    def __init__(self, chosen=SYSTEM_FONT):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, font):
        self.stored = font


def build(chosen=SYSTEM_FONT):
    preference = FakePreference(chosen)
    return FontSelection(preference), preference


def test_offers_the_system_font_first_then_the_bundled_ones():
    selection, _preference = build()
    assert [(choice.label, choice.chosen) for choice in selection.choices()] == [
        ("System", True), ("Inter", False), ("Outfit", False),
        ("Plus Jakarta Sans", False), ("Satoshi", False)]


def test_another_font_is_kept_for_a_restart():
    selection, preference = build()
    selection.choose(OUTFIT)
    assert (preference.stored, selection.worn, selection.awaits_restart()) == (
        OUTFIT, SYSTEM_FONT, True)


def test_coming_back_to_the_worn_font_awaits_no_restart():
    selection, _preference = build(SATOSHI)
    selection.choose(OUTFIT)
    selection.choose(SATOSHI)
    assert not selection.awaits_restart()
