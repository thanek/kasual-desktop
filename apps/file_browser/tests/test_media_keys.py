"""Moving through the opened files and zooming them from the keyboard."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtTest import QTest

from file_browser import FileBrowserWindow

FIRST, MIDDLE, LAST = "a.png", "b.png", "d.mp4"


@pytest.fixture
def gallery(qtbot, tmp_path):
    picture = QPixmap(40, 30)
    picture.fill(QColor("red"))
    for name in (FIRST, MIDDLE):
        picture.save(str(tmp_path / name))
    (tmp_path / LAST).touch()
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    browser.show()
    browser._navigate(tmp_path)
    yield browser
    browser._close_media()


def _open(browser, name):
    row = next(row for row in range(browser._file_list.count())
               if browser._file_list.item(row).text() == name)
    browser._file_list.setCurrentRow(row)
    browser._activate_current_item()


def _press(browser, key):
    QTest.keyClick(browser.focusWidget() or browser, key)


@pytest.mark.parametrize("opened, key, shown", [
    (MIDDLE, Qt.Key.Key_Up, FIRST),
    (MIDDLE, Qt.Key.Key_Down, LAST),
    (LAST, Qt.Key.Key_Up, MIDDLE),
    (FIRST, Qt.Key.Key_Up, FIRST),
    (LAST, Qt.Key.Key_Down, LAST),
])
def test_up_and_down_move_between_files(gallery, opened, key, shown):
    _open(gallery, opened)
    _press(gallery, key)
    assert gallery._file_list.currentItem().text() == shown


def test_brackets_zoom_the_picture(gallery):
    _open(gallery, MIDDLE)
    picture = gallery._media_mode
    unzoomed = picture._zoom
    _press(gallery, Qt.Key.Key_BracketRight)
    assert picture._zoom > unzoomed
    _press(gallery, Qt.Key.Key_BracketLeft)
    assert picture._zoom == pytest.approx(unzoomed)
