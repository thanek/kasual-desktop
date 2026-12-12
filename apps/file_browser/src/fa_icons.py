"""The bundled Font Awesome 5 fonts, from Kasual Desktop's assets."""

from pathlib import Path

from kasual_kit import fontawesome

_FONTS_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"


def install_bundled_fontawesome5() -> None:
    fontawesome.install_bundled_fontawesome5(_FONTS_DIR)
