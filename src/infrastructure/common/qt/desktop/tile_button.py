"""A tile's face: an icon over orbs drifting in its colours, a header with the title below, or a full cover."""

import random
import time

from PyQt6.QtCore import QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QStyle, QStyleOptionToolButton, QStylePainter, QToolButton

from domain.appearance.palette import Rgb
from domain.appearance.wandering_tempo import WanderingTempo
from infrastructure.common.qt.desktop.color_orbs import Orb, orbs_blend, orbs_from, paint_orbs
from infrastructure.common.qt.desktop.status_light import ROOM_FROM_BOTTOM
from infrastructure.common.qt.ui import styles

TITLE_GAP = 6
_TITLE_SIDE_MARGIN = 8
_COVER_TITLE_BOTTOM_MARGIN = ROOM_FROM_BOTTOM + TITLE_GAP
_SCRIM_SHARE_OF_HEIGHT = 0.45
_SCRIM_ALPHA = 200
ORBS_OPACITY = 0.8
ORB_FRAME_MS = 33
_TILE_COLOR_SPREAD_PERCENT = 140
COLORFUL_ICON_MIN_SATURATION = 0.25
_COLOR_PROBE = QSize(32, 32)
_OPAQUE_ALPHA = 128
_BLACK = QColor("#000000")


