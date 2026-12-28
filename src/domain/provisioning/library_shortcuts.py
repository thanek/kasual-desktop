"""The shortcut that recalls the Home menu over a library's games: the game's own, else its library's, else the global one."""

from dataclasses import replace
from typing import Protocol

from domain.catalog.app import App
from domain.input.recall_shortcut import RecallShortcut, trigger_label
from domain.input.vocabulary import GlobalTrigger, TileTrigger
from domain.provisioning.game_origin import launcher_of
from domain.provisioning.steam_games import STEAM
from domain.shared.choice import Choice
from domain.shared.i18n import translate

_UNTIL_CHOSEN: dict[str, TileTrigger] = {STEAM.name: GlobalTrigger.LEAVING_HOME}


class LibraryShortcutPreference(Protocol):
    def chosen(self) -> dict[str, TileTrigger]: ...
    def set_chosen(self, triggers: dict[str, TileTrigger]) -> None: ...


class UnsavedLibraryShortcuts(LibraryShortcutPreference):
    def chosen(self) -> dict[str, TileTrigger]:
        return {}

    def set_chosen(self, triggers: dict[str, TileTrigger]) -> None:
        pass


class LibraryShortcuts:
    def __init__(self, preference: LibraryShortcutPreference, recall_shortcut: RecallShortcut) -> None:
        self._preference = preference
        self._recall_shortcut = recall_shortcut
        self._chosen = preference.chosen()

    def choices(self, library: str) -> list[Choice[TileTrigger]]:
        return self._recall_shortcut.tile_choices(self._trigger_of(library))

    def choose(self, library: str, trigger: TileTrigger) -> None:
        self._chosen = {**self._chosen, library: trigger}
        self._preference.set_chosen(self._chosen)

    def trigger_over(self, app: App) -> TileTrigger:
        library = launcher_of(app)
        if library is None or app.recall_menu_trigger is not GlobalTrigger.NOT_CHOSEN:
            return app.recall_menu_trigger
        return self._trigger_of(library.name)

    def tile_choices(self, app: App) -> list[Choice[TileTrigger]]:
        choices = self._recall_shortcut.tile_choices(app.recall_menu_trigger)
        library = launcher_of(app)
        if library is None:
            return choices
        follows = app.recall_menu_trigger is GlobalTrigger.NOT_CHOSEN
        in_effect = self._recall_shortcut.over(self._trigger_of(library.name))
        as_library = translate("Kasual Desktop", "Library setting ({0})").format(trigger_label(in_effect))
        return [
            Choice(as_library, GlobalTrigger.NOT_CHOSEN, pickable=True, chosen=follows),
            *(replace(choice, chosen=choice.chosen and not follows) for choice in choices),
        ]

    def _trigger_of(self, library: str) -> TileTrigger:
        return self._chosen.get(library, _UNTIL_CHOSEN.get(library, GlobalTrigger.NOT_CHOSEN))
