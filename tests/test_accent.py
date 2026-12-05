"""Tests for choosing the accent colour Kasual Desktop wears."""

from domain.appearance.accent import (
    DEFAULT_ACCENT, DEFAULT_ACCENT_COLOR, SYSTEM_ACCENT, AccentSelection, accent_color,
    accent_label,
)
from domain.menu.palette import TILE_COLORS

PALETTE = ("#1d4ed8", "#dc2626", "#16a34a")
RED = PALETTE[1]


class FakePreference:
    def __init__(self, chosen=SYSTEM_ACCENT):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, accent):
        self.stored = accent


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


def build(chosen=SYSTEM_ACCENT):
    preference, restart, user = FakePreference(chosen), FakeRestart(), FakeUser()
    return AccentSelection(preference, PALETTE, restart, user.ask), preference, restart, user


def test_the_system_accent_is_the_desktops_own_colour():
    assert accent_color(SYSTEM_ACCENT, "#3584e4") == "#3584e4"


def test_without_a_desktop_accent_the_theme_keeps_its_own():
    assert accent_color(SYSTEM_ACCENT, None) is None


def test_the_default_accent_is_kasual_desktops_own_whatever_the_desktop_chose():
    assert accent_color(DEFAULT_ACCENT, "#3584e4") == DEFAULT_ACCENT_COLOR


def test_a_palette_colour_wins_over_the_desktops_accent():
    assert accent_color(RED, "#3584e4") == RED


def test_a_palette_colour_is_named_after_the_palette():
    assert accent_label(TILE_COLORS[2]) == "From the palette"


def test_offers_the_palette():
    selection, *_ = build()
    assert selection.palette == PALETTE


def test_another_colour_asks_before_restarting():
    selection, preference, restart, user = build()
    selection.choose(RED)
    assert (preference.stored, len(user.questions), restart.restarts) == (RED, 1, 0)


def test_agreeing_restarts_into_the_new_colour():
    selection, _preference, restart, user = build()
    selection.choose(RED)
    user.agrees()
    assert restart.restarts == 1


def test_declining_keeps_the_new_colour_for_the_next_start():
    selection, preference, restart, user = build()
    selection.choose(RED)
    user.declines()
    assert (preference.stored, selection.chosen(), restart.restarts, selection.worn) == (
        RED, RED, 0, SYSTEM_ACCENT)


def test_the_worn_colour_needs_no_question():
    selection, _preference, _restart, user = build(RED)
    selection.choose(RED)
    assert user.questions == []


def test_a_changed_system_accent_asks_to_restart_while_the_system_accent_is_worn():
    selection, _preference, restart, user = build()
    selection.system_accent_changed()
    user.agrees()
    assert restart.restarts == 1


def test_a_changed_system_accent_is_no_concern_of_a_palette_colour():
    selection, _preference, _restart, user = build(RED)
    selection.system_accent_changed()
    assert user.questions == []


def test_a_changed_system_accent_is_no_concern_once_a_palette_colour_waits_for_the_restart():
    selection, _preference, _restart, user = build()
    selection.choose(RED)
    user.declines()
    selection.system_accent_changed()
    assert user.questions == []
