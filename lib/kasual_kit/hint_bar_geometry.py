"""The size of the hint bar, and how far from the bottom edge Kasual Desktop keeps it, as it tells the apps it launches."""

import os

CARD_WIDTH = 832
BAR_HEIGHT = 60
GLYPH_SIZE = 26

HINT_BAR_MARGIN_ENV = "KD_HINT_BAR_MARGIN"
_MARGIN_WITHOUT_KASUAL_DESKTOP = 10


def kasual_desktop_bottom_margin() -> int:
    try:
        return int(os.environ[HINT_BAR_MARGIN_ENV])
    except (KeyError, ValueError):
        return _MARGIN_WITHOUT_KASUAL_DESKTOP
