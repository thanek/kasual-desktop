"""Finds or makes thumbnails of local files in the background."""

import logging
import mimetypes
import os
import queue
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QImage

from thumbnail_cache import find_thumbnail, store_thumbnail
from thumbnail_programs import make_thumbnail, registered_commands

logger = logging.getLogger(__name__)

_WORKERS = max(1, min(4, (os.cpu_count() or 1) // 2))


def is_pictured(path: Path) -> bool:
    mime = _mime_of(path)
    return mime.startswith(("image/", "video/")) or mime in registered_commands()


def _mime_of(path: Path) -> str:
    return mimetypes.guess_type(path.name)[0] or ""


class Thumbnailer(QObject):
    ready = pyqtSignal(object, QImage)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._waiting: queue.SimpleQueue[tuple[int, Path]] = queue.SimpleQueue()
        self._request = 0
        self._failed: set[tuple[Path, float]] = set()
        self._workers_started = False

    def request(self, paths: list[Path]) -> None:
        self._request += 1
        for path in paths:
            self._waiting.put((self._request, path))
        if paths and not self._workers_started:
            self._workers_started = True
            for _ in range(_WORKERS):
                threading.Thread(target=self._work, daemon=True, name="thumbnails").start()

    def _work(self) -> None:
        while True:
            request, path = self._waiting.get()
            if request != self._request:
                continue
            try:
                image = self._thumbnail_of(path)
            except (OSError, ValueError) as error:
                logger.info("No thumbnail of a file: %r", error)
                continue
            if image is not None and request == self._request:
                self.ready.emit(path, image)

    def _thumbnail_of(self, path: Path) -> QImage | None:
        stored = find_thumbnail(path)
        if stored is not None:
            image = QImage(str(stored))
            if not image.isNull():
                return image
        attempt = (path, path.stat().st_mtime)
        if attempt in self._failed:
            return None
        made = make_thumbnail(path, _mime_of(path))
        if made is None:
            self._failed.add(attempt)
            return None
        store_thumbnail(path, made)
        return made
