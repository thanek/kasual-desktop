"""File Browser wears the colours of the Kasual Desktop that launched it."""

from dataclasses import replace

import pytest
from PyQt6.QtGui import QPixmap

from file_browser import _GRID_ICON, FileBrowserWindow, _make_thumb_icon
from kasual_kit.app_colors import COLORS_ENV, kasual_desktop_colors


def test_the_browser_wears_the_colors_of_kasual_desktop(qtbot, monkeypatch):
    worn = replace(kasual_desktop_colors(), backdrop="#010203", chosen_face="#040506", button="#070809")
    monkeypatch.setenv(COLORS_ENV, worn.for_apps())
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    assert worn.backdrop in browser._central.styleSheet()
    assert worn.chosen_face in browser._file_list.styleSheet()
    assert worn.button in browser._view_btn.styleSheet()


@pytest.mark.parametrize("screen_scale", [0.75, 1.0, 1.5])
@pytest.mark.parametrize("width, height", [(256, 192), (64, 64)])
def test_a_thumbnail_is_as_sharp_as_the_screen_allows(qapp, screen_scale, width, height):
    icon = _make_thumb_icon(QPixmap(width, height), screen_scale)
    assert icon.availableSizes()[0].width() == round(_GRID_ICON * screen_scale)
