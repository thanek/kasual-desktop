"""File Browser's sidebar under the pad's cursor."""

from PyQt6.QtGui import QColor

from file_browser import ACCENT, INK_ON_ACCENT, FileBrowserWindow


def _icon_color(button):
    image = button.icon().pixmap(button.iconSize()).toImage()
    pixels = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())]
    return max(pixels, key=QColor.alpha).name()


def test_the_icon_stands_out_from_the_cursor_on_its_bookmark(qtbot):
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    browser._focus = "sidebar"
    browser._sidebar_idx = 2
    browser._refresh_sidebar_style()
    assert _icon_color(browser._sidebar_buttons[2]) == INK_ON_ACCENT
    assert _icon_color(browser._sidebar_buttons[1]) == ACCENT
