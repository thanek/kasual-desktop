"""Tests for wearing the look the user set after one restart they agree to."""

from domain.appearance.settings import AppearanceSettings


class FakePart:
    def __init__(self, awaits=False):
        self.awaits = awaits

    def awaits_restart(self):
        return self.awaits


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


def build(**parts):
    restart, user = FakeRestart(), FakeUser()
    return AppearanceSettings(restart, user.ask, **parts), restart, user


def test_asks_once_however_many_parts_changed():
    settings, _restart, user = build(theme=FakePart(True), accent=FakePart(True),
                                     roundness=FakePart(True))
    settings.offer_restart()
    assert len(user.questions) == 1


def test_agreeing_restarts():
    settings, restart, user = build(roundness=FakePart(True))
    settings.offer_restart()
    user.questions.pop()()
    assert restart.restarts == 1


def test_a_look_already_worn_asks_nothing():
    settings, restart, user = build(theme=FakePart(), accent=FakePart())
    settings.offer_restart()
    assert (user.questions, restart.restarts) == ([], 0)


def test_is_empty_without_any_part_to_set():
    assert build()[0].is_empty()
    assert not build(accent=FakePart())[0].is_empty()
