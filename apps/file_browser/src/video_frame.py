"""Run as a program: saves a frame from the beginning of a video as a small picture."""

import os
import sys

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtMultimedia import QMediaPlayer, QVideoFrame, QVideoSink

from thumbnail_cache import THUMBNAIL_PX

_SHARE_OF_THE_VIDEO_SKIPPED = 0.1
_SETTLE_FOR_ANY_FRAME_AFTER_MS = 4000
_GIVE_UP_AFTER_MS = 10000
_NO_HARDWARE_DECODERS = ","


class _FrameGrab:
    def __init__(self, video: str, output: str) -> None:
        self._output = output
        self._wanted_from_ms: int | None = None
        self._last_frame: QVideoFrame | None = None
        self._sink = QVideoSink()
        self._sink.videoFrameChanged.connect(self._take)
        self._player = QMediaPlayer()
        self._player.setVideoSink(self._sink)
        self._player.mediaStatusChanged.connect(self._seek_once_loaded)
        self._player.errorOccurred.connect(lambda *_: QGuiApplication.exit(1))
        QTimer.singleShot(_SETTLE_FOR_ANY_FRAME_AFTER_MS, self._settle_for_the_last_frame)
        QTimer.singleShot(_GIVE_UP_AFTER_MS, lambda: QGuiApplication.exit(1))
        self._player.setSource(QUrl.fromLocalFile(video))

    def _seek_once_loaded(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._settle_for_the_last_frame()
        elif status == QMediaPlayer.MediaStatus.LoadedMedia and self._wanted_from_ms is None:
            self._wanted_from_ms = round(self._player.duration() * _SHARE_OF_THE_VIDEO_SKIPPED)
            self._player.setPosition(self._wanted_from_ms)
            self._player.play()

    def _take(self, frame: QVideoFrame) -> None:
        if not frame.isValid() or self._wanted_from_ms is None:
            return
        self._last_frame = QVideoFrame(frame)
        if frame.startTime() >= self._wanted_from_ms * 1000:
            self._save(frame)

    def _settle_for_the_last_frame(self) -> None:
        if self._last_frame is not None:
            self._save(self._last_frame)

    def _save(self, frame: QVideoFrame) -> None:
        picture = frame.toImage().scaled(
            THUMBNAIL_PX, THUMBNAIL_PX,
            Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        QGuiApplication.exit(0 if picture.save(self._output, "PNG") else 1)


def main() -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_FFMPEG_DECODING_HW_DEVICE_TYPES"] = _NO_HARDWARE_DECODERS
    app = QGuiApplication(sys.argv[:1])
    grab = _FrameGrab(sys.argv[1], sys.argv[2])
    app.aboutToQuit.connect(grab._player.stop)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
