"""File Browser's sidebar under the pad's cursor."""

from pathlib import Path

import pytest
from PyQt6.QtCore import QStandardPaths
from PyQt6.QtGui import QColor

import file_browser
from file_browser import ACCENT, HOME, INK_ON_ACCENT, FileBrowserWindow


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


@pytest.fixture
def documents_at(monkeypatch):
    def place(folder: Path) -> Path:
        monkeypatch.setattr(QStandardPaths, "writableLocation", lambda _location: str(folder))
        return file_browser._user_folder(QStandardPaths.StandardLocation.DocumentsLocation)
    return place


def test_a_shortcut_leads_where_the_system_keeps_the_folder(documents_at, tmp_path):
    assert documents_at(tmp_path) == tmp_path


def test_a_shortcut_to_a_missing_folder_leads_home(documents_at, tmp_path):
    assert documents_at(tmp_path / "gone") == HOME


def test_the_test_api_tells_whether_a_file_is_listed(qtbot, tmp_path):
    (tmp_path / "here.txt").touch()
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    browser._navigate(tmp_path)
    assert browser.shows("here.txt")
    assert not browser.shows("here")
