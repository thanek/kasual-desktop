"""How the Home menu is recalled over an app: with which buttons, pressed or held."""

from dataclasses import dataclass
from enum import StrEnum

from domain.input.recall_buttons import RecallButton


class Trigger(StrEnum):
    HOME_PRESS         = "HOME_PRESS"
    HOME_HOLD          = "HOME_HOLD"
    SELECT_START_PRESS = "SELECT_START_PRESS"
    SELECT_START_HOLD  = "SELECT_START_HOLD"
    START_HOLD         = "START_HOLD"
    SELECT_HOLD        = "SELECT_HOLD"

    @property
    def buttons(self) -> frozenset[RecallButton]:
        return _BUTTONS[self]

    @property
    def is_hold(self) -> bool:
        return self in _HOLDS


HOME_ALONE = frozenset({RecallButton.HOME})
_SELECT_AND_START = frozenset({RecallButton.SELECT, RecallButton.START})

_BUTTONS: dict[Trigger, frozenset[RecallButton]] = {
    Trigger.HOME_PRESS:         HOME_ALONE,
    Trigger.HOME_HOLD:          HOME_ALONE,
    Trigger.SELECT_START_PRESS: _SELECT_AND_START,
    Trigger.SELECT_START_HOLD:  _SELECT_AND_START,
    Trigger.START_HOLD:         frozenset({RecallButton.START}),
    Trigger.SELECT_HOLD:        frozenset({RecallButton.SELECT}),
}

_HOLDS = frozenset({
    Trigger.HOME_HOLD, Trigger.SELECT_START_HOLD, Trigger.START_HOLD, Trigger.SELECT_HOLD,
})


@dataclass(frozen=True)
class OwnTrigger:
    buttons: frozenset[RecallButton]
    is_hold: bool


Shortcut = Trigger | OwnTrigger


class GlobalTrigger(StrEnum):
    NOT_CHOSEN   = "NOT_CHOSEN"
    AS_SET       = "GLOBAL"
    LEAVING_HOME = "GLOBAL_LEAVING_HOME"


TileTrigger = Trigger | GlobalTrigger

_FORMER_HOME_HOLD = "BTN_MODE_HOLD_1S"
_FORMER_HOME_PRESS = "BTN_MODE_CLICK"


def tile_trigger_from(stored: str | None, *, former_home_hold: TileTrigger = Trigger.HOME_HOLD) -> TileTrigger:
    if stored == _FORMER_HOME_HOLD:
        return former_home_hold
    if stored == _FORMER_HOME_PRESS:
        return Trigger.HOME_PRESS
    return next((known for known in (*Trigger, *GlobalTrigger) if known == stored), GlobalTrigger.NOT_CHOSEN)
