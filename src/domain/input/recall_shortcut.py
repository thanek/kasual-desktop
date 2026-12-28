"""The shortcut that recalls the Home menu: the global one, and what each tile makes of it."""

from domain.appearance.look_choices import LookChoices, LookPreference
from domain.input.vocabulary import GlobalTrigger, RecallKeys, TileTrigger, Trigger
from domain.shared.choice import Choice
from domain.shared.i18n import translate

DEFAULT_TRIGGER = Trigger.HOME_PRESS

RecallShortcutPreference = LookPreference


def trigger_label(trigger: Trigger) -> str:
    return {
        Trigger.HOME_PRESS: translate("Kasual Desktop", "Press Home"),
        Trigger.HOME_HOLD: translate("Kasual Desktop", "Hold Home"),
        Trigger.SELECT_START_PRESS: translate("Kasual Desktop", "Press SELECT + START"),
        Trigger.SELECT_START_HOLD: translate("Kasual Desktop", "Hold SELECT + START"),
        Trigger.START_HOLD: translate("Kasual Desktop", "Hold START"),
        Trigger.SELECT_HOLD: translate("Kasual Desktop", "Hold SELECT"),
    }[trigger]


class UnsavedRecallShortcut(RecallShortcutPreference):
    def chosen(self) -> str:
        return DEFAULT_TRIGGER

    def set_chosen(self, trigger: str) -> None:
        pass


class RecallShortcut(LookChoices):
    def __init__(self, preference: RecallShortcutPreference) -> None:
        super().__init__(preference, tuple(Trigger), trigger_label)
        self._chosen = Trigger(preference.chosen())

    def choose(self, trigger: str) -> None:
        super().choose(trigger)
        self._chosen = Trigger(trigger)

    def over(self, tile_trigger: TileTrigger) -> Trigger:
        if isinstance(tile_trigger, Trigger):
            return tile_trigger
        if tile_trigger is GlobalTrigger.LEAVING_HOME and self._chosen.keys is RecallKeys.HOME:
            return Trigger.HOME_HOLD
        return self._chosen

    def tile_choices(self, tile_trigger: TileTrigger) -> list[Choice[TileTrigger]]:
        chosen = self._shown_as_chosen(tile_trigger)
        as_set = translate("Kasual Desktop", "Global setting ({0})").format(trigger_label(self._chosen))
        return [
            Choice(as_set, GlobalTrigger.AS_SET, pickable=True, chosen=chosen is GlobalTrigger.AS_SET),
            *(Choice(trigger_label(trigger), trigger, pickable=True, chosen=trigger is chosen)
              for trigger in Trigger),
        ]

    def _shown_as_chosen(self, tile_trigger: TileTrigger) -> TileTrigger:
        in_effect = self.over(tile_trigger)
        follows = isinstance(tile_trigger, GlobalTrigger) and in_effect is self._chosen
        return GlobalTrigger.AS_SET if follows else in_effect
