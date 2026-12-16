"""A look at the video under a picker's cursor, playing silently once the cursor rests on it."""

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui.resting_preview import RestingPreview
from infrastructure.common.qt.ui.video_loop import VideoLoop

_CURSOR_REST_MS = 250


class VideoPreview(RestingPreview):
    def __init__(self, box: QSize, parent: QWidget | None = None) -> None:
        super().__init__(box, _CURSOR_REST_MS, parent)
        self._video: VideoLoop | None = None

    def put_away(self) -> None:
        super().put_away()
        self._stop()

    def _look_at(self, path: Path | None) -> None:
        self._stop()
        if path is None:
            return
        self._video = VideoLoop(str(path), self._show_frame, self._say_there_is_no_preview)
        self._video.play()

    def _show_frame(self, frame: QImage) -> None:
        self._stage.setPixmap(QPixmap.fromImage(frame.scaled(
            self._box, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
        self._caption.setText(
            f"{frame.width()} × {frame.height()} · {_minutes_and_seconds(self._video.duration_ms)}")

    def _say_there_is_no_preview(self) -> None:
        self._caption.clear()
        self._stage.setText(translate("Kasual Desktop", "No preview"))

    def _stop(self) -> None:
        if self._video is not None:
            self._video.close()
            self._video = None


def _minutes_and_seconds(duration_ms: int) -> str:
    minutes, seconds = divmod(round(duration_ms / 1000), 60)
    return f"{minutes}:{seconds:02}"
