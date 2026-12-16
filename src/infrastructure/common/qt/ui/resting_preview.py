"""What every picker preview shares: a stage with a caption, filled once the cursor rests on a file."""

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from infrastructure.common.qt.ui import styles


class RestingPreview(QWidget):
    def __init__(self, box: QSize, cursor_rest_ms: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._box = box
        self._shown: Path | None = None
        self._rest = QTimer(self)
        self._rest.setSingleShot(True)
        self._rest.setInterval(cursor_rest_ms)
        self._rest.timeout.connect(self._present)
        self.setStyleSheet("background: transparent;")
        self._stage = QLabel()
        self._stage.setFixedSize(box)
        self._stage.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stage.setStyleSheet(
            styles.label(16, styles.colors().text_caption)
            + f" background-color: {styles.colors().surface_hi};"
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

    def put_away(self) -> None:
        self._shown = None
        self._rest.stop()

    def _present(self) -> None:
        self._stage.clear()
        self._caption.clear()
        self._look_at(self._shown)

    def _look_at(self, path: Path | None) -> None:
        raise NotImplementedError
