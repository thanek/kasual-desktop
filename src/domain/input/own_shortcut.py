from enum import Enum, auto

from domain.input.recall_buttons import DIRECTIONS, RecallButton, in_order
from domain.input.vocabulary import HOME_ALONE, OwnTrigger, Shortcut, Trigger

MOST_BUTTONS = 3

DRIVE_KASUAL_DESKTOP = frozenset({RecallButton.A, RecallButton.B, RecallButton.Y})
_SWITCH_SECTIONS = frozenset({RecallButton.LB, RecallButton.RB})
_PRESS = "PRESS"
_HOLD = "HOLD"


class Refusal(Enum):
    HOME_WITH_OTHERS      = auto()
    DRIVES_KASUAL_DESKTOP = auto()
    TOO_MANY_BUTTONS      = auto()
    TWO_DIRECTIONS        = auto()
    DIRECTION_ALONE       = auto()
    SHOULDER_ALONE        = auto()


def refusal_of(buttons: frozenset[RecallButton]) -> Refusal | None:
    if RecallButton.HOME in buttons and buttons != HOME_ALONE:
        return Refusal.HOME_WITH_OTHERS
    if buttons & DRIVE_KASUAL_DESKTOP:
        return Refusal.DRIVES_KASUAL_DESKTOP
    if len(buttons & DIRECTIONS) > 1:
        return Refusal.TWO_DIRECTIONS
    if len(buttons) > MOST_BUTTONS:
        return Refusal.TOO_MANY_BUTTONS
    if len(buttons) == 1 and buttons <= DIRECTIONS:
        return Refusal.DIRECTION_ALONE
    if len(buttons) == 1 and buttons <= _SWITCH_SECTIONS:
        return Refusal.SHOULDER_ALONE
    return None


def ways_to_use(buttons: frozenset[RecallButton]) -> tuple[Shortcut, ...]:
    if not buttons or refusal_of(buttons) is not None:
        return ()
    held = _shortcut(buttons, is_hold=True)
    if len(buttons) == 1 and buttons != HOME_ALONE:
        return (held,)
    return _shortcut(buttons, is_hold=False), held


def stored_name(shortcut: Shortcut) -> str:
    if isinstance(shortcut, Trigger):
        return shortcut.value
    return f"{'+'.join(in_order(shortcut.buttons))}_{_HOLD if shortcut.is_hold else _PRESS}"


def shortcut_from(stored: object) -> Shortcut | None:
    if not isinstance(stored, str):
        return None
    preset = next((trigger for trigger in Trigger if trigger == stored), None)
    if preset is not None:
        return preset
    names = stored.rpartition("_")[0].split("+")
    if not all(name in RecallButton.__members__ for name in names):
        return None
    buttons = frozenset(RecallButton[name] for name in names)
    return next((way for way in ways_to_use(buttons) if stored_name(way) == stored), None)


def _shortcut(buttons: frozenset[RecallButton], *, is_hold: bool) -> Shortcut:
    preset = next((trigger for trigger in Trigger
                   if trigger.buttons == buttons and trigger.is_hold == is_hold), None)
    return preset or OwnTrigger(buttons, is_hold)


class ShortcutRecording:
    def __init__(self) -> None:
        self._heard: frozenset[RecallButton] = frozenset()

    @property
    def heard(self) -> frozenset[RecallButton]:
        return self._heard

    @property
    def is_backing_out(self) -> bool:
        return self._heard == {RecallButton.B}

    def take(self, held: frozenset[RecallButton]) -> frozenset[RecallButton] | None:
        if held:
            self._heard |= held
            return None
        heard, self._heard = self._heard, frozenset()
        return heard or None
