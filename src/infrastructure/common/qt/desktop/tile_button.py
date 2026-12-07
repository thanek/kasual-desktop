"""A tile's face: an icon over its own blurred backdrop, a header with the title below, or a full cover."""

from PyQt6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import (QGraphicsBlurEffect, QGraphicsScene, QStyle, QStyleOptionToolButton,
                             QStylePainter, QToolButton)

from infrastructure.common.qt.ui import styles

TITLE_GAP = 6
_TITLE_SIDE_MARGIN = 8
_COVER_TITLE_BOTTOM_MARGIN = 18
_SCRIM_SHARE_OF_HEIGHT = 0.45
_SCRIM_ALPHA = 200
BACKDROP_TILT_DEGREES = -45
BACKDROP_ICON_SHARE_OF_HEIGHT = 1.7
BACKDROP_BLUR_RADIUS = 30
BACKDROP_OPACITY = 0.7
MONOCHROME_SHADE_DARKER_PERCENT = 170
COLORFUL_ICON_MIN_SATURATION = 0.25
_COLOR_PROBE = QSize(32, 32)
_OPAQUE_ALPHA = 128


class TileButton(QToolButton):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._artwork: QPixmap | None = None
        self._cover_title_shown = False
        self._shade: QColor | None = None
        self._backdrop: tuple[tuple, QPixmap] | None = None
        self._colorful: tuple[int, bool] | None = None

    @property
    def has_artwork(self) -> bool:
        return self._artwork is not None

    @property
    def has_cover(self) -> bool:
        return self._artwork is not None and self._artwork.height() > self._artwork.width()

    def show_artwork(self, artwork: QPixmap) -> None:
        self._artwork = artwork
        self.update()

    def shade_backdrop_like(self, tile_color: str) -> None:
        self._shade = QColor(tile_color).darker(MONOCHROME_SHADE_DARKER_PERCENT)
        self.update()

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
            self._paint_icon_backdrop(painter)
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

    def _paint_icon_backdrop(self, painter: QPainter) -> None:
        if self.icon().isNull():
            return
        frame = self._frame()
        backdrop = self._icon_backdrop()
        painter.save()
        painter.setClipPath(_rounded(frame))
        painter.setOpacity(BACKDROP_OPACITY)
        painter.drawPixmap(frame, backdrop, QRectF(backdrop.rect()))
        painter.restore()

    def _icon_backdrop(self) -> QPixmap:
        shade = None if self.has_colorful_icon else self._shade
        key = (self.icon().cacheKey(), shade.rgba() if shade is not None else None)
        if self._backdrop is None or self._backdrop[0] != key:
            self._backdrop = key, _tilted_blurred_icon(self.icon(), self.size(), shade)
        return self._backdrop[1]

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
        painter.setPen(QColor(styles.colors().text))
        painter.drawText(title, Qt.AlignmentFlag.AlignCenter,
                         metrics.elidedText(self.text(), Qt.TextElideMode.ElideMiddle, title.width()))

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
    image = icon.pixmap(_COLOR_PROBE).toImage()
    saturations = [color.hsvSaturationF()
                   for x in range(image.width()) for y in range(image.height())
                   for color in [image.pixelColor(x, y)] if color.alpha() >= _OPAQUE_ALPHA]
    return bool(saturations) and sum(saturations) / len(saturations) >= COLORFUL_ICON_MIN_SATURATION


def _tilted_blurred_icon(icon: QIcon, size: QSize, shade: QColor | None) -> QPixmap:
    side = round(size.height() * BACKDROP_ICON_SHARE_OF_HEIGHT)
    canvas = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.translate(QPointF(size.width() / 2, size.height() / 2))
    painter.rotate(BACKDROP_TILT_DEGREES)
    painter.drawPixmap(QRectF(-side / 2, -side / 2, side, side), icon.pixmap(QSize(side, side)),
                       QRectF())
    if shade is not None:
        painter.resetTransform()
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(canvas.rect(), shade)
    painter.end()
    return _blurred(canvas)


def _blurred(image: QImage) -> QPixmap:
    scene = QGraphicsScene()
    item = scene.addPixmap(QPixmap.fromImage(image))
    blur = QGraphicsBlurEffect()
    blur.setBlurRadius(BACKDROP_BLUR_RADIUS)
    blur.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(blur)
    result = QImage(image.size(), QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    scene.render(painter, QRectF(result.rect()), QRectF(image.rect()))
    painter.end()
    return QPixmap.fromImage(result)


def _cropped_to_fill(source: QRectF, target: QRectF) -> QRectF:
    scale = max(target.width() / source.width(), target.height() / source.height())
    width, height = target.width() / scale, target.height() / scale
    return QRectF(source.left() + (source.width() - width) / 2,
                  source.top() + (source.height() - height) / 2, width, height)
