"""The wallpaper as it looks right now, saved for the web kiosk to put behind its bookmarks."""

import logging
from pathlib import Path

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize, QStandardPaths, Qt
from PyQt6.QtGui import QPixmap

logger = logging.getLogger(__name__)

_LARGEST = QSize(1920, 1080)
_QUALITIES = (85, 70, 55, 40)
_FITS_IN_A_NATIVE_MESSAGE_BYTES = 700_000


def runtime_folder() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.RuntimeLocation))


def save_wallpaper_snapshot(wallpaper: QPixmap, folder: Path) -> str | None:
    jpeg = _small_enough_jpeg(wallpaper)
    if jpeg is None:
        return None
    path = folder / "kasual-desktop-wallpaper.jpg"
    try:
        path.write_bytes(jpeg)
    except OSError as error:
        logger.warning("Wallpaper not saved for the web kiosk: %s", error)
        return None
    return str(path)


def _small_enough_jpeg(wallpaper: QPixmap) -> bytes | None:
    if wallpaper.isNull():
        return None
    picture = _shrunk(wallpaper)
    jpegs = (_as_jpeg(picture, quality) for quality in _QUALITIES)
    return next((jpeg for jpeg in jpegs if len(jpeg) <= _FITS_IN_A_NATIVE_MESSAGE_BYTES), None)


def _shrunk(wallpaper: QPixmap) -> QPixmap:
    if wallpaper.width() <= _LARGEST.width() and wallpaper.height() <= _LARGEST.height():
        return wallpaper
    return wallpaper.scaled(_LARGEST, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)


def _as_jpeg(picture: QPixmap, quality: int) -> bytes:
    content = QByteArray()
    buffer = QBuffer(content)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    picture.save(buffer, "JPG", quality)
    return bytes(content)
