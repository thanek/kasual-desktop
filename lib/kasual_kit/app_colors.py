"""The colours of the theme Kasual Desktop wears, as it tells the apps it launches."""

import json
import os
from dataclasses import dataclass, fields

from kasual_kit.palette import CHROME_BG, HINT_TEXT, SURFACE_HI

COLORS_ENV = "KD_COLORS"


@dataclass(frozen=True, kw_only=True)
class AppColors:
    accent: str
    backdrop: str
    chrome: str
    surface_hi: str
    text: str
    text_soft: str
    text_caption: str
    text_unavailable: str
    card_solid: str
    card_border: str
    button: str
    button_hover: str
    chosen_face: str
    chosen_ink: str
    chosen_rim: str

    def for_apps(self) -> str:
        return json.dumps({field.name: getattr(self, field.name) for field in fields(AppColors)})


_WITHOUT_KASUAL_DESKTOP = AppColors(
    accent="#88c0d0",
    backdrop="#0b140e",
    chrome=CHROME_BG,
    surface_hi=SURFACE_HI,
    text="white",
    text_soft=HINT_TEXT,
    text_caption="#9aa0aa",
    text_unavailable="#6b717c",
    card_solid="#2e3440",
    card_border="none",
    button="#434c5e",
    button_hover="#5b6884",
    chosen_face="#88c0d0",
    chosen_ink="black",
    chosen_rim="white",
)


def kasual_desktop_colors() -> AppColors:
    try:
        told = json.loads(os.environ[COLORS_ENV])
        return AppColors(**{field.name: str(told[field.name]) for field in fields(AppColors)})
    except (KeyError, ValueError, TypeError):
        return _WITHOUT_KASUAL_DESKTOP
