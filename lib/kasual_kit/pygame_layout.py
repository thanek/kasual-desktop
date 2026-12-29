"""The Xbox numbering assumed for a controller SDL has no mapping for, and what a controller's name tells."""

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog

PYGAME_BUTTONS: dict[int, PadButton] = {
    0: PadButton.SOUTH,
    1: PadButton.EAST,
    2: PadButton.WEST,
    3: PadButton.NORTH,
    4: PadButton.TL,
    5: PadButton.TR,
    6: PadButton.SELECT,
    7: PadButton.START,
    8: PadButton.THUMBL,
    9: PadButton.THUMBR,
}

PYGAME_GUIDE = 10
PYGAME_DPAD_HAT = 0

PYGAME_STICKS: dict[int, PadAnalog] = {
    0: PadAnalog.LEFT_X,
    1: PadAnalog.LEFT_Y,
    2: PadAnalog.RIGHT_X,
    3: PadAnalog.RIGHT_Y,
}

PYGAME_TRIGGERS: dict[int, PadAnalog] = {
    4: PadAnalog.LEFT_TRIGGER,
    5: PadAnalog.RIGHT_TRIGGER,
}

_NAME_HINTS: tuple[tuple[str, PadFamily], ...] = (
    ("ps3", PadFamily.PLAYSTATION),
    ("ps4", PadFamily.PLAYSTATION),
    ("ps5", PadFamily.PLAYSTATION),
    ("dualsense", PadFamily.PLAYSTATION),
    ("dualshock", PadFamily.PLAYSTATION),
    ("nintendo", PadFamily.NINTENDO),
    ("switch", PadFamily.NINTENDO),
)


def family_from_name(name: str) -> PadFamily:
    lowered = name.lower()
    return next((family for hint, family in _NAME_HINTS if hint in lowered), PadFamily.XBOX)
