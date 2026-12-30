"""Makes thumbnails with the programs the desktop registers for it, and with Qt where it has none."""

import configparser
import logging
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from functools import cache
from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QImageReader

from thumbnail_cache import THUMBNAIL_PX, uri_of

logger = logging.getLogger(__name__)

_ENTRY = "Thumbnailer Entry"
_TIMEOUT_S = 15
_VIDEO_FRAME_PROGRAM = Path(__file__).with_name("video_frame.py")
_WITHOUT_A_CONSOLE_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def make_thumbnail(path: Path, mime: str) -> QImage | None:
    return _made_by_the_desktop(path, mime) or _made_by_us(path, mime)


def _made_by_the_desktop(path: Path, mime: str) -> QImage | None:
    command = registered_commands().get(mime)
    if command is None:
        return None
    return _image_from(lambda output: _filled_in(command, path, output))


def _made_by_us(path: Path, mime: str) -> QImage | None:
    if mime.startswith("image/"):
        return _picture_scaled_down(path)
    if mime.startswith("video/"):
        return _image_from(lambda output: [sys.executable, str(_VIDEO_FRAME_PROGRAM), str(path), str(output)])
    return None


@cache
def registered_commands() -> dict[str, str]:
    commands: dict[str, str] = {}
    for folder in _data_dirs():
        for entry_file in sorted((folder / "thumbnailers").glob("*.thumbnailer")):
            for mime, command in _commands_in(entry_file).items():
                commands.setdefault(mime, command)
    return commands


def _data_dirs() -> list[Path]:
    own = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    shared = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(folder) for folder in (own, *shared.split(":")) if folder]


def _commands_in(entry_file: Path) -> dict[str, str]:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(entry_file, encoding="utf-8")
        entry = parser[_ENTRY]
        command = entry["Exec"]
        program = entry.get("TryExec") or shlex.split(command)[0]
        mimes = entry["MimeType"].split(";")
    except (configparser.Error, KeyError, ValueError, IndexError, OSError) as error:
        logger.warning("Thumbnailer %s is not readable: %r", entry_file, error)
        return {}
    if shutil.which(program) is None:
        return {}
    return {mime.strip(): command for mime in mimes if mime.strip()}


def _filled_in(command: str, path: Path, output: Path) -> list[str]:
    fields = {"%u": uri_of(path), "%i": str(path), "%o": str(output), "%s": str(THUMBNAIL_PX), "%%": "%"}
    return [fields.get(argument, argument) for argument in shlex.split(command)]


def _image_from(command_writing_to: Callable[[Path], list[str]]) -> QImage | None:
    with tempfile.TemporaryDirectory(prefix="kasual-thumbnail-") as folder:
        output = Path(folder) / "thumbnail.png"
        command = command_writing_to(output)
        try:
            subprocess.run(command, timeout=_TIMEOUT_S, check=True, stdin=subprocess.DEVNULL,
                           capture_output=True, creationflags=_WITHOUT_A_CONSOLE_WINDOW)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            logger.info("No thumbnail from %s: %r", command[0], error)
            return None
        return _readable(QImage(str(output)))


def _picture_scaled_down(path: Path) -> QImage | None:
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    box = QSize(THUMBNAIL_PX, THUMBNAIL_PX)
    if reader.size().width() > THUMBNAIL_PX or reader.size().height() > THUMBNAIL_PX:
        reader.setScaledSize(reader.size().scaled(box, Qt.AspectRatioMode.KeepAspectRatio))
    return _readable(reader.read())


def _readable(image: QImage) -> QImage | None:
    return None if image.isNull() else image
