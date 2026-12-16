"""A listen to the sound under a picker's cursor, heard once the cursor rests on it."""

from collections.abc import Callable
from pathlib import Path

import qtawesome as qta
from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.resting_preview import RestingPreview

_CURSOR_REST_MS = 400
_GLYPH = "fa5s.music"
_GLYPH_PX = 96


class SoundPreview(RestingPreview):
    def __init__(self, box: QSize, listen: Callable[[Path | None], None],
                 parent: QWidget | None = None) -> None:
        super().__init__(box, _CURSOR_REST_MS, parent)
        self._listen = listen

    def _look_at(self, path: Path | None) -> None:
        self._listen(path)
        if path is None:
            return
        self._stage.setPixmap(
            qta.icon(_GLYPH, color=styles.colors().accent).pixmap(_GLYPH_PX, _GLYPH_PX))
        self._caption.setText(translate("Kasual Desktop", "Listening"))
