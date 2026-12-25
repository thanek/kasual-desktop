"""Style sheets and effects for Kasual Desktop's chrome, drawn in the active theme."""

import re
from dataclasses import dataclass

from PyQt6.QtCore import QRect

from infrastructure.common.qt.ui import glass as backdrop, glass_rim
from infrastructure.common.qt.ui.theme import SIMPLE_THEME, Colors, Glass, Rims, ScrollEdge, Shapes, Theme, TileFace

_MENU_FONT_PX = 24
_FOCUS_RING_PX = 3
_FOCUS_RING = f"{_FOCUS_RING_PX}px solid"
_DIALOG_RIM_PX = 2
_DIALOG_PADDING_PX = (14, 24)
_DIALOG_BUTTON_HEIGHT_PX = 60
_CARD_SHADOW_DROP = 8
_CARD_SHADOW_BLUR = 40
_CARD_SHADOW_ALPHA = 200
_FOCUS_GLOW_BLUR = 28
_FOCUS_GLOW_ALPHA = 180
_PANEL_FACE_ACCENT_SHARE = 0.35
_PANEL_FACE_RIM_PX = 2
_PANEL_FACE_RIM = f"{_PANEL_FACE_RIM_PX}px solid"
_PANEL_FACE_RIM_ALPHA = 220
_SLIDER_RAIL_ALPHA = 60
_INK_ON_LIGHT_TILE = "#0B1220"
_LIGHT_TILE_LUMINANCE = 0.6

_CSS_RGBA = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")

_active = SIMPLE_THEME


def use(theme: Theme) -> None:
    global _active
    _active = theme


def colors() -> Colors:
    return _active.colors


def shapes() -> Shapes:
    return _active.shapes


def rounded(radius: float) -> int:
    return _active.shapes.rounded(radius)


def glass() -> Glass | None:
    return _active.glass


def rims() -> Rims | None:
    return _active.rims


def tile_face() -> TileFace:
    return _active.tile_face


def scroll_edge() -> ScrollEdge | None:
    return _active.scroll_edge


def qcolor(color: str, alpha: int | None = None):
    from PyQt6.QtGui import QColor

    css_rgba = _CSS_RGBA.fullmatch(color)
    parsed = QColor(*map(int, css_rgba.groups())) if css_rgba else QColor(color)
    if alpha is not None:
        parsed.setAlpha(alpha)
    return parsed


def with_alpha(color: str, alpha: int) -> str:
    rgb = qcolor(color)
    return f"rgba({rgb.red()}, {rgb.green()}, {rgb.blue()}, {alpha})"


def label(font_px: int, color: str | None = None, *, weight: str = "normal") -> str:
    return (f"font-size: {font_px}px; font-weight: {weight};"
            f" color: {color or colors().text}; background: transparent;")


def _blend(base: str, tint: str, share: float) -> str:
    from PyQt6.QtGui import QColor

    under, over = qcolor(base), qcolor(tint)
    return QColor(*(round(low + (high - low) * share)
                    for low, high in zip(under.getRgb()[:3], over.getRgb()[:3]))).name()


def apply_card_shadow(widget) -> None:
    from PyQt6.QtGui import QColor
    from kasual_kit.drop_shadow import DropShadow

    effect = DropShadow(widget)
    effect.setOffset(0, _CARD_SHADOW_DROP)
    effect.setColor(QColor(0, 0, 0, _CARD_SHADOW_ALPHA))
    effect.setBlurRadius(_CARD_SHADOW_BLUR)
    widget.setGraphicsEffect(effect)


def pill_background() -> str:
    return f"background-color: {colors().chrome}; border-radius: {shapes().pill_radius}px;"


def glassy() -> bool:
    return backdrop.frosting() or backdrop.outlining()


def make_card(width: int):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QWidget

    card = QWidget()
    card.setObjectName("card")
    card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    card.setFixedWidth(width)
    fill = colors().card if glassy() else colors().card_solid
    card.setStyleSheet(
        f"#card {{ background-color: {fill}; border: {colors().card_border};"
        f" border-radius: {shapes().card_radius}px; }}"
    )
    if not glassy():
        apply_card_shadow(card)
    return card


def separator():
    from PyQt6.QtWidgets import QFrame

    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {colors().surface_hi};")
    return line


def _tile(color: str, border: str) -> str:
    return f"""
        QToolButton {{
            font-size: 18px;
            font-weight: bold;
            color: {tile_ink(color)};
            background-color: {color};
            border: {border};
            border-radius: {shapes().tile_radius}px;
            padding: 12px 8px 16px 8px;
        }}
    """


