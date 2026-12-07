"""Qt icons for apps and windows, drawn with the bundled Font Awesome 5 fonts."""

import logging
from pathlib import Path

import qtawesome
from qtawesome.iconic_font import IconicFont
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon, QPixmap

from infrastructure.common.bundled import bundled_dir
from infrastructure.common.qt.ui import styles

logger = logging.getLogger(__name__)

_icon_provider = None


def fitted_icon(icon: QIcon | None, size: int) -> QIcon | None:
    if icon is None or icon.isNull():
        return icon
    pixmap = icon.pixmap(QSize(size, size))
    if pixmap.isNull():
        return icon
    ratio = pixmap.devicePixelRatio()
    if max(pixmap.width(), pixmap.height()) / ratio >= size:
        return icon
    target = QSize(round(size * ratio), round(size * ratio))
    scaled = pixmap.scaled(
        target,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.setDevicePixelRatio(ratio)
    return QIcon(scaled)


WIDE_ARTWORK_ASPECT = 1.5
TALL_ARTWORK_ASPECT = 0.8
_ASPECT_PROBE = QSize(1024, 1024)


def aspect_ratio(icon: QIcon) -> float:
    size = icon.actualSize(_ASPECT_PROBE)
    return size.width() / size.height() if size.height() > 0 else 1.0


def tile_artwork(icon: QIcon | None) -> QPixmap | None:
    if icon is None or icon.isNull():
        return None
    aspect = aspect_ratio(icon)
    if TALL_ARTWORK_ASPECT < aspect < WIDE_ARTWORK_ASPECT:
        return None
    return icon.pixmap(icon.actualSize(_ASPECT_PROBE))


def resolve_app_icon(app) -> QIcon | None:
    named = _icon_named_by(app.icon_theme) if app.icon_theme else None
    if named is not None:
        return named
    if app.icon:
        try:
            return qtawesome.icon(app.icon, color=styles.colors().text)
        except Exception as exc:
            logger.debug("qtawesome icon %r unavailable: %s", app.icon, exc)
    return shell_icon(app.command)


def _icon_named_by(icon_entry: str) -> QIcon | None:
    if Path(icon_entry).is_absolute():
        artwork = QPixmap(icon_entry)
        return None if artwork.isNull() else QIcon(artwork)
    themed = QIcon.fromTheme(icon_entry)
    return None if themed.isNull() else themed


def shell_icon(path: str) -> QIcon | None:
    if not path:
        return None
    import os
    from PyQt6.QtCore import QFileInfo
    info = QFileInfo(path)
    if not info.exists():
        return None
    if os.name == "nt":
        from infrastructure.windows.qt.win_icons import jumbo_icon
        jumbo = jumbo_icon(path)
        if jumbo is not None and not jumbo.isNull():
            return jumbo
    from PyQt6.QtWidgets import QFileIconProvider
    global _icon_provider
    if _icon_provider is None:
        _icon_provider = QFileIconProvider()
    icon = _icon_provider.icon(info)
    return icon if not icon.isNull() else None

_FONTS_DIR = bundled_dir("fonts")

_FA5_FONTS = {
    "fa5": ("fontawesome5-regular-webfont-5.15.4.ttf", "fontawesome5-regular-webfont-charmap-5.15.4.json"),
    "fa5s": ("fontawesome5-solid-webfont-5.15.4.ttf", "fontawesome5-solid-webfont-charmap-5.15.4.json"),
    "fa5b": ("fontawesome5-brands-webfont-5.15.4.ttf", "fontawesome5-brands-webfont-charmap-5.15.4.json"),
    "fa5r": ("fontawesome5-regular-webfont-5.15.4.ttf", "fontawesome5-regular-webfont-charmap-5.15.4.json"),
}

_QTAWESOME_FONTS_DIR = Path(qtawesome.__file__).resolve().parent / "fonts"


def install_bundled_fontawesome5() -> None:
    qtawesome._resource["iconic"] = IconicFont(*_bundled_fa5_fonts(), *_readable_qtawesome_fonts())
    logger.info("Loaded bundled Font Awesome 5 fonts from %s", _FONTS_DIR)


def _bundled_fa5_fonts() -> list[tuple[str, str, str, str]]:
    return [
        (prefix, ttf, charmap, str(_FONTS_DIR))
        for prefix, (ttf, charmap) in _FA5_FONTS.items()
        if (_FONTS_DIR / ttf).is_file()
    ]


def _readable_qtawesome_fonts() -> list[tuple[str, str, str, str]]:
    fonts = []
    for prefix, ttf, charmap in qtawesome._BUNDLED_FONTS:
        if prefix in _FA5_FONTS:
            continue
        if not (_QTAWESOME_FONTS_DIR / ttf).is_file():
            logger.warning("qtawesome font unreadable, prefix %s disabled: %s", prefix, ttf)
            continue
        fonts.append((prefix, ttf, charmap, str(_QTAWESOME_FONTS_DIR)))
    return fonts
