"""The look of Kasual Desktop's chrome: one value per colour and shape it draws with."""

import enum
from dataclasses import dataclass

from domain.appearance.theme import LIQUID_GLASS, SIMPLE
from kasual_kit import palette


@dataclass(frozen=True)
class Colors:
    accent: str
    accent_hover: str
    backdrop: str
    overlay_dim: str
    text: str
    text_on_accent: str
    text_soft: str
    text_info: str
    text_body: str
    text_caption: str
    text_pending: str
    text_unavailable: str
    outline_idle: str
    swatch_idle: str
    card: str
    card_border: str
    card_solid: str
    menu_item: str
    menu_item_rim: str
    chosen_face: str
    chosen_hover: str
    chosen_ink: str
    chosen_rim: str
    chrome: str
    surface_hi: str
    button: str
    button_chosen: str
    button_rim: str
    button_hover: str
    track: str
    toggle_on: str
    badge: str
    alert: str
    running: str
    stopping: str
    pad_absent: str


@dataclass(frozen=True)
class Shapes:
    card_radius: int
    pill_radius: int
    tile_radius: int
    dialog_radius: int
    # Qt squares the corners once a radius passes half the menu row's 58 px height.
    menu_radius: int
    row_radius: int
    tooltip_radius: int


@dataclass(frozen=True)
class Glass:
    blur: float
    refraction: float
    bevel: float
    dispersion: float
    saturation: float
    highlight: float
    highlight_saturation: float


@dataclass(frozen=True)
class RimLight:
    lit: int
    shaded: int
    counterlit: int


@dataclass(frozen=True)
class Rims:
    plain: RimLight
    chosen: RimLight


class TileFace(enum.Enum):
    SOLID = "solid"
    GLASS = "glass"
    ICON = "icon"


@dataclass(frozen=True)
class Theme:
    id: str
    colors: Colors
    shapes: Shapes
    glass: Glass | None = None
    rims: Rims | None = None
    tile_face: TileFace = TileFace.SOLID


def _glass_face(*, top: int, middle: int, bottom: int) -> str:
    return ("qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,"
            f" stop: 0 rgba(255, 255, 255, {top}),"
            f" stop: 0.5 rgba(255, 255, 255, {middle}),"
            f" stop: 1 rgba(255, 255, 255, {bottom}))")


def _tinted_face(rgb: str, *, top: int, middle: int, bottom: int) -> str:
    return ("qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,"
            f" stop: 0 rgba({rgb}, {top}),"
            f" stop: 0.5 rgba({rgb}, {middle}),"
            f" stop: 1 rgba({rgb}, {bottom}))")



SIMPLE_THEME = Theme(
    id=SIMPLE,
    colors=Colors(
        accent="#88c0d0",
        accent_hover="#9fd6e2",
        backdrop="#0b140e",
        overlay_dim="rgba(0, 0, 0, 150)",
        text="white",
        text_on_accent="black",
        text_soft=palette.HINT_TEXT,
        text_info="#e5e9f0",
        text_body="#cfd3da",
        text_caption="#9aa0aa",
        text_pending="#a7afbd",
        text_unavailable="#6b717c",
        outline_idle="#6b7280",
        swatch_idle="#888888",
        card="#2e3440",
        card_border="none",
        card_solid="#2e3440",
        menu_item="#2e3440",
        menu_item_rim="transparent",
        chosen_face="#88c0d0",
        chosen_hover="#9fd6e2",
        chosen_ink="black",
        chosen_rim="white",
        chrome=palette.CHROME_BG,
        surface_hi=palette.SURFACE_HI,
        button="#434c5e",
        button_chosen="#4c566a",
        button_rim="transparent",
        button_hover="#5b6884",
        track="#4c566a",
        toggle_on="#5e81ac",
        badge="#43555f",
        alert="#bf616a",
        running="#a3be8c",
        stopping="#d08770",
        pad_absent="#555555",
    ),
    shapes=Shapes(
        card_radius=40,
        pill_radius=40,
        tile_radius=32,
        dialog_radius=25,
        menu_radius=24,
        row_radius=8,
        tooltip_radius=6,
    ),
)

LIQUID_GLASS_THEME = Theme(
    id=LIQUID_GLASS,
    colors=Colors(
        accent="#a8dcff",
        accent_hover="#c4e8ff",
        backdrop="#0b140e",
        overlay_dim="rgba(0, 0, 0, 25)",
        text="white",
        text_on_accent="#0b1a26",
        text_soft="#e6ecf2",
        text_info="#eef2f6",
        text_body="#dde2e8",
        text_caption="#dfe5ec",
        text_pending="#b8c0ca",
        text_unavailable="#8a919b",
        outline_idle="rgba(255, 255, 255, 110)",
        swatch_idle="#b4bcc6",
        card="rgba(16, 20, 28, 33)",
        card_border="1px solid rgba(255, 255, 255, 50)",
        card_solid="rgba(40, 46, 58, 235)",
        menu_item=_glass_face(top=26, middle=6, bottom=14),
        menu_item_rim="transparent",
        chosen_face=_tinted_face("168, 220, 255", top=130, middle=60, bottom=90),
        chosen_hover=_tinted_face("168, 220, 255", top=160, middle=80, bottom=115),
        chosen_ink="white",
        chosen_rim="transparent",
        chrome="rgba(16, 20, 28, 33)",
        surface_hi="rgba(255, 255, 255, 40)",
        button=_glass_face(top=48, middle=14, bottom=26),
        button_chosen=_glass_face(top=110, middle=50, bottom=70),
        button_rim="transparent",
        button_hover="rgba(255, 255, 255, 60)",
        track="rgba(255, 255, 255, 52)",
        toggle_on="#5fb3e6",
        badge="#4a6070",
        alert="#ff6b6b",
        running="#8fe388",
        stopping="#ffb36b",
        pad_absent="#6b7280",
    ),
    shapes=Shapes(
        card_radius=44,
        pill_radius=40,
        tile_radius=32,
        dialog_radius=28,
        menu_radius=28,
        row_radius=16,
        tooltip_radius=10,
    ),
    glass=Glass(blur=8, refraction=27, bevel=52, dispersion=2.5, saturation=1.5,
                highlight=0.4, highlight_saturation=2),
    rims=Rims(plain=RimLight(lit=150, shaded=25, counterlit=90),
              chosen=RimLight(lit=235, shaded=70, counterlit=190)),
    tile_face=TileFace.GLASS,
)

_THEMES = {theme.id: theme for theme in (SIMPLE_THEME, LIQUID_GLASS_THEME)}


def theme_named(theme_id: str) -> Theme:
    return _THEMES.get(theme_id, SIMPLE_THEME)
