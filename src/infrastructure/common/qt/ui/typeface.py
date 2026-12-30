"""Makes the typeface the user chose the one every Kasual Desktop widget writes with."""

import logging
from pathlib import Path

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

from domain.appearance.font import INTER, OUTFIT, PLUS_JAKARTA_SANS
from infrastructure.common.bundled import asset_dir
from kasual_kit.typeface import load_first_family

logger = logging.getLogger(__name__)

_BUNDLED_FOLDERS = {
    INTER: "Inter",
    OUTFIT: "Outfit",
    PLUS_JAKARTA_SANS: "PlusJakartaSans",
}

_worn_folder: Path | None = None


def worn_folder() -> Path | None:
    return _worn_folder


class Typeface:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._system = QFont(app.font())
        self._loaded_families: dict[str, str | None] = {}

    def wear(self, font: str) -> None:
        global _worn_folder
        chosen = QFont(self._system)
        family = self._bundled_family(font)
        if family is not None:
            chosen.setFamilies([family])
        self._app.setFont(chosen)
        _worn_folder = _bundled_folder(font) if family is not None else None
        _restyle_widgets_with_a_style_sheet_font()
        logger.info("Writing with %s", family or "the system font")

    def _bundled_family(self, font: str) -> str | None:
        folder = _bundled_folder(font)
        if folder is None:
            return None
        if font not in self._loaded_families:
            self._loaded_families[font] = load_first_family(folder)
        return self._loaded_families[font]


def _bundled_folder(font: str) -> Path | None:
    name = _BUNDLED_FOLDERS.get(font)
    return asset_dir("fonts") / "ui" / name if name is not None else None


def _restyle_widgets_with_a_style_sheet_font() -> None:
    # Qt keeps the family a style sheet font was resolved with until the sheet is set again.
    for widget in QApplication.allWidgets():
        sheet = widget.styleSheet()
        if "font" in sheet:
            widget.setStyleSheet(sheet)
