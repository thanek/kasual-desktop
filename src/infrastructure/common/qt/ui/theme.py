"""The look of Kasual Desktop's chrome: one value per colour and shape it draws with."""

import enum
from dataclasses import dataclass, replace

from PyQt6.QtGui import QColor

from domain.appearance.accent import DEFAULT_ACCENT_COLOR
from domain.appearance.theme import GLASS, SIMPLE
from kasual_kit import palette

_HOVER_LIFT = 0.2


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


CAPSULE = None
_LIST_INSET = 24
_ROW_RADIUS_FLOOR = 12


@dataclass(frozen=True)
class Shapes:
    card_radius: int
    pill_radius: int
    tile_radius: int
    tooltip_radius: int
    control_radius: int | None = CAPSULE
    roundness: float = 1.0

    @property
    def row_radius(self) -> int:
        floor = (_ROW_RADIUS_FLOOR if self.control_radius is CAPSULE
                 else min(_ROW_RADIUS_FLOOR, self.control_radius))
        return max(self.rounded(floor), concentric(self.card_radius, _LIST_INSET))

    def control(self, height: int) -> int:
        capsule = height // 2
        if self.control_radius is CAPSULE:
            return self.rounded(capsule)
        return min(self.rounded(self.control_radius), capsule)

    def rounded(self, radius: float) -> int:
        return round(radius * self.roundness)

    def scaled(self, roundness: float) -> "Shapes":
        return replace(
            self,
            card_radius=round(self.card_radius * roundness),
            pill_radius=round(self.pill_radius * roundness),
            tile_radius=round(self.tile_radius * roundness),
            tooltip_radius=round(self.tooltip_radius * roundness),
            roundness=roundness,
        )


def concentric(container_radius: int, inset: int) -> int:
    return max(0, container_radius - inset)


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


@dataclass(frozen=True)
class ScrollEdge:
    fade: int
    blur: float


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
    scroll_edge: ScrollEdge | None = None


def with_roundness(theme: Theme, roundness: float) -> Theme:
    return replace(theme, shapes=theme.shapes.scaled(roundness))


@dataclass(frozen=True)
class Accent:
    color: str
    hover: str
    ink: str
    toggle: str


def accent_of(color: str) -> Accent:
    return Accent(color=color, hover=_lifted(color), ink=_ink_on(color), toggle=color)


def _tint(accent: str | None, own: Accent) -> Accent:
    return own if accent in (None, own.color) else accent_of(accent)


def _lifted(color: str) -> str:
    base = QColor(color)
    return QColor(*(round(channel + (255 - channel) * _HOVER_LIFT)
                    for channel in (base.red(), base.green(), base.blue()))).name()


def _ink_on(color: str) -> str:
    return "black" if QColor(color).lightnessF() > 0.6 else "white"


def _rgb_of(color: str) -> str:
    parsed = QColor(color)
    return f"{parsed.red()}, {parsed.green()}, {parsed.blue()}"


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


_SIMPLE_ACCENT = Accent(color=DEFAULT_ACCENT_COLOR, hover="#9fd6e2", ink="black", toggle="#5e81ac")
_GLASS_ACCENT = Accent(color="#a8dcff", hover="#c4e8ff", ink="#0b1a26", toggle="#5fb3e6")


def simple_theme(accent: str | None = None) -> Theme:
    tint = _tint(accent, _SIMPLE_ACCENT)
    return Theme(
        id=SIMPLE,
        colors=Colors(
            accent=tint.color,
            accent_hover=tint.hover,
            backdrop="#0b140e",
            overlay_dim="rgba(0, 0, 0, 150)",
            text="white",
            text_on_accent=tint.ink,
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
            chosen_face=tint.color,
            chosen_hover=tint.hover,
            chosen_ink=tint.ink,
            chosen_rim="white",
            chrome=palette.CHROME_BG,
            surface_hi=palette.SURFACE_HI,
            button="#434c5e",
            button_chosen="#4c566a",
            button_rim="transparent",
            button_hover="#5b6884",
            track="#4c566a",
            toggle_on=tint.toggle,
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
            tooltip_radius=6,
        ),
    )


def glass_theme(accent: str | None = None) -> Theme:
    tint = _tint(accent, _GLASS_ACCENT)
    tint_rgb = _rgb_of(tint.color)
    return Theme(
        id=GLASS,
        colors=Colors(
            accent=tint.color,
            accent_hover=tint.hover,
            backdrop="#0b140e",
            overlay_dim="rgba(0, 0, 0, 60)",
            text="white",
            text_on_accent=tint.ink,
            text_soft="#e6ecf2",
            text_info="#eef2f6",
            text_body="#dde2e8",
            text_caption="#dfe5ec",
            text_pending="#b8c0ca",
            text_unavailable="#8a919b",
            outline_idle="rgba(255, 255, 255, 110)",
            swatch_idle="#b4bcc6",
            card="rgba(16, 20, 28, 100)",
            card_border="1px solid rgba(255, 255, 255, 50)",
            card_solid="rgba(40, 46, 58, 235)",
            menu_item=_glass_face(top=26, middle=6, bottom=14),
            menu_item_rim="transparent",
            chosen_face=_tinted_face(tint_rgb, top=130, middle=60, bottom=90),
            chosen_hover=_tinted_face(tint_rgb, top=160, middle=80, bottom=115),
            chosen_ink="white",
            chosen_rim="transparent",
            chrome="rgba(16, 20, 28, 100)",
            surface_hi="rgba(255, 255, 255, 40)",
            button=_glass_face(top=48, middle=14, bottom=26),
            button_chosen=_glass_face(top=110, middle=50, bottom=70),
            button_rim="transparent",
            button_hover="rgba(255, 255, 255, 60)",
            track="rgba(255, 255, 255, 52)",
            toggle_on=tint.toggle,
            badge="transparent",
            alert="#ff6b6b",
            running="#8fe388",
            stopping="#ffb36b",
            pad_absent="#6b7280",
        ),
        shapes=Shapes(
            card_radius=44,
            pill_radius=40,
            tile_radius=32,
            tooltip_radius=10,
        ),
        glass=Glass(blur=10, refraction=27, bevel=52, dispersion=2.5, saturation=1.4,
                    highlight=0.4, highlight_saturation=2),
        rims=Rims(plain=RimLight(lit=150, shaded=25, counterlit=90),
                  chosen=RimLight(lit=235, shaded=70, counterlit=190)),
        tile_face=TileFace.GLASS,
        scroll_edge=ScrollEdge(fade=40, blur=6),
    )


SIMPLE_THEME = simple_theme()
GLASS_THEME = glass_theme()

_THEMES = {SIMPLE: simple_theme, GLASS: glass_theme}


def theme_named(theme_id: str, accent: str | None = None) -> Theme:
    return _THEMES.get(theme_id, simple_theme)(accent)
