"""IMAGE mode — fullscreen image display with zoom, pan and rotation."""

import threading
from pathlib import Path
from urllib.request import urlopen

from PyQt6.QtCore import Qt, QBuffer, QIODeviceBase, QPoint, QRect, QSize, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImageReader, QPainter, QPixmap, QTransform
from PyQt6.QtWidgets import QApplication, QWidget

from screen_title import ScreenTitle


_PAN_SPEED = 12.0
_ZOOM_SPEED = 0.015
_LARGEST_IN_SCREENS = 4
_SMALLEST_SHARE_OF_OPENED = 0.25
_ACTUAL_SIZE = 1.0


class ImageMode(QWidget):
    _ZOOM_STEP = 1.2
    _image_ready = pyqtSignal(bytes)

    def __init__(self, source: 'Path | str'):
        super().__init__()
        self._listener = None
        self._loading = False
        self._shrunk = QPixmap()

        if isinstance(source, Path):
            self._load_pixmap(source)
        else:
            self._pixmap = QPixmap()
            self._zoom = 1.0
            self._initial_zoom = 1.0
            self._max_zoom = 1.0
            self._offset_x = 0.0
            self._offset_y = 0.0
            self._loading = True
            self._image_ready.connect(self._on_image_data)
            threading.Thread(target=self._fetch_url, args=(source,), daemon=True).start()

        self._title = ScreenTitle(self)
        self._title.changed.connect(self.update)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _fetch_url(self, url: str) -> None:
        try:
            with urlopen(url, timeout=15) as resp:
                data = resp.read()
            self._image_ready.emit(data)
        except Exception:
            self._image_ready.emit(b"")

    def _on_image_data(self, data: bytes) -> None:
        self._loading = False
        if data:
            buf = QBuffer()
            buf.setData(data)
            buf.open(QIODeviceBase.OpenModeFlag.ReadOnly)
            reader = QImageReader(buf)
            reader.setAutoTransform(True)
            pix = QPixmap.fromImage(reader.read())
            if not pix.isNull():
                self._pixmap = pix
                self._fit_to_screen()
        self.update()

    def show_title(self, name: str) -> None:
        self._title.show(name)

    def set_listener(self, listener) -> None:
        self._listener = listener

    def handle_key(self, key: int) -> bool:
        if key == Qt.Key.Key_Escape:
            if self._is_zoomed():
                self._reset_view()
                return True
            return False
        if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_BracketRight):
            self._zoom_by(self._ZOOM_STEP)
            return True
        if key in (Qt.Key.Key_Minus, Qt.Key.Key_BracketLeft):
            self._zoom_by(1.0 / self._ZOOM_STEP)
            return True
        if key == Qt.Key.Key_R:
            self._rotate_cw()
            return True
        return False

    # ------------------------------------------------------------------ image

    def _load_pixmap(self, path: Path) -> None:
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        self._pixmap = QPixmap.fromImage(reader.read())
        self._fit_to_screen()

    def _fit_to_screen(self) -> None:
        self._shrunk = QPixmap()
        screen = QApplication.primaryScreen().size()
        filling_the_screen = min(screen.width() / max(1, self._pixmap.width()),
                                 screen.height() / max(1, self._pixmap.height()))
        self._zoom = self._initial_zoom = min(filling_the_screen, _ACTUAL_SIZE)
        self._max_zoom = max(filling_the_screen * _LARGEST_IN_SCREENS, _ACTUAL_SIZE)
        self._offset_x = 0.0
        self._offset_y = 0.0

    def _rotate_cw(self) -> None:
        self._pixmap = self._pixmap.transformed(QTransform().rotate(90))
        self._fit_to_screen()
        self.update()

    # ------------------------------------------------------------------ zoom / pan

    def _is_zoomed(self) -> bool:
        return abs(self._zoom - self._initial_zoom) > 1e-6 or bool(self._offset_x) or bool(self._offset_y)

    def _reset_view(self) -> None:
        self._zoom = self._initial_zoom
        self._offset_x = 0.0
        self._offset_y = 0.0
        self.update()

    def _zoom_by(self, wanted_factor: float) -> None:
        min_zoom = self._initial_zoom * _SMALLEST_SHARE_OF_OPENED
        zoom = max(min_zoom, min(self._max_zoom, self._zoom * wanted_factor))
        if zoom == self._zoom:
            return
        factor = zoom / self._zoom
        self._offset_x *= factor
        self._offset_y *= factor
        self._zoom = zoom
        self._clamp_offset()
        self.update()

    def _clamp_offset(self) -> None:
        max_x = max(0.0, (self._pixmap.width() * self._zoom - self.width()) / 2)
        max_y = max(0.0, (self._pixmap.height() * self._zoom - self.height()) / 2)
        self._offset_x = max(-max_x, min(max_x, self._offset_x))
        self._offset_y = max(-max_y, min(max_y, self._offset_y))

    def _tick(self) -> None:
        if self._listener is None or self._loading:
            return
        sx, sy = self._listener.stick
        ly = self._listener.left_y
        changed = False
        if sx != 0.0 or sy != 0.0:
            self._offset_x -= sx * _PAN_SPEED
            self._offset_y -= sy * _PAN_SPEED
            self._clamp_offset()
            changed = True
        if ly != 0.0:
            self._zoom_by(1.0 - ly * _ZOOM_SPEED)
            changed = True
        if changed:
            self.update()

    # ------------------------------------------------------------------ paint

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._loading:
            painter.setPen(QColor(100, 100, 100))
            f = QFont()
            f.setPointSize(20)
            painter.setFont(f)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "…")
            return
        if self._pixmap.isNull():
            return
        self._paint_picture(painter, self.devicePixelRatioF())
        self._title.paint(painter, self.width())

    def _paint_picture(self, painter: QPainter, screen_scale: float) -> None:
        zoom = self._zoom * screen_scale
        size = QSize(max(1, round(self._pixmap.width() * zoom)),
                     max(1, round(self._pixmap.height() * zoom)))
        left = round((self.width() / 2 + self._offset_x) * screen_scale - size.width() / 2)
        top = round((self.height() / 2 + self._offset_y) * screen_scale - size.height() / 2)
        painter.save()
        painter.scale(1 / screen_scale, 1 / screen_scale)
        if zoom < _ACTUAL_SIZE:
            painter.drawPixmap(left, top, self._shrunk_to(size))
        else:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(QRect(QPoint(left, top), size), self._pixmap)
        painter.restore()

    def _shrunk_to(self, size: QSize) -> QPixmap:
        if self._shrunk.size() != size:
            self._shrunk = self._pixmap.scaled(
                size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return self._shrunk
