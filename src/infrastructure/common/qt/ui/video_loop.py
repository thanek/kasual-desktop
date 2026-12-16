"""A video played over and over without its sound, handed out frame by frame."""

import logging
from collections.abc import Callable

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QImage
from PyQt6.QtMultimedia import QMediaPlayer, QVideoSink

logger = logging.getLogger(__name__)

_SHORTEST_FRAME_US = 30_000
_UNTIMED = -1


class VideoLoop:
    def __init__(self, path: str, show_frame: Callable[[QImage], None],
                 on_failure: Callable[[], None]) -> None:
        self._path = path
        self._show_frame = show_frame
        self._on_failure = on_failure
        self._shown_at_us = _UNTIMED
        self._closed = False
        self._sink = QVideoSink()
        self._sink.videoFrameChanged.connect(self._show_latest_frame)
        self._player = QMediaPlayer()
        self._player.setVideoSink(self._sink)
        self._player.setLoops(QMediaPlayer.Loops.Infinite)
        self._player.errorOccurred.connect(self._fail)
        self._player.mediaStatusChanged.connect(self._reject_without_picture)
        self._player.setSource(QUrl.fromLocalFile(path))

    @property
    def playing(self) -> bool:
        return self._player.isPlaying()

    @property
    def duration_ms(self) -> int:
        return self._player.duration()

    def play(self) -> None:
        self._player.play()

    def pause(self) -> None:
        self._player.pause()

    def close(self) -> None:
        self._closed = True
        self._sink.blockSignals(True)
        self._player.blockSignals(True)
        self._player.stop()
        self._player.deleteLater()
        self._sink.deleteLater()

    def _show_latest_frame(self) -> None:
        if self._closed:
            return
        frame = self._sink.videoFrame()
        if not frame.isValid() or not self._is_due(frame.startTime()):
            return
        self._shown_at_us = frame.startTime()
        self._show_frame(frame.toImage())

    def _is_due(self, start_us: int) -> bool:
        if _UNTIMED in (start_us, self._shown_at_us):
            return True
        started_over = start_us < self._shown_at_us
        return started_over or start_us - self._shown_at_us >= _SHORTEST_FRAME_US

    def _reject_without_picture(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.LoadedMedia and not self._player.hasVideo():
            self._fail(QMediaPlayer.Error.FormatError, "no picture in it")

    def _fail(self, _error: QMediaPlayer.Error, message: str) -> None:
        logger.warning("Video %s cannot play: %s", self._path, message)
        self._on_failure()
