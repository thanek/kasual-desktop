"""The System theme: Kasual Desktop in the dark colours and shapes of the desktop environment it runs under."""

import enum
from dataclasses import dataclass

from domain.appearance.theme import SYSTEM
from infrastructure.common.qt.ui.theme import Accent, Colors, Shapes, Theme, TileFace, accent_of

_DIM = "rgba(0, 0, 0, 150)"


class Family(enum.Enum):
    ADWAITA = "adwaita"
    BREEZE = "breeze"
    COSMIC = "cosmic"
    FLUENT = "fluent"


@dataclass(frozen=True)
class _Look:
    accent: str
    window: str
    card: str
    outline: str
    button: str
    button_chosen: str
    button_hover: str
    soft: str
    caption: str
    unavailable: str
    alert: str
    running: str
    stopping: str
    shapes: Shapes


_LOOKS = {
    Family.ADWAITA: _Look(
        accent="#3584e4", window="#222226", card="#36363a", outline="1px solid #424247",
        button="#48484c", button_chosen="#56565a", button_hover="#5c5c60",
        soft="#e8e8e8", caption="#a8a8ac", unavailable="#6e6e73",
        alert="#ff938c", running="#78e9ab", stopping="#ffc252",
        shapes=Shapes(card_radius=28, pill_radius=36, tile_radius=24, tooltip_radius=10,
                      control_radius=12),
    ),
    Family.BREEZE: _Look(
        accent="#3daee9", window="#202326", card="#202326", outline="1px solid #3a3e43",
        button="#31363b", button_chosen="#3b4045", button_hover="#44494f",
        soft="#dcdfe2", caption="#a1a9b1", unavailable="#6e757c",
        alert="#da4453", running="#27ae60", stopping="#f67400",
        shapes=Shapes(card_radius=16, pill_radius=16, tile_radius=12, tooltip_radius=6,
                      control_radius=10),
    ),
    Family.COSMIC: _Look(
        accent="#63d0df", window="#1b1b1b", card="#272727", outline="none",
        button="#3a3a3a", button_chosen="#474747", button_hover="#4d4d4d",
        soft="#e4e4e4", caption="#a4a4a4", unavailable="#6b6b6b",
        alert="#fda1a0", running="#92cf9c", stopping="#f7e062",
        shapes=Shapes(card_radius=32, pill_radius=40, tile_radius=32, tooltip_radius=8),
    ),
    Family.FLUENT: _Look(
        accent="#0078d4", window="#202020", card="#2b2b2b", outline="1px solid #3d3d3d",
        button="#373737", button_chosen="#434343", button_hover="#4a4a4a",
        soft="#e6e6e6", caption="#a6a6a6", unavailable="#707070",
        alert="#ff99a4", running="#6ccb5f", stopping="#fce100",
        shapes=Shapes(card_radius=16, pill_radius=16, tile_radius=14, tooltip_radius=8,
                      control_radius=10),
    ),
}


def system_theme(family: Family, accent: str | None) -> Theme:
    look = _LOOKS[family]
    return Theme(id=SYSTEM, colors=_colors(look, accent_of(accent or look.accent)),
                 shapes=look.shapes, tile_face=TileFace.PANEL)


def _colors(look: _Look, tint: Accent) -> Colors:
    return Colors(
        accent=tint.color,
        accent_hover=tint.hover,
        backdrop=look.window,
        overlay_dim=_DIM,
        text="white",
        text_on_accent=tint.ink,
        text_soft=look.soft,
        text_info=look.soft,
        text_body=look.soft,
        text_caption=look.caption,
        text_pending=look.caption,
        text_unavailable=look.unavailable,
        outline_idle=look.unavailable,
        swatch_idle=look.caption,
        card=look.card,
        card_border=look.outline,
        card_solid=look.card,
        menu_item=look.button,
        menu_item_rim="transparent",
        chosen_face=tint.color,
        chosen_hover=tint.hover,
        chosen_ink=tint.ink,
        chosen_rim="white",
        chrome=look.card,
        surface_hi=look.button,
        button=look.button,
        button_chosen=look.button_chosen,
        button_rim="transparent",
        button_hover=look.button_hover,
        track=look.button,
        toggle_on=tint.toggle,
        badge=look.button_chosen,
        alert=look.alert,
        running=look.running,
        stopping=look.stopping,
        pad_absent=look.unavailable,
    )

