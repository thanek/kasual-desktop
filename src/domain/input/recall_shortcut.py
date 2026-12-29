"""The shortcut that recalls the Home menu: the global one, and what each tile makes of it."""

from collections.abc import Callable, Iterable
from enum import Enum, auto
from typing import Protocol

from domain.input.own_shortcut import MOST_BUTTONS, Refusal
from domain.input.recall_buttons import RecallButton, in_order
from domain.input.vocabulary import (
    HOME_ALONE, GlobalTrigger, OwnTrigger, Shortcut, TileTrigger, Trigger,
)
from domain.shared.choice import Choice
from domain.shared.event_emitter import EventEmitter, Unsubscribe
from domain.shared.i18n import translate
from kasual_kit.pad_controls import PadFamily

DEFAULT_TRIGGER = Trigger.HOME_PRESS

_COMMON_NAMES: dict[RecallButton, str] = {
    RecallButton.HOME:  "Home",
    RecallButton.UP:    "↑",
    RecallButton.DOWN:  "↓",
    RecallButton.LEFT:  "←",
    RecallButton.RIGHT: "→",
}

_NAMES_ON: dict[PadFamily, dict[RecallButton, str]] = {
    PadFamily.XBOX: {},
    PadFamily.PLAYSTATION: {
        RecallButton.A: "✕", RecallButton.B: "○", RecallButton.X: "□", RecallButton.Y: "△",
        RecallButton.LB: "L1", RecallButton.RB: "R1",
    },
    PadFamily.NINTENDO: {
        RecallButton.A: "B", RecallButton.B: "A", RecallButton.X: "Y", RecallButton.Y: "X",
        RecallButton.LB: "L", RecallButton.RB: "R",
    },
}


class OwnShortcut(Enum):
    TO_BE_RECORDED = auto()


class RecallShortcutPreference(Protocol):
    def chosen(self) -> Shortcut: ...
    def set_chosen(self, shortcut: Shortcut) -> None: ...


def buttons_label(buttons: Iterable[RecallButton], family: PadFamily = PadFamily.XBOX) -> str:
    names = _COMMON_NAMES | _NAMES_ON[family]
    return " + ".join(names.get(button, button.value) for button in in_order(buttons))


def trigger_label(trigger: Shortcut, family: PadFamily = PadFamily.XBOX) -> str:
    if isinstance(trigger, OwnTrigger):
        way = translate("Kasual Desktop", "Hold {0}") if trigger.is_hold else translate("Kasual Desktop", "Press {0}")
        return way.format(buttons_label(trigger.buttons, family))
    return {
        Trigger.HOME_PRESS: translate("Kasual Desktop", "Press Home"),
        Trigger.HOME_HOLD: translate("Kasual Desktop", "Hold Home"),
        Trigger.SELECT_START_PRESS: translate("Kasual Desktop", "Press SELECT + START"),
        Trigger.SELECT_START_HOLD: translate("Kasual Desktop", "Hold SELECT + START"),
        Trigger.START_HOLD: translate("Kasual Desktop", "Hold START"),
        Trigger.SELECT_HOLD: translate("Kasual Desktop", "Hold SELECT"),
    }[trigger]


def refusal_label(refusal: Refusal, family: PadFamily = PadFamily.XBOX) -> str:
    def names(*buttons: RecallButton) -> list[str]:
        return [buttons_label([button], family) for button in buttons]

    return {
        Refusal.HOME_WITH_OTHERS: translate("Kasual Desktop", "Home works only on its own."),
        Refusal.DRIVES_KASUAL_DESKTOP: translate(
            "Kasual Desktop", "{0}, {1} and {2} drive Kasual Desktop, so a shortcut cannot use them.")
            .format(*names(RecallButton.A, RecallButton.B, RecallButton.Y)),
        Refusal.TOO_MANY_BUTTONS: translate(
            "Kasual Desktop", "A shortcut can have {0} buttons at most.").format(MOST_BUTTONS),
        Refusal.TWO_DIRECTIONS: translate(
            "Kasual Desktop", "A shortcut can have only one D-pad direction."),
        Refusal.DIRECTION_ALONE: translate(
            "Kasual Desktop", "The D-pad works only together with another button."),
        Refusal.SHOULDER_ALONE: translate(
            "Kasual Desktop", "{0} and {1} work only together with another button.")
            .format(*names(RecallButton.LB, RecallButton.RB)),
    }[refusal]


class UnsavedRecallShortcut(RecallShortcutPreference):
    def chosen(self) -> Shortcut:
        return DEFAULT_TRIGGER

    def set_chosen(self, shortcut: Shortcut) -> None:
        pass


class RecallShortcut:
    def __init__(self, preference: RecallShortcutPreference) -> None:
        self._preference = preference
        self._chosen = preference.chosen()
        self._changes = EventEmitter[None]()
        self._family = PadFamily.XBOX

    @property
    def family(self) -> PadFamily:
        return self._family

    def name_buttons_as_on(self, family: PadFamily) -> None:
        self._family = family

    def label(self, shortcut: Shortcut) -> str:
        return trigger_label(shortcut, self._family)

    def choices(self) -> list[Choice[Shortcut | OwnShortcut]]:
        is_own = isinstance(self._chosen, OwnTrigger)
        own_label = (translate("Kasual Desktop", "Own: {0}").format(self.label(self._chosen)) if is_own
                     else translate("Kasual Desktop", "Own shortcut…"))
        return [
            *(Choice(self.label(trigger), trigger, pickable=True, chosen=trigger is self._chosen)
              for trigger in Trigger),
            Choice(own_label, OwnShortcut.TO_BE_RECORDED, pickable=True, chosen=is_own),
        ]

    def choose(self, shortcut: Shortcut) -> None:
        self._preference.set_chosen(shortcut)
        self._chosen = shortcut
        self._changes.emit(None)

    def on_changed(self, handler: Callable[[], None]) -> Unsubscribe:
        return self._changes.subscribe(lambda _nothing: handler())

    def over(self, tile_trigger: TileTrigger) -> Shortcut:
        if isinstance(tile_trigger, Trigger):
            return tile_trigger
        if tile_trigger is GlobalTrigger.LEAVING_HOME and self._chosen.buttons == HOME_ALONE:
            return Trigger.HOME_HOLD
        return self._chosen

    def tile_choices(self, tile_trigger: TileTrigger) -> list[Choice[TileTrigger]]:
        chosen = self._shown_as_chosen(tile_trigger)
        as_set = translate("Kasual Desktop", "Global setting ({0})").format(self.label(self._chosen))
        return [
            Choice(as_set, GlobalTrigger.AS_SET, pickable=True, chosen=chosen is GlobalTrigger.AS_SET),
            *(Choice(self.label(trigger), trigger, pickable=True, chosen=trigger is chosen)
              for trigger in Trigger),
        ]

    def _shown_as_chosen(self, tile_trigger: TileTrigger) -> TileTrigger:
        in_effect = self.over(tile_trigger)
        follows = isinstance(tile_trigger, GlobalTrigger) and in_effect is self._chosen
        return GlobalTrigger.AS_SET if follows else in_effect
