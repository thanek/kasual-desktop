"""RecallShortcut: the global choice, what a tile makes of it and how older settings are read."""

import pytest

from domain.catalog.app import App
from domain.input.recall_shortcut import RecallShortcut, trigger_label
from domain.input.vocabulary import CHORDS, GlobalTrigger, RecallKeys, Trigger, tile_trigger_from


class FakePreference:
    def __init__(self, stored=Trigger.HOME_PRESS):
        self.stored = stored

    def chosen(self):
        return self.stored

    def set_chosen(self, trigger):
        self.stored = trigger


class TestTheTriggerOverAnApp:
    @pytest.mark.parametrize("chosen", list(Trigger))
    def test_a_tile_as_set_globally_follows_the_choice(self, chosen):
        assert RecallShortcut(FakePreference(chosen)).over(GlobalTrigger.NOT_CHOSEN) is chosen

    @pytest.mark.parametrize("chosen, over_steam", [
        (Trigger.HOME_PRESS, Trigger.HOME_HOLD),
        (Trigger.HOME_HOLD, Trigger.HOME_HOLD),
        (Trigger.SELECT_START_PRESS, Trigger.SELECT_START_PRESS),
        (Trigger.SELECT_START_HOLD, Trigger.SELECT_START_HOLD),
    ])
    def test_an_app_that_answers_home_keeps_its_press(self, chosen, over_steam):
        assert RecallShortcut(FakePreference(chosen)).over(GlobalTrigger.LEAVING_HOME) is over_steam

    def test_the_tiles_own_choice_wins(self):
        shortcut = RecallShortcut(FakePreference(Trigger.SELECT_START_PRESS))
        assert shortcut.over(Trigger.HOME_HOLD) is Trigger.HOME_HOLD

    def test_a_new_choice_is_kept_and_works_at_once(self):
        preference = FakePreference()
        shortcut = RecallShortcut(preference)
        shortcut.choose(Trigger.SELECT_START_HOLD)
        assert preference.stored == Trigger.SELECT_START_HOLD
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) is Trigger.SELECT_START_HOLD


class TestTileChoices:
    def _choices(self, trigger, chosen_globally=Trigger.HOME_PRESS):
        return RecallShortcut(FakePreference(chosen_globally)).tile_choices(trigger)

    def _chosen(self, *args):
        return [choice.value for choice in self._choices(*args) if choice.chosen]

    def test_offer_the_global_setting_and_every_shortcut(self):
        assert [choice.value for choice in self._choices(GlobalTrigger.NOT_CHOSEN)] == [
            GlobalTrigger.AS_SET, *Trigger]

    @pytest.mark.parametrize("trigger", list(GlobalTrigger))
    def test_the_global_setting_is_named_as_it_was_chosen(self, trigger):
        assert trigger_label(Trigger.HOME_PRESS) in self._choices(trigger)[0].label

    @pytest.mark.parametrize("trigger", [GlobalTrigger.NOT_CHOSEN, GlobalTrigger.AS_SET])
    def test_a_tile_following_the_global_setting_says_so(self, trigger):
        assert self._chosen(trigger) == [GlobalTrigger.AS_SET]

    @pytest.mark.parametrize("chosen_globally, shown", [
        (Trigger.HOME_PRESS, Trigger.HOME_HOLD),
        (Trigger.HOME_HOLD, GlobalTrigger.AS_SET),
        (Trigger.SELECT_START_PRESS, GlobalTrigger.AS_SET),
    ])
    def test_steam_shows_its_own_shortcut_where_it_departs_from_the_global_one(self, chosen_globally, shown):
        assert self._chosen(GlobalTrigger.LEAVING_HOME, chosen_globally) == [shown]

    def test_mark_the_tiles_own_shortcut_even_when_equal_to_the_global_one(self):
        assert self._chosen(Trigger.HOME_PRESS) == [Trigger.HOME_PRESS]


class TestStoredTileTriggers:
    @pytest.mark.parametrize("stored, app_answers_home, trigger", [
        (None, False, GlobalTrigger.NOT_CHOSEN),
        (None, True, GlobalTrigger.NOT_CHOSEN),
        ("nonsense", False, GlobalTrigger.NOT_CHOSEN),
        ("BTN_MODE_CLICK", True, Trigger.HOME_PRESS),
        ("BTN_MODE_HOLD_1S", False, Trigger.HOME_HOLD),
        ("BTN_MODE_HOLD_1S", True, GlobalTrigger.LEAVING_HOME),
        ("HOME_HOLD", True, Trigger.HOME_HOLD),
        ("GLOBAL", True, GlobalTrigger.AS_SET),
        *((known.value, False, known) for known in (*Trigger, *GlobalTrigger)),
    ])
    def test_are_read(self, stored, app_answers_home, trigger):
        assert tile_trigger_from(stored, app_answers_home=app_answers_home) is trigger

    @pytest.mark.parametrize("command, trigger", [
        ("/usr/bin/steam", GlobalTrigger.LEAVING_HOME),
        ("'C:\\Start Menu\\Steam.lnk'", GlobalTrigger.LEAVING_HOME),
        ("retroarch", Trigger.HOME_HOLD),
    ])
    def test_a_former_hold_on_steam_was_not_the_users_choice(self, command, trigger):
        _order, app = App.from_desktop_entry(
            {"Name": "A", "Exec": command, "X-Kasual-RecallMenuTrigger": "BTN_MODE_HOLD_1S"})
        assert app.recall_menu_trigger is trigger


def test_every_shortcut_is_labelled_and_has_its_keys():
    assert len({trigger_label(trigger) for trigger in Trigger}) == len(Trigger)
    assert {trigger.keys for trigger in Trigger} == set(RecallKeys) == {RecallKeys.HOME, *CHORDS}