class TileButton(QToolButton):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._artwork: QPixmap | None = None
        self._cover_title_shown = False
        self._tile_color: QColor | None = None
        self._orbs: tuple[tuple, tuple[Orb, ...]] | None = None
        self._still_orbs: tuple[tuple, QPixmap] | None = None
        self._colorful: tuple[int, bool] | None = None
        self._drift = QTimer(self)
        self._drift.setInterval(ORB_FRAME_MS)
        self._drift.timeout.connect(self.update)
        self._drifting_wanted = False
        self._drift_tempo = WanderingTempo(random.Random())
        self._drifted_real_s = 0.0
        self._drift_resumed_at = 0.0

    @property
    def has_artwork(self) -> bool:
        return self._artwork is not None

    @property
    def has_cover(self) -> bool:
        return self._artwork is not None and self._artwork.height() > self._artwork.width()

    @property
    def has_opaque_cover(self) -> bool:
        return self.has_cover and not self._artwork.hasAlphaChannel()

    def show_artwork(self, artwork: QPixmap) -> None:
        self._artwork = artwork
        self.update()

    def tint_backdrop_like(self, tile_color: str) -> None:
        self._tile_color = QColor(tile_color)
        self.update()

    @property
    def shows_orbs(self) -> bool:
        return self._artwork is None and not self.icon().isNull() and not self._stays_black

    @property
    def _stays_black(self) -> bool:
        return self._tile_color == _BLACK and not self.has_colorful_icon

    @property
    def has_colorful_icon(self) -> bool:
        if self.icon().isNull():
            return False
        icon_key = self.icon().cacheKey()
        if self._colorful is None or self._colorful[0] != icon_key:
            self._colorful = icon_key, _is_colorful(self.icon())
        return self._colorful[1]

    def show_cover_title(self, shown: bool) -> None:
        self._cover_title_shown = shown
        self.update()

    def artwork_height(self, button_width: int) -> int:
        frame_width = button_width - 2 * styles.tile_rim_px()
        return round(frame_width * self._artwork.height() / self._artwork.width())

    def title_top(self, button: QSize, icon_px: int, text_height: int) -> int:
        if self.has_cover:
            return button.height() - _COVER_TITLE_BOTTOM_MARGIN - text_height
        if self.has_artwork:
            banner = self.artwork_height(button.width())
            return banner + (button.height() - banner - text_height) // 2
        return self._icon_top(button, icon_px, text_height) + icon_px + TITLE_GAP

    @staticmethod
    def _icon_top(button: QSize, icon_px: int, text_height: int) -> int:
        return (button.height() - icon_px - TITLE_GAP - text_height) // 2

    def set_drifting(self, drifting: bool) -> None:
        self._drifting_wanted = drifting
        if drifting:
            self._resume_drift()
        else:
            self._pause_drift()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._resume_drift()

    def hideEvent(self, event) -> None:
        self._pause_drift()
        super().hideEvent(event)

    def _resume_drift(self) -> None:
        can_drift = self._drifting_wanted and self.shows_orbs and self.isVisible()
        if can_drift and not self._drift.isActive():
            self._drift_resumed_at = time.monotonic()
            self._drift.start()

    def _pause_drift(self) -> None:
        if self._drift.isActive():
            self._drifted_real_s = self._drift_real_seconds()
            self._drift.stop()

    def _drift_seconds(self) -> float:
        return self._drift_tempo.progress_at(self._drift_real_seconds())

    def _drift_real_seconds(self) -> float:
        if not self._drift.isActive():
            return self._drifted_real_s
        return self._drifted_real_s + time.monotonic() - self._drift_resumed_at

    def paintEvent(self, event) -> None:
        self._paint_panel()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.has_cover:
            self._paint_cover(painter)
            return
        if self.has_artwork:
            self._paint_banner(painter)
        else:
            self._paint_orbs(painter)
            self._paint_icon(painter)
        self._paint_title(painter)

    def _paint_panel(self) -> None:
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.text = ""
        option.icon = QIcon()
        QStylePainter(self).drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)

    def _paint_icon(self, painter: QPainter) -> None:
        icon_px = self.iconSize().height()
        top = self._icon_top(self.size(), icon_px, self.fontMetrics().height())
        self.icon().paint(painter, QRect((self.width() - icon_px) // 2, top, icon_px, icon_px))

    def _paint_orbs(self, painter: QPainter) -> None:
        if not self.shows_orbs:
            return
        if self._drift.isActive():
            self._paint_moving_orbs(painter)
            return
        painter.save()
        painter.setCompositionMode(orbs_blend(self._on_light_tile))
        painter.drawPixmap(0, 0, self._picture_of_still_orbs())
        painter.restore()

    def _paint_moving_orbs(self, painter: QPainter) -> None:
        frame = self._frame()
        painter.save()
        painter.setClipPath(_rounded(frame))
        painter.setOpacity(ORBS_OPACITY)
        paint_orbs(painter, frame, self._icon_orbs(), self._drift_seconds(), on_light=self._on_light_tile)
        painter.restore()

    def _picture_of_still_orbs(self) -> QPixmap:
        ratio = self.devicePixelRatioF()
        key = (self._icon_orbs(), self._drift_seconds(), self.size(), ratio, self._on_light_tile)
        if self._still_orbs is None or self._still_orbs[0] != key:
            picture = QPixmap(self.size() * ratio)
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.GlobalColor.transparent)
            painter = QPainter(picture)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._paint_moving_orbs(painter)
            painter.end()
            self._still_orbs = key, picture
        return self._still_orbs[1]

    def _icon_orbs(self) -> tuple[Orb, ...]:
        tile_color = None if self.has_colorful_icon else self._tile_color
        key = (self.icon().cacheKey(), tile_color.rgba() if tile_color is not None else None)
        if self._orbs is None or self._orbs[0] != key:
            pixels = _shades_of(tile_color) if tile_color is not None else _opaque_pixels(self.icon())
            self._orbs = key, orbs_from(pixels, seed=self.icon().cacheKey())
        return self._orbs[1]

    def _paint_banner(self, painter: QPainter) -> None:
        frame = self._frame()
        painter.save()
        painter.setClipPath(_rounded(frame))
        banner = QRectF(frame.left(), frame.top(), frame.width(), self.artwork_height(self.width()))
        painter.drawPixmap(banner, self._artwork, QRectF(self._artwork.rect()))
        painter.restore()

    def _paint_cover(self, painter: QPainter) -> None:
        frame = self._frame()
        painter.setClipPath(_rounded(frame))
        painter.drawPixmap(frame, self._artwork, _cropped_to_fill(QRectF(self._artwork.rect()), frame))
        if self._cover_title_shown:
            _paint_scrim(painter, frame)
            self._paint_title(painter)

    def _paint_title(self, painter: QPainter) -> None:
        if not self.text().strip():
            return
        metrics = self.fontMetrics()
        top = self.title_top(self.size(), self.iconSize().height(), metrics.height())
        title = QRect(_TITLE_SIDE_MARGIN, top, self.width() - 2 * _TITLE_SIDE_MARGIN, metrics.height())
        painter.setFont(self.font())
        painter.setPen(QColor(self._title_ink()))
        painter.drawText(title, Qt.AlignmentFlag.AlignCenter,
                         metrics.elidedText(self.text(), Qt.TextElideMode.ElideMiddle, title.width()))

    def _title_ink(self) -> str:
        if self.has_cover or self._tile_color is None:
            return styles.colors().text
        return styles.tile_ink(self._tile_color.name())

    @property
    def _on_light_tile(self) -> bool:
        return self._tile_color is not None and styles.tile_is_light(self._tile_color.name())

    def _frame(self) -> QRectF:
        rim = styles.tile_rim_px()
        return QRectF(self.rect()).adjusted(rim, rim, -rim, -rim)


def _rounded(frame: QRectF) -> QPainterPath:
    radius = max(0, styles.shapes().tile_radius - styles.tile_rim_px())
    path = QPainterPath()
    path.addRoundedRect(frame, radius, radius)
    return path


def _paint_scrim(painter: QPainter, frame: QRectF) -> None:
    scrim_top = frame.bottom() - frame.height() * _SCRIM_SHARE_OF_HEIGHT
    scrim = QLinearGradient(0, scrim_top, 0, frame.bottom())
    scrim.setColorAt(0, QColor(0, 0, 0, 0))
    scrim.setColorAt(1, QColor(0, 0, 0, _SCRIM_ALPHA))
    painter.save()
    painter.setClipPath(_rounded(frame))
    painter.fillRect(QRectF(frame.left(), scrim_top, frame.width(), frame.bottom() - scrim_top), scrim)
    painter.restore()


def _is_colorful(icon: QIcon) -> bool:
    saturations = [QColor(*pixel).hsvSaturationF() for pixel in _opaque_pixels(icon)]
    return bool(saturations) and sum(saturations) / len(saturations) >= COLORFUL_ICON_MIN_SATURATION


def _opaque_pixels(icon: QIcon) -> list[Rgb]:
    image = icon.pixmap(_COLOR_PROBE).toImage()
    return [(color.red(), color.green(), color.blue())
            for x in range(image.width()) for y in range(image.height())
            for color in [image.pixelColor(x, y)] if color.alpha() >= _OPAQUE_ALPHA]


def _shades_of(tile_color: QColor) -> list[Rgb]:
    shades = (tile_color.lighter(_TILE_COLOR_SPREAD_PERCENT), tile_color,
              tile_color.darker(_TILE_COLOR_SPREAD_PERCENT))
    return [(shade.red(), shade.green(), shade.blue()) for shade in shades]


def _cropped_to_fill(source: QRectF, target: QRectF) -> QRectF:
    scale = max(target.width() / source.width(), target.height() / source.height())
    width, height = target.width() / scale, target.height() / scale
    return QRectF(source.left() + (source.width() - width) / 2,
                  source.top() + (source.height() - height) / 2, width, height)
