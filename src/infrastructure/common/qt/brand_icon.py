from PyQt6.QtGui import QIcon

from infrastructure.common.bundled import asset_dir

KASUAL_DESKTOP_ICON = "kasual-desktop"


def kasual_desktop_icon() -> QIcon:
    return QIcon.fromTheme(KASUAL_DESKTOP_ICON, _bundled_kasual_desktop_icon())


def _bundled_kasual_desktop_icon() -> QIcon:
    icon = QIcon()
    for rendering in sorted(asset_dir("icons").glob(f"hicolor/*/apps/{KASUAL_DESKTOP_ICON}.png")):
        icon.addFile(str(rendering))
    return icon
