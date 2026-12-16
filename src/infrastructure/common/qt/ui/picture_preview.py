"""A look at the picture under a picker's cursor, decoded at preview size once the cursor rests on it."""

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui.resting_preview import RestingPreview

_CURSOR_REST_MS = 120


class PicturePreview(RestingPreview):
    def __init__(self, box: QSize, parent: QWidget | None = None) -> None:
        super().__init__(box, _CURSOR_REST_MS, parent)

    def _look_at(self, path: Path | None) -> None:
        if path is None:
            return
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        full = reader.size()
        if full.isValid():
            reader.setScaledSize(full.scaled(self._box, Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            self._stage.setText(translate("Kasual Desktop", "No preview"))
            return
        self._stage.setPixmap(QPixmap.fromImage(image))
        self._caption.setText(f"{full.width()} × {full.height()}")
