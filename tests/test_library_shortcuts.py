"""LibraryShortcuts: a game's own shortcut goes before its library's, and that before the global one."""

import pytest

from domain.catalog.app import App
from domain.input.recall_shortcut import RecallShortcut, UnsavedRecallShortcut, trigger_label
from domain.input.vocabulary import GlobalTrigger, Trigger
from domain.provisioning.library_shortcuts import LibraryShortcuts
from domain.provisioning.recommended_apps import RECOMMENDED


class FakePreference:
    def __init__(self, stored=None):
        self.stored = stored or {}

    def chosen(self):
        return self.stored

    def set_chosen(self, triggers):
        self.stored = triggers


STEAM_GAME = ("steam", "steam://rungameid/292030")
HEROIC_GAME = ("xdg-open", "heroic://launch?appName=1")
NETFLIX = ("/opt/kd/apps/web/web.sh", "https://www.netflix.com")
STEAM_CLIENT = ("steam", "steam://open/bigpicture")


def _app(launch, trigger=GlobalTrigger.NOT_CHOSEN):
    command, *args = launch
    return App(name="A", command=command, args=tuple(args), recall_menu_trigger=trigger)


def _shortcuts(chosen=None, globally=Trigger.HOME_PRESS):
    recall_shortcut = RecallShortcut(UnsavedRecallShortcut())
    recall_shortcut.choose(globally)
    return LibraryShortcuts(FakePreference(chosen), recall_shortcut)


def _chosen(choices):
    return [choice.value for choice in choices if choice.chosen]


class TestTheTriggerOverAGame:
    def test_its_own_choice_goes_first(self):
        shortcuts = _shortcuts({"Heroic": Trigger.HOME_HOLD})
        assert shortcuts.trigger_over(_app(HEROIC_GAME, Trigger.SELECT_START_PRESS)) is Trigger.SELECT_START_PRESS

    def test_a_game_told_to_follow_the_global_setting_skips_its_library(self):
        shortcuts = _shortcuts({"Heroic": Trigger.HOME_HOLD})
        assert shortcuts.trigger_over(_app(HEROIC_GAME, GlobalTrigger.AS_SET)) is GlobalTrigger.AS_SET

    def test_then_its_librarys(self):
        assert _shortcuts({"Heroic": Trigger.HOME_HOLD}).trigger_over(_app(HEROIC_GAME)) is Trigger.HOME_HOLD

    def test_then_the_global_one(self):
        shortcuts = _shortcuts({"Steam": Trigger.HOME_HOLD})
        assert shortcuts.trigger_over(_app(HEROIC_GAME)) is GlobalTrigger.NOT_CHOSEN

    def test_steam_games_leave_a_press_of_home_to_steam_until_chosen_otherwise(self):
        assert _shortcuts().trigger_over(_app(STEAM_GAME)) is GlobalTrigger.LEAVING_HOME

    def test_a_recommended_app_follows_the_recommended_library(self):
        shortcuts = _shortcuts({RECOMMENDED: Trigger.HOME_HOLD})
        assert shortcuts.trigger_over(_app(NETFLIX)) is Trigger.HOME_HOLD

    @pytest.mark.parametrize("launch", [STEAM_CLIENT, ("firefox",)])
    def test_another_librarys_choice_does_not_reach_it(self, launch):
        assert _shortcuts({"Steam": Trigger.HOME_HOLD}).trigger_over(_app(launch)) is GlobalTrigger.NOT_CHOSEN


class TestLibraryChoices:
    def test_choosing_is_kept_beside_the_other_libraries(self):
        preference = FakePreference({"Heroic": Trigger.HOME_HOLD})
        shortcuts = LibraryShortcuts(preference, RecallShortcut(UnsavedRecallShortcut()))
        shortcuts.choose("Steam", Trigger.SELECT_START_HOLD)
        assert preference.stored == {"Heroic": Trigger.HOME_HOLD, "Steam": Trigger.SELECT_START_HOLD}
        assert _chosen(shortcuts.choices("Steam")) == [Trigger.SELECT_START_HOLD]

    @pytest.mark.parametrize("library, chosen", [
        ("Steam", Trigger.HOME_HOLD), ("Heroic", GlobalTrigger.AS_SET)])
    def test_what_is_marked_until_chosen(self, library, chosen):
        assert _chosen(_shortcuts().choices(library)) == [chosen]


class TestTileChoices:
    def test_a_game_is_offered_its_librarys_setting_first(self):
        choices = _shortcuts().tile_choices(_app(STEAM_GAME))
        assert [choice.value for choice in choices] == [GlobalTrigger.NOT_CHOSEN, GlobalTrigger.AS_SET, *Trigger]
        assert _chosen(choices) == [GlobalTrigger.NOT_CHOSEN]
        assert trigger_label(Trigger.HOME_HOLD) in choices[0].label

    @pytest.mark.parametrize("own", [GlobalTrigger.AS_SET, Trigger.HOME_HOLD])
    def test_a_games_own_choice_is_marked_alone(self, own):
        assert _chosen(_shortcuts().tile_choices(_app(STEAM_GAME, own))) == [own]

    def test_a_tile_from_no_library_is_offered_none(self):
        choices = _shortcuts().tile_choices(_app(("firefox",)))
        assert [choice.value for choice in choices] == [GlobalTrigger.AS_SET, *Trigger]
