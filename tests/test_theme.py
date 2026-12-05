"""Tests for choosing the theme Kasual Desktop wears."""

from domain.appearance.theme import LIQUID_GLASS, SIMPLE, SYSTEM, ThemeSelection


class FakePreference:
    def __init__(self, chosen=SIMPLE):
        self.stored = chosen

    def chosen(self):
        return self.stored

    def set_chosen(self, theme):
        self.stored = theme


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


def build(chosen=SIMPLE):
    preference, restart, user = FakePreference(chosen), FakeRestart(), FakeUser()
    return ThemeSelection(preference, restart, user.ask), preference, restart, user


def test_offers_every_theme_with_the_worn_one_marked():
    selection, *_ = build(LIQUID_GLASS)
    assert [(choice.value, choice.chosen) for choice in selection.choices()] == [
        (SIMPLE, False), (LIQUID_GLASS, True), (SYSTEM, False)]


def test_another_theme_asks_before_restarting():
    selection, preference, restart, user = build()
    selection.choose(LIQUID_GLASS)
    assert (preference.stored, len(user.questions), restart.restarts) == (LIQUID_GLASS, 1, 0)


def test_agreeing_restarts_into_the_new_theme():
    selection, preference, restart, user = build()
    selection.choose(LIQUID_GLASS)
    user.agrees()
    assert (preference.stored, restart.restarts) == (LIQUID_GLASS, 1)


def test_declining_keeps_the_new_theme_for_the_next_start_without_a_restart():
    selection, preference, restart, user = build()
    selection.choose(LIQUID_GLASS)
    user.declines()
    assert (preference.stored, restart.restarts, selection.worn) == (LIQUID_GLASS, 0, SIMPLE)


def test_the_worn_theme_needs_no_question():
    selection, preference, restart, user = build()
    selection.choose(SIMPLE)
    assert (preference.stored, user.questions, restart.restarts) == (SIMPLE, [], 0)


def test_returning_to_the_worn_theme_after_declining_asks_nothing():
    selection, preference, _restart, user = build()
    selection.choose(LIQUID_GLASS)
    user.declines()
    selection.choose(SIMPLE)
    assert (preference.stored, user.questions) == (SIMPLE, [])


def test_a_changed_system_look_asks_to_restart_while_the_system_theme_is_worn():
    selection, _preference, restart, user = build(SYSTEM)
    selection.system_look_changed()
    user.agrees()
    assert restart.restarts == 1


def test_a_changed_system_look_is_no_concern_of_another_theme():
    selection, _preference, _restart, user = build(LIQUID_GLASS)
    selection.system_look_changed()
    assert user.questions == []


def test_a_changed_system_look_is_no_concern_once_another_theme_waits_for_the_restart():
    selection, _preference, _restart, user = build(SYSTEM)
    selection.choose(SIMPLE)
    user.declines()
    selection.system_look_changed()
    assert user.questions == []
