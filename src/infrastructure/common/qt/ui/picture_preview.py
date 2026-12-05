"""A look at the picture under a picker's cursor, decoded at preview size once the cursor rests on it."""

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles

_CURSOR_REST_MS = 120


class PicturePreview(QWidget):
    def __init__(self, box: QSize, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._box = box
        self._shown: Path | None = None
        self._rest = QTimer(self)
        self._rest.setSingleShot(True)
        self._rest.setInterval(_CURSOR_REST_MS)
        self._rest.timeout.connect(self._load)
        self.setStyleSheet("background: transparent;")
        self._picture = QLabel()
        self._picture.setFixedSize(box)
        self._picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._picture.setStyleSheet(
            f"background-color: {styles.colors().surface_hi};"
            f" border-radius: {styles.shapes().row_radius}px;"
            + styles.label(16, styles.colors().text_caption))
        self._caption = QLabel()
        self._caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._caption.setStyleSheet(styles.label(16, styles.colors().text_caption))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self._picture)
        layout.addWidget(self._caption)
        layout.addStretch()

    @property
    def shown(self) -> Path | None:
        return self._shown

    def show_file(self, path: Path | None) -> None:
        self._shown = path
        self._rest.start()

    def _load(self) -> None:
        self._picture.clear()
        self._caption.clear()
        if self._shown is None:
            return
        reader = QImageReader(str(self._shown))
        reader.setAutoTransform(True)
        full = reader.size()
        if full.isValid():
            reader.setScaledSize(full.scaled(self._box, Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            self._picture.setText(translate("Kasual Desktop", "No preview"))
            return
        self._picture.setPixmap(QPixmap.fromImage(image))
        self._caption.setText(f"{full.width()} × {full.height()}")
