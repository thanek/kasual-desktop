"""Tests for choosing the typeface Kasual Desktop writes with."""

from domain.appearance.font import INTER, OUTFIT, SYSTEM_FONT, FontSelection


class FakePreference:
    def __init__(self, chosen=SYSTEM_FONT):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, font):
        self.stored = font


def build(chosen=SYSTEM_FONT):
    preference, worn = FakePreference(chosen), []
    return FontSelection(preference, worn.append), preference, worn


def test_offers_the_system_font_first_then_the_bundled_ones():
    selection, _preference, _worn = build()
    assert [(choice.label, choice.chosen) for choice in selection.choices()] == [
        ("System", True), ("Inter", False), ("Outfit", False),
        ("Plus Jakarta Sans", False)]


def test_wears_the_chosen_font_from_the_start():
    _selection, _preference, worn = build(INTER)
    assert worn == [INTER]


def test_a_chosen_font_is_kept_and_worn_at_once():
    selection, preference, worn = build()
    selection.choose(OUTFIT)
    assert (preference.stored, worn) == (OUTFIT, [SYSTEM_FONT, OUTFIT])


def test_the_chosen_font_takes_the_mark():
    selection, _preference, _worn = build()
    selection.choose(OUTFIT)
    assert [choice.value for choice in selection.choices() if choice.chosen] == [OUTFIT]
