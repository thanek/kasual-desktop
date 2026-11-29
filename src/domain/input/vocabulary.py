"""How BTN_MODE recalls the Home menu, as the gamepad adapters and app lifecycle share it."""

from enum import StrEnum


class Trigger(StrEnum):
    """How BTN_MODE recalls the Home menu once an app is in the foreground."""

    CLICK   = "BTN_MODE_CLICK"
    HOLD_1S = "BTN_MODE_HOLD_1S"
