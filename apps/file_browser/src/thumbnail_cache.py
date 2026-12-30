"""The thumbnails every desktop shares, kept as the FreeDesktop Thumbnail Specification says."""

import hashlib
import os
import tempfile
from pathlib import Path
from urllib.parse import quote

from PyQt6.QtGui import QImage

THUMBNAIL_PX = 256
_SIZE_WE_STORE = "large"
_SIZES_BY_PREFERENCE = (_SIZE_WE_STORE, "x-large", "xx-large", "normal")
_LEFT_BARE_IN_GLIB_URIS = "!$&'()*+,:=@"
_URI_KEY = "Thumb::URI"
_MTIME_KEY = "Thumb::MTime"


def _thumbnails_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "thumbnails"


def uri_of(path: Path) -> str:
    uri = path.as_uri()
    for character in _LEFT_BARE_IN_GLIB_URIS:
        uri = uri.replace(quote(character, safe=""), character)
    return uri


def _file_name_for(path: Path) -> str:
    return hashlib.md5(uri_of(path).encode()).hexdigest() + ".png"


def _modified_at(path: Path) -> str:
    return str(int(path.stat().st_mtime))


def find_thumbnail(path: Path) -> Path | None:
    name = _file_name_for(path)
    for size in _SIZES_BY_PREFERENCE:
        thumbnail = _thumbnails_dir() / size / name
        try:
            if thumbnail.is_file() and _is_of_the_present_file(thumbnail, path):
                return thumbnail
        except OSError:
            return None
    return None


def _is_of_the_present_file(thumbnail: Path, path: Path) -> bool:
    return QImage(str(thumbnail)).text(_MTIME_KEY) in ("", _modified_at(path))


def store_thumbnail(path: Path, image: QImage) -> None:
    folder = _thumbnails_dir() / _SIZE_WE_STORE
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    image.setText(_URI_KEY, uri_of(path))
    image.setText(_MTIME_KEY, _modified_at(path))
    handle, unfinished = tempfile.mkstemp(dir=folder, suffix=".png")
    os.close(handle)
    try:
        if image.save(unfinished, "PNG"):
            os.replace(unfinished, folder / _file_name_for(path))
    finally:
        Path(unfinished).unlink(missing_ok=True)
