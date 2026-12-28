"""How the Home menu is recalled over an app: with which buttons, pressed or held."""

from enum import Enum, StrEnum, auto

from kasual_kit.pad_controls import PadButton


class RecallKeys(Enum):
    HOME         = auto()
    SELECT_START = auto()


CHORDS: dict[RecallKeys, frozenset[PadButton]] = {
    RecallKeys.SELECT_START: frozenset({PadButton.SELECT, PadButton.START}),
}


class Trigger(StrEnum):
    HOME_PRESS         = "HOME_PRESS"
    HOME_HOLD          = "HOME_HOLD"
    SELECT_START_PRESS = "SELECT_START_PRESS"
    SELECT_START_HOLD  = "SELECT_START_HOLD"

    @property
    def keys(self) -> RecallKeys:
        return _KEYS[self]

    @property
    def is_hold(self) -> bool:
        return self in _HOLDS


_KEYS: dict[Trigger, RecallKeys] = {
    Trigger.HOME_PRESS:         RecallKeys.HOME,
    Trigger.HOME_HOLD:          RecallKeys.HOME,
    Trigger.SELECT_START_PRESS: RecallKeys.SELECT_START,
    Trigger.SELECT_START_HOLD:  RecallKeys.SELECT_START,
}

_HOLDS = frozenset({Trigger.HOME_HOLD, Trigger.SELECT_START_HOLD})


class GlobalTrigger(StrEnum):
    NOT_CHOSEN   = "NOT_CHOSEN"
    AS_SET       = "GLOBAL"
    LEAVING_HOME = "GLOBAL_LEAVING_HOME"


TileTrigger = Trigger | GlobalTrigger

_FORMER_HOME_HOLD = "BTN_MODE_HOLD_1S"
_FORMER_NAMES = {
    "BTN_MODE_CLICK":  Trigger.HOME_PRESS,
    _FORMER_HOME_HOLD: Trigger.HOME_HOLD,
}


def tile_trigger_from(stored: str | None, *, app_answers_home: bool) -> TileTrigger:
    if stored == _FORMER_HOME_HOLD and app_answers_home:
        return GlobalTrigger.LEAVING_HOME
    if stored in _FORMER_NAMES:
        return _FORMER_NAMES[stored]
    return next((known for known in (*Trigger, *GlobalTrigger) if known == stored), GlobalTrigger.NOT_CHOSEN)
