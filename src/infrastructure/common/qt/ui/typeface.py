"""Makes the typeface the user chose the one every Kasual Desktop widget writes with."""

import logging
from pathlib import Path

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QApplication

from domain.appearance.font import INTER, OUTFIT, PLUS_JAKARTA_SANS
from infrastructure.common.bundled import asset_dir

logger = logging.getLogger(__name__)

_BUNDLED_FOLDERS = {
    INTER: "Inter",
    OUTFIT: "Outfit",
    PLUS_JAKARTA_SANS: "PlusJakartaSans",
}


class Typeface:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._system = QFont(app.font())
        self._loaded_families: dict[str, str | None] = {}

    def wear(self, font: str) -> None:
        chosen = QFont(self._system)
        family = self._bundled_family(font)
        if family is not None:
            chosen.setFamilies([family])
        self._app.setFont(chosen)
        _restyle_widgets_with_a_style_sheet_font()
        logger.info("Writing with %s", family or "the system font")

    def _bundled_family(self, font: str) -> str | None:
        folder = _BUNDLED_FOLDERS.get(font)
        if folder is None:
            return None
        if font not in self._loaded_families:
            self._loaded_families[font] = _load_first_family(asset_dir("fonts") / "ui" / folder)
        return self._loaded_families[font]


def _load_first_family(folder: Path) -> str | None:
    families = []
    for file in sorted(folder.glob("*.ttf")):
        loaded = QFontDatabase.addApplicationFont(str(file))
        families += [family for family in QFontDatabase.applicationFontFamilies(loaded)
                     if family not in families]
    if not families:
        logger.warning("No font loaded from %s, staying with the system font", folder)
        return None
    return families[0]


def _restyle_widgets_with_a_style_sheet_font() -> None:
    # Qt keeps the family a style sheet font was resolved with until the sheet is set again.
    for widget in QApplication.allWidgets():
        sheet = widget.styleSheet()
        if "font" in sheet:
            widget.setStyleSheet(sheet)
