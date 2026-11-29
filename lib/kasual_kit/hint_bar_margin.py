"""How far from the bottom edge Kasual Desktop keeps its hint bar, as it tells the apps it launches."""

import os

HINT_BAR_MARGIN_ENV = "KD_HINT_BAR_MARGIN"
_MARGIN_WITHOUT_KASUAL_DESKTOP = 10


def kasual_desktop_bottom_margin() -> int:
    try:
        return int(os.environ[HINT_BAR_MARGIN_ENV])
    except (KeyError, ValueError):
        return _MARGIN_WITHOUT_KASUAL_DESKTOP
