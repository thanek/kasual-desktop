"""Single application tile displayed on the desktop tile bar."""

import qtawesome as qta
from PyQt6.QtCore import (Qt, QRect, QSize, QPoint,
                          QPropertyAnimation, QVariantAnimation,
                          QSequentialAnimationGroup, QPauseAnimation,
                          pyqtSignal)
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtWidgets import QWidget, QToolButton, QLabel

from infrastructure.common.qt.desktop.glass_tile import GlassTile
from infrastructure.common.qt.desktop.tile_button import TileButton
from infrastructure.common.qt.icons import fitted_icon, resolve_app_icon, tile_artwork
from infrastructure.common.qt.ui import effects, styles
from infrastructure.common.qt.ui.hover import HoverReporting
from infrastructure.common.qt.ui.glass_pane import glass_drawn_in_qt
from infrastructure.common.qt.ui.scenery import Scenery
from infrastructure.common.qt.ui.styles import TileShadow
from infrastructure.common.qt.ui.theme import TileFace

SELECTED_SCALE = 1.20
TILE_W        = 198
TILE_H        = round(TILE_W * 3 / 2)
TILE_SEL_W    = round(TILE_W * SELECTED_SCALE)
TILE_SEL_H    = round(TILE_H * SELECTED_SCALE)
ICON_SIZE     = 123
ICON_SIZE_SEL = round(ICON_SIZE * SELECTED_SCALE)
BAR_W_RATIO   = 0.7
BAR_H         = 8
BAR_MARGIN    = 12
BADGE_SIZE    = 30
BADGE_GLYPH   = 18
BADGE_MARGIN  = 10
BADGE_SCRIM   = "rgba(0, 0, 0, 0.55)"
BADGE_INK     = "#ffffff"

MARQUEE_MS_PER_PX = 30    # scroll speed
MARQUEE_PAUSE_MS  = 900   # hold at each end before reversing

_FALLBACK_GLYPH = "fa5s.desktop"


