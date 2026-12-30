"""The typeface Kasual Desktop writes with, as it tells the apps it launches."""

import logging
import os
from pathlib import Path

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QApplication

logger = logging.getLogger(__name__)

TYPEFACE_FOLDER_ENV = "KD_TYPEFACE_FOLDER"


def load_first_family(folder: Path) -> str | None:
    families = []
    for file in sorted(folder.glob("*.ttf")):
        loaded = QFontDatabase.addApplicationFont(str(file))
        families += [family for family in QFontDatabase.applicationFontFamilies(loaded)
                     if family not in families]
    if not families:
        logger.warning("No font loaded from %s, staying with the system font", folder)
        return None
    return families[0]


def wear_the_typeface_of_kasual_desktop(app: QApplication) -> None:
    folder = os.environ.get(TYPEFACE_FOLDER_ENV)
    family = load_first_family(Path(folder)) if folder else None
    if family is not None:
        font = QFont(app.font())
        font.setFamilies([family])
        app.setFont(font)