def tile_normal(color: str, *, covered: bool = False) -> str:
    if covered and tile_face() is TileFace.PANEL:
        return _tile("transparent", f"{_PANEL_FACE_RIM} transparent")
    return _tile(_tile_fill(color, chosen=False), _tile_rim(color, chosen=False))


def tile_selected(color: str) -> str:
    return _tile(_tile_fill(color, chosen=True), _tile_rim(color, chosen=True))


def tile_moving(color: str) -> str:
    return _tile(_tile_fill(color, chosen=True), f"3px dashed {tile_ink(color)}")


def tile_is_light(color: str) -> bool:
    return tile_face() is TileFace.SOLID and _relative_luminance(qcolor(color)) >= _LIGHT_TILE_LUMINANCE


def tile_ink(color: str) -> str:
    return _INK_ON_LIGHT_TILE if tile_is_light(color) else colors().text


def _relative_luminance(color) -> float:
    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
    return (0.2126 * linear(color.redF()) + 0.7152 * linear(color.greenF())
            + 0.0722 * linear(color.blueF()))


def _tile_fill(color: str, *, chosen: bool) -> str:
    face = tile_face()
    if face is TileFace.SOLID:
        return color
    if face is TileFace.PANEL:
        panel = colors().card_solid
        return _blend(panel, colors().accent, _PANEL_FACE_ACCENT_SHARE) if chosen else panel
    return "transparent"


def _tile_rim(color: str, *, chosen: bool) -> str:
    face = tile_face()
    if face is TileFace.SOLID:
        return f"{_FOCUS_RING} {tile_ink(color)}" if chosen else "none"
    if face is TileFace.PANEL:
        tone = with_alpha(colors().accent, _PANEL_FACE_RIM_ALPHA) if chosen else colors().surface_hi
        return f"{_PANEL_FACE_RIM} {tone}"
    return "none"


def tile_rim_px() -> int:
    face = tile_face()
    if face is TileFace.SOLID:
        return _FOCUS_RING_PX
    if face is TileFace.PANEL:
        return _PANEL_FACE_RIM_PX
    return 0


@dataclass(frozen=True)
class TileShadow:
    offset_x: int
    offset_y: int
    blur: int
    alpha: int
    color: str = "black"

    def area_around(self, face: QRect) -> QRect:
        return face.adjusted(-self.blur, -self.blur, self.blur, self.blur).translated(self.offset_x, self.offset_y)


def tile_shadow(*, raised: bool) -> TileShadow:
    face = tile_face()
    if face is TileFace.PANEL:
        return TileShadow(offset_x=0, offset_y=2, blur=8, alpha=200)
    if face is TileFace.GLASS:
        return (TileShadow(offset_x=0, offset_y=26, blur=64, alpha=150) if raised
                else TileShadow(offset_x=0, offset_y=8, blur=28, alpha=110))
    return (TileShadow(offset_x=0, offset_y=0, blur=90, alpha=180, color=colors().accent) if raised
            else TileShadow(offset_x=4, offset_y=6, blur=32, alpha=180))


def add_tile(selected: bool) -> str:
    border = colors().accent if selected else colors().outline_idle
    return f"""
        QToolButton {{
            color: {border};
            background-color: transparent;
            border: 3px dashed {border};
            border-radius: {shapes().tile_radius}px;
            padding: 12px 8px 16px 8px;
        }}
    """


def _dialog_button(bg: str, fg: str, hover_bg: str, radius: int, *,
                   focused: bool, border: str | None = None) -> str:
    ring_px = _FOCUS_RING_PX if focused else _DIALOG_RIM_PX
    ring_color = colors().text if focused else border or colors().button_rim
    vertical, horizontal = (padding - (ring_px - _DIALOG_RIM_PX) for padding in _DIALOG_PADDING_PX)
    return f"""
        QPushButton {{
            font-size: 22px;
            font-weight: 600;
            padding: {vertical}px {horizontal}px;
            background-color: {bg};
            color: {fg};
            border-radius: {radius}px;
            border: {ring_px}px solid {ring_color};
        }}
        QPushButton:hover {{ background-color: {hover_bg}; }}
    """


def dialog_primary(radius: int, focused: bool = False) -> str:
    theme_colors = colors()
    return _dialog_button(theme_colors.chosen_face, theme_colors.chosen_ink,
                          theme_colors.chosen_hover, radius, focused=focused)


def dialog_secondary(radius: int, focused: bool = False) -> str:
    theme_colors = colors()
    return _dialog_button(theme_colors.button, theme_colors.text, theme_colors.track, radius,
                          focused=focused)


