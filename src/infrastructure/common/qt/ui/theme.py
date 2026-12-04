"""The look of Kasual Desktop's chrome: one value per colour and shape it draws with."""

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
    chrome: str
    surface_hi: str
    button: str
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


@dataclass(frozen=True)
class Theme:
    id: str
    colors: Colors
    shapes: Shapes
    glass: Glass | None = None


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
        chrome=palette.CHROME_BG,
        surface_hi=palette.SURFACE_HI,
        button="#434c5e",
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
        overlay_dim="rgba(0, 0, 0, 90)",
        text="white",
        text_on_accent="#0b1a26",
        text_soft="#e6ecf2",
        text_info="#eef2f6",
        text_body="#dde2e8",
        text_caption="#b8c0ca",
        text_pending="#b8c0ca",
        text_unavailable="#8a919b",
        outline_idle="rgba(255, 255, 255, 110)",
        swatch_idle="rgba(255, 255, 255, 90)",
        card="rgba(28, 32, 42, 140)",
        card_border="1px solid rgba(255, 255, 255, 70)",
        card_solid="rgba(40, 46, 58, 235)",
        menu_item="rgba(255, 255, 255, 16)",
        chrome="rgba(28, 32, 42, 140)",
        surface_hi="rgba(255, 255, 255, 40)",
        button="rgba(255, 255, 255, 34)",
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
    glass=Glass(blur=6, refraction=40, bevel=48, dispersion=1.5, saturation=1.3),
)

_THEMES = {theme.id: theme for theme in (SIMPLE_THEME, LIQUID_GLASS_THEME)}


def theme_named(theme_id: str) -> Theme:
    return _THEMES.get(theme_id, SIMPLE_THEME)