class AppTile(HoverReporting, QWidget):
    """Single application tile."""

    clicked       = pyqtSignal()
    right_clicked = pyqtSignal()

    def __init__(self, name: str, icon_name: str, color: str, qicon=None, full_name: str | None = None,
                 scenery: Scenery | None = None, parent=None):
        super().__init__(parent)
        self._color = color
        self._btn = TileButton(self)
        self._btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self._glyph: str | None = None
        artwork = tile_artwork(qicon)
        if artwork is not None:
            self._btn.show_artwork(artwork)
        elif qicon is not None and not qicon.isNull():
            self._btn.setIcon(fitted_icon(qicon, ICON_SIZE_SEL))
        else:
            self._glyph = _known_glyph(icon_name)
            self._show_glyph()
        self._glass = self._pane_of_glass(scenery)
        self._name = name
        self._btn.setText(name)
        self._btn.setStyleSheet(styles.tile_normal(color))
        self._btn.tint_backdrop_like(color)
        self._btn.clicked.connect(self.clicked)

        self._full_name   = full_name if full_name is not None else name
        self._is_selected = False
        self._scale_t    = 0.0   # 0=normal, 1=selected; drives button+icon size together
        self._scale_anim: QVariantAnimation | None          = None
        self._marquee_seq: QSequentialAnimationGroup | None = None
        self._marquee_clip = QWidget(self)
        self._marquee_clip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._marquee_clip.hide()
        self._marquee_lbl = QLabel(self._marquee_clip)
        self._marquee_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._closing = False
        self._running = False
        self._status_bar = QLabel(self)
        self._status_bar.hide()
        self._origin_badge: QLabel | None = None

        self.setFixedSize(TILE_SEL_W, TILE_SEL_H)
        self._refit(TILE_W, TILE_H, ICON_SIZE)
        if not self.casts_shadow:
            self._shade_the_icon()

    # ── Public API ──────────────────────────────────────────────────────────

    def click(self) -> None:
        self._btn.click()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit()
        else:
            super().mousePressEvent(event)

    def set_selected(self, selected: bool) -> None:
        if selected == self._is_selected:
            return
        self._is_selected = selected
        self._btn.show_cover_title(selected)
        self._btn.set_drifting(selected)
        if selected:
            self._btn.setStyleSheet(styles.tile_selected(self._color))
            self._animate_scale(to_selected=True)   # marquee starts once grow finishes
        else:
            self._stop_marquee()
            self._btn.setStyleSheet(styles.tile_normal(self._color))
            self._animate_scale(to_selected=False)

    @property
    def pliable_part(self) -> QWidget:
        return self if self.casts_shadow else self._btn

    @property
    def casts_shadow(self) -> bool:
        return styles.tile_face() is not TileFace.ICON or self._btn.has_opaque_cover

    def shadow(self) -> TileShadow:
        return styles.tile_shadow(raised=self._is_selected)

    def face_area(self) -> QRect:
        rim = self._see_through_rim()
        return self._btn.geometry().adjusted(rim, rim, -rim, -rim).translated(self.pos())

    def full_face_size(self) -> QSize:
        rim = self._see_through_rim()
        width, height = (TILE_SEL_W, TILE_SEL_H) if self._is_selected else (TILE_W, TILE_H)
        return QSize(width - 2 * rim, height - 2 * rim)

    def face_radius(self) -> int:
        return max(0, styles.shapes().tile_radius - self._see_through_rim())

    def shadow_area(self) -> QRect:
        return self.shadow().area_around(self.face_area())

    def set_moving(self, moving: bool) -> None:
        """Toggle the move-mode cue on this (selected) tile's button."""
        self._btn.setStyleSheet(
            styles.tile_moving(self._color) if moving else styles.tile_selected(self._color)
        )

    def set_color(self, color: str) -> None:
        self._color = color
        style = styles.tile_selected if self._is_selected else styles.tile_normal
        self._btn.setStyleSheet(style(color))
        self._btn.tint_backdrop_like(color)
        self._show_glyph()
        if self._glass is not None:
            self._glass.set_color(color)

    def painted_color(self) -> str:
        return self._btn.palette().color(self._btn.backgroundRole()).name()

    def set_running(self, running: bool) -> None:
        if running == self._running:
            return
        self._running = running
        if not running:
            self._closing = False
            self._status_bar.setGraphicsEffect(None)
            self._status_bar.hide()
        elif not self._closing:
            self._show_status_bar(styles.colors().running)

    def show_origin(self, glyph: str) -> None:
        badge = QLabel(self)
        badge.setFixedSize(BADGE_SIZE, BADGE_SIZE)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        badge.setStyleSheet(
            f"background-color: {BADGE_SCRIM}; border-radius: {styles.rounded(BADGE_SIZE / 2)}px;")
        badge.setPixmap(qta.icon(glyph, color=BADGE_INK).pixmap(BADGE_GLYPH, BADGE_GLYPH))
        self._origin_badge = badge
        self._place_origin_badge()
        badge.show()

    def set_closing(self) -> None:
        self._closing = True
        self._running = True
        self._show_status_bar(styles.colors().stopping)

    def is_closing(self) -> bool:
        return self._closing

    # ── Private helpers ─────────────────────────────────────────────────────

    def _pane_of_glass(self, scenery: Scenery | None) -> GlassTile | None:
        if not glass_drawn_in_qt(scenery) or self._btn.has_opaque_cover:
            return None
        pane = GlassTile(scenery, self._color, self)
        pane.lower()
        return pane

    def _see_through_rim(self) -> int:
        rim_shows = styles.tile_face() is not TileFace.ICON or self._is_selected
        return 0 if rim_shows else styles.tile_rim_px()

    def _shade_the_icon(self) -> None:
        shadow = styles.tile_shadow(raised=False)
        styles.apply_card_shadow(self, offset_x=shadow.offset_x, offset_y=shadow.offset_y,
                                 blur=shadow.blur, alpha=shadow.alpha)

    def _repaint_shadow(self) -> None:
        ground = self.parentWidget()
        if ground is not None and self.casts_shadow:
            for raised in (False, True):
                ground.update(styles.tile_shadow(raised=raised).area_around(self.geometry()))

    def _show_glyph(self) -> None:
        if self._glyph is not None:
            self._btn.setIcon(qta.icon(self._glyph, color=styles.tile_ink(self._color)))

    def _refit(self, w: int, h: int, icon: int) -> None:
        ox = (TILE_SEL_W - w) // 2
        oy = (TILE_SEL_H - h) // 2
        self._btn.move(ox, oy)
        self._btn.setFixedSize(w, h)
        self._btn.setIconSize(QSize(icon, icon))
        if self._glass is not None:
            self._glass.setGeometry(self._btn.geometry())
        bar_w = round(w * BAR_W_RATIO)
        self._status_bar.setFixedSize(bar_w, BAR_H)
        self._status_bar.move(ox + (w - bar_w) // 2, oy + h - BAR_H - BAR_MARGIN)
        self._place_origin_badge()

    def _place_origin_badge(self) -> None:
        if self._origin_badge is not None:
            corner = self._btn.geometry().topLeft()
            self._origin_badge.move(corner.x() + BADGE_MARGIN, corner.y() + BADGE_MARGIN)
            self._origin_badge.raise_()

    def _animate_scale(self, to_selected: bool) -> None:
        target = 1.0 if to_selected else 0.0
        if self._scale_anim is not None:
            self._scale_anim.stop()
        anim = _growth(self, self._scale_t, target)
        anim.valueChanged.connect(self._apply_scale)
        if to_selected:
            anim.finished.connect(self._start_marquee)
        anim.start()
        self._scale_anim = anim

    def _apply_scale(self, t) -> None:
        self._scale_t = float(t)
        w    = round(TILE_W    + (TILE_SEL_W    - TILE_W)    * self._scale_t)
        h    = round(TILE_H    + (TILE_SEL_H    - TILE_H)    * self._scale_t)
        icon = round(ICON_SIZE + (ICON_SIZE_SEL - ICON_SIZE) * self._scale_t)
        self._refit(w, h, icon)
        self._repaint_shadow()
        if self._glass is not None:
            self._glass.set_lift(self._scale_t)

    def _show_status_bar(self, color: str) -> None:
        self._status_bar.setStyleSheet(
            f"background-color: {color}; border-radius: {styles.rounded(BAR_H / 2)}px; border: 1px solid {styles.colors().backdrop};"
        )
        styles.apply_card_shadow(self._status_bar, offset_x=0, offset_y=0, blur=12, alpha=140, color=color)
        self._status_bar.show()

    def _start_marquee(self) -> None:
        # A deselect mid-grow stops the animation that calls this, but bail anyway.
        if not self._is_selected:
            return
        font = QFont()
        font.setPixelSize(18)
        font.setBold(True)
        fm = QFontMetrics(font)
        text_h = fm.height()

        clip_x = 4
        clip_w = TILE_SEL_W - 8
        self._marquee_clip.setGeometry(clip_x, self._title_top(text_h), clip_w, text_h)

        self._marquee_lbl.setFont(font)
        self._marquee_lbl.setStyleSheet(f"color: {styles.tile_ink(self._color)}; background: transparent;")
        self._marquee_lbl.setText(self._full_name)

        text_w    = fm.horizontalAdvance(self._full_name) + 16
        max_scroll = text_w - clip_w
        self._marquee_lbl.setFixedSize(max(text_w, clip_w), text_h)
        if max_scroll <= 0:
            return

        self._marquee_lbl.move(0, 0)
        self._btn.setText(" ")
        self._marquee_clip.show()
        if self._marquee_seq is not None:
            self._marquee_seq.stop()

        dur = max_scroll * MARQUEE_MS_PER_PX
        seq = QSequentialAnimationGroup(self)
        seq.addAnimation(self._pos_anim(0, -max_scroll, dur))
        seq.addAnimation(QPauseAnimation(MARQUEE_PAUSE_MS))
        seq.addAnimation(self._pos_anim(-max_scroll, 0, dur))
        seq.addAnimation(QPauseAnimation(MARQUEE_PAUSE_MS))
        seq.setLoopCount(-1)
        seq.start()
        self._marquee_seq = seq

    def _title_top(self, text_h: int) -> int:
        return self._btn.title_top(QSize(TILE_SEL_W, TILE_SEL_H), ICON_SIZE_SEL, text_h)

    def _stop_marquee(self) -> None:
        if self._marquee_seq is not None:
            self._marquee_seq.stop()
            self._marquee_seq = None
        self._marquee_clip.hide()
        self._btn.setText(self._name)

    def _pos_anim(self, x0: int, x1: int, dur: int) -> QPropertyAnimation:
        anim = QPropertyAnimation(self._marquee_lbl, b"pos")
        anim.setStartValue(QPoint(x0, 0))
        anim.setEndValue(QPoint(x1, 0))
        anim.setDuration(dur)
        return anim


def tile_for_app(app, scenery: Scenery | None) -> AppTile:
    return AppTile(name=app.name, icon_name=app.icon or _FALLBACK_GLYPH, color=app.color,
                   qicon=resolve_app_icon(app), scenery=scenery)


def _growth(tile: QWidget, start: float, target: float) -> QVariantAnimation:
    growth = effects.worn().tile_growth
    anim = QVariantAnimation(tile)
    anim.setStartValue(start)
    anim.setEndValue(target)
    anim.setDuration(growth.duration_ms)
    anim.setEasingCurve(growth.curve)
    return anim


def _known_glyph(icon_name: str) -> str:
    try:
        qta.icon(icon_name)
    except Exception:
        return _FALLBACK_GLYPH
    return icon_name


class AddTile(HoverReporting, QWidget):
    """The synthetic ``[＋]`` "Add app" tile that ends the pinned section —
    deliberately unlike a real app tile, so it never reads as one."""

    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._btn = QToolButton(self)
        self._btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._btn.setStyleSheet(styles.add_tile(selected=False))
        self._btn.clicked.connect(self.clicked)

        self._is_selected = False
        self._scale_t     = 0.0
        self._scale_anim: QVariantAnimation | None = None

        self.setFixedSize(TILE_SEL_W, TILE_SEL_H)
        self._refit(TILE_W, TILE_H, ICON_SIZE)
        self._apply_icon(selected=False)

    def click(self) -> None:
        self._btn.click()

    def set_selected(self, selected: bool) -> None:
        if selected == self._is_selected:
            return
        self._is_selected = selected
        self._btn.setStyleSheet(styles.add_tile(selected=selected))
        self._apply_icon(selected=selected)
        self._animate_scale(to_selected=selected)

    @property
    def pliable_part(self) -> QWidget:
        return self

    def _apply_icon(self, selected: bool) -> None:
        color = styles.colors().accent if selected else styles.colors().outline_idle
        self._btn.setIcon(qta.icon("fa5s.plus-circle", color=styles.qcolor(color)))

    def _refit(self, w: int, h: int, icon: int) -> None:
        ox = (TILE_SEL_W - w) // 2
        oy = (TILE_SEL_H - h) // 2
        self._btn.move(ox, oy)
        self._btn.setFixedSize(w, h)
        self._btn.setIconSize(QSize(icon, icon))

    def _animate_scale(self, to_selected: bool) -> None:
        target = 1.0 if to_selected else 0.0
        if self._scale_anim is not None:
            self._scale_anim.stop()
        anim = _growth(self, self._scale_t, target)
        anim.valueChanged.connect(self._apply_scale)
        anim.start()
        self._scale_anim = anim

    def _apply_scale(self, t) -> None:
        self._scale_t = float(t)
        w    = round(TILE_W    + (TILE_SEL_W    - TILE_W)    * self._scale_t)
        h    = round(TILE_H    + (TILE_SEL_H    - TILE_H)    * self._scale_t)
        icon = round(ICON_SIZE + (ICON_SIZE_SEL - ICON_SIZE) * self._scale_t)
        self._refit(w, h, icon)
