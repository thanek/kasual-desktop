"""Makes the typeface the user chose the one every Kasual Desktop widget writes with."""

import logging
from pathlib import Path

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QApplication

from domain.appearance.font import ADWAITA_SANS, SATOSHI, UBUNTU_MONO
from infrastructure.common.bundled import bundled_dir

logger = logging.getLogger(__name__)

_BUNDLED_FOLDERS = {ADWAITA_SANS: "AdwaitaSans", SATOSHI: "Satoshi", UBUNTU_MONO: "UbuntuMono"}


def write_with(app: QApplication, font: str) -> None:
    folder = _BUNDLED_FOLDERS.get(font)
    if folder is None:
        return
    families = _load_families(bundled_dir("fonts") / "ui" / folder)
    if not families:
        logger.warning("No font loaded from %s, staying with the system font", folder)
        return
    chosen = QFont(app.font())
    chosen.setFamilies([families[0]])
    app.setFont(chosen)
    logger.info("Writing with %s", families[0])


def _load_families(folder: Path) -> list[str]:
    families = []
    for file in sorted(folder.glob("*.ttf")):
        loaded = QFontDatabase.addApplicationFont(str(file))
        families += [family for family in QFontDatabase.applicationFontFamilies(loaded)
                     if family not in families]
    return families
