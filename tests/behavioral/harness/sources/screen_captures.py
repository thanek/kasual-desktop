import os
import shutil
import tempfile
from collections.abc import Callable

from PyQt6.QtCore import QRect
from PyQt6.QtGui import QImage

WHERE_THE_POINTER_STANDS = (0.5, 0.5)

_AROUND_THE_POINTER = (-0.02, -0.02, 0.06, 0.08)
_CONTENT_SETTLE_ATTEMPTS = 3

Capture = Callable[[str, bool], None]


def _around_the_pointer(image: QImage) -> QImage:
    x, y = WHERE_THE_POINTER_STANDS
    left, top, width, height = _AROUND_THE_POINTER
    return image.copy(QRect(
        round((x + left) * image.width()), round((y + top) * image.height()),
        round(width * image.width()), round(height * image.height())))


class ScreenCaptures:
    def __init__(self, capture: Capture) -> None:
        self._capture = capture
        self._captures: str | None = None

    def drawn(self) -> bool | None:
        for _ in range(_CONTENT_SETTLE_ATTEMPTS):
            before = self._crop('before', with_pointer=False)
            pointer = self._crop('pointer', with_pointer=True)
            after = self._crop('after', with_pointer=False)
            if before == after:
                return pointer != before
        return None

    def keep_evidence(self, kept: str) -> None:
        if self._captures is not None:
            shutil.copytree(self._captures, kept, dirs_exist_ok=True)

    def discard(self) -> None:
        if self._captures is not None:
            shutil.rmtree(self._captures, ignore_errors=True)

    def _crop(self, name: str, with_pointer: bool) -> QImage:
        if self._captures is None:
            self._captures = tempfile.mkdtemp(prefix='kd-pointer-')
        path = os.path.join(self._captures, f'{name}.png')
        self._capture(path, with_pointer)
        return _around_the_pointer(QImage(path))