def dialog_selected(radius: int, focused: bool = False) -> str:
    theme_colors = colors()
    return _dialog_button(theme_colors.button_chosen, theme_colors.text, theme_colors.button_hover, radius,
                          focused=focused, border=theme_colors.accent)


def dialog_disabled(radius: int) -> str:
    theme_colors = colors()
    return _dialog_button(theme_colors.surface_hi, theme_colors.outline_idle,
                          theme_colors.surface_hi, radius, focused=False, border="transparent")


_DIALOG_ROLES = {
    "primary": dialog_primary,
    "secondary": dialog_secondary,
    "selected": dialog_selected,
}


def apply_focus_glow(widget, on: bool) -> None:
    if not on:
        widget.setGraphicsEffect(None)
        return
    from PyQt6.QtGui import QColor
    from kasual_kit.drop_shadow import DropShadow

    glow = DropShadow(widget)
    glow.setOffset(0, 0)
    glow.setBlurRadius(_FOCUS_GLOW_BLUR)
    color = QColor(colors().accent)
    color.setAlpha(_FOCUS_GLOW_ALPHA)
    glow.setColor(color)
    widget.setGraphicsEffect(glow)


def light_rim(widget, radius: int, *, chosen: bool = False, lit: bool = True) -> None:
    rims = _active.rims
    rim = (rims.chosen if chosen else rims.plain) if rims and lit else None
    glass_rim.light(widget, rim, radius)


def style_dialog_button(btn, *, role: str = "primary", focused: bool = False) -> None:
    btn.setMinimumHeight(max(btn.minimumHeight(), _DIALOG_BUTTON_HEIGHT_PX))
    radius = shapes().control(btn.minimumHeight())
    if role == "disabled":
        btn.setStyleSheet(dialog_disabled(radius))
        apply_focus_glow(btn, False)
        light_rim(btn, radius, lit=False)
        return
    btn.setStyleSheet(_DIALOG_ROLES[role](radius, focused))
    apply_focus_glow(btn, focused)
    light_rim(btn, radius, chosen=role != "secondary", lit=not focused)


def _menu_item(background: str, ink: str, border: str, font_px: int, radius: int) -> str:
    return f"""
        QPushButton {{
            font-size: {font_px}px;
            padding: 18px 32px;
            background-color: {background};
            color: {ink};
            border: 2px solid {border};
            border-radius: {radius}px;
            text-align: left;
        }}
    """


def style_menu_item(widget, radius: int, *, selected: bool = False,
                    font_px: int = _MENU_FONT_PX) -> None:
    theme_colors = colors()
    if selected:
        widget.setStyleSheet(_menu_item(theme_colors.chosen_face, theme_colors.chosen_ink,
                                        theme_colors.chosen_rim, font_px, radius))
    else:
        widget.setStyleSheet(_menu_item(theme_colors.menu_item, theme_colors.text,
                                        theme_colors.menu_item_rim, font_px, radius))
    light_rim(widget, radius, chosen=selected)


def tooltip() -> str:
    theme_colors = colors()
    return f"""
        QToolTip {{
            background-color: {theme_colors.card};
            color: {theme_colors.text};
            border: 1px solid {theme_colors.surface_hi};
            border-radius: {shapes().tooltip_radius}px;
            padding: 6px 10px;
            font-size: 15px;
        }}
    """


def slider() -> str:
    theme_colors = colors()
    groove = rounded(4)
    return f"""
        QSlider {{ background: transparent; }}
        QSlider::horizontal {{ min-height: 24px; }}
        QSlider::groove:horizontal {{ height: 8px; border-radius: {groove}px; }}
        QSlider::sub-page:horizontal {{ background: {theme_colors.accent}; border-radius: {groove}px; }}
        QSlider::add-page:horizontal  {{ background: {with_alpha(theme_colors.text, _SLIDER_RAIL_ALPHA)}; border-radius: {groove}px; }}
        QSlider::handle:horizontal {{
            width: 22px; height: 22px; margin: -7px 0; background: {theme_colors.text};
            border-radius: {rounded(11)}px;
        }}
    """


def flat_scrollbar() -> str:
    theme_colors = colors()
    return f"""
        QScrollArea {{ background: transparent; border: none; }}
        QScrollBar:vertical {{
            background: {theme_colors.card};
            width: 10px;
            margin: 0;
            border: none;
            border-radius: {rounded(5)}px;
        }}
        QScrollBar::handle:vertical {{
            background: {theme_colors.track};
            min-height: 30px;
            border: none;
            border-radius: {rounded(5)}px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0; border: none; background: none;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
        }}
    """
