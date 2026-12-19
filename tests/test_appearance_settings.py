"""Tests for wearing the look the user set by restarting back to the same place in the settings."""

from domain.appearance.settings import AppearanceSettings, SettingsPlace

PLACE = SettingsPlace(section=2, row=5)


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


class FakeBookmark:
    def __init__(self):
        self.kept = None

    def keep(self, place):
        self.kept = place

    def take(self):
        place, self.kept = self.kept, None
        return place


def build(**parts):
    restart, bookmark = FakeRestart(), FakeBookmark()
    return AppearanceSettings(restart, bookmark, **parts), restart, bookmark


def test_restarts_once_however_many_parts_changed():
    settings, restart, _bookmark = build(theme=FakePart(True), accent=FakePart(True),
                                         roundness=FakePart(True))
    settings.wear_by_restarting_back_to(PLACE)
    assert restart.restarts == 1


def test_keeps_the_place_to_come_back_to():
    settings, _restart, bookmark = build(roundness=FakePart(True))
    settings.wear_by_restarting_back_to(PLACE)
    assert bookmark.kept == PLACE


def test_a_look_already_worn_neither_restarts_nor_keeps_a_place():
    settings, restart, bookmark = build(theme=FakePart(), accent=FakePart())
    settings.wear_by_restarting_back_to(PLACE)
    assert (restart.restarts, bookmark.kept) == (0, None)
