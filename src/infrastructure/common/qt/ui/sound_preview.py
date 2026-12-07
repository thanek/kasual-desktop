"""A listen to the sound under a picker's cursor, heard once the cursor rests on it."""

from collections.abc import Callable
from pathlib import Path

import qtawesome as qta
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles

_CURSOR_REST_MS = 400
_GLYPH = "fa5s.music"
_GLYPH_PX = 96


class SoundPreview(QWidget):
    def __init__(self, box: QSize, listen: Callable[[Path | None], None],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._listen = listen
        self._shown: Path | None = None
        self._rest = QTimer(self)
        self._rest.setSingleShot(True)
        self._rest.setInterval(_CURSOR_REST_MS)
        self._rest.timeout.connect(self._play)
        self.setStyleSheet("background: transparent;")
        self._stage = QLabel()
        self._stage.setFixedSize(box)
        self._stage.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stage.setStyleSheet(
            f"background-color: {styles.colors().surface_hi};"
            f" border-radius: {styles.shapes().row_radius}px;")
        self._caption = QLabel()
        self._caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._caption.setStyleSheet(styles.label(16, styles.colors().text_caption))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self._stage)
        layout.addWidget(self._caption)
        layout.addStretch()

    @property
    def shown(self) -> Path | None:
        return self._shown

    def show_file(self, path: Path | None) -> None:
        self._shown = path
        self._rest.start()

    def _play(self) -> None:
        self._listen(self._shown)
        if self._shown is None:
            self._stage.clear()
            self._caption.clear()
            return
        self._stage.setPixmap(
            qta.icon(_GLYPH, color=styles.colors().accent).pixmap(_GLYPH_PX, _GLYPH_PX))
        self._caption.setText(translate("Kasual Desktop", "Listening"))
