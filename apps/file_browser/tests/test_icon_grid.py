"""Moving through File Browser's icon grid with the pad."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem

from file_browser import FileBrowserWindow

FITS_WITHOUT_SCROLLING = 8
NEEDS_SCROLLING = 60
SHORT_NAME = "f"
WRAPPED_NAME = "a rather long file name that wraps onto several lines " * 2


def _browser_showing(qtbot, names):
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    if not browser._icon_mode:
        browser._toggle_view_mode()
    browser.show()
    browser._file_list.clear()
    for name in names:
        browser._file_list.addItem(QListWidgetItem(name))
    browser._focus = "main"
    return browser


def _cell_center(browser, index):
    files = browser._file_list
    return files.visualItemRect(files.item(index)).center()


@pytest.mark.parametrize("count", [FITS_WITHOUT_SCROLLING, NEEDS_SCROLLING])
@pytest.mark.parametrize("spare_width", [0, 5, 12, 100, 270])
def test_down_lands_on_the_icon_directly_below(qtbot, count, spare_width):
    names = [(SHORT_NAME, WRAPPED_NAME)[i % 2] for i in range(count)]
    browser = _browser_showing(qtbot, names)
    files = browser._file_list
    chrome = browser.width() - files.viewport().width()
    browser.resize(chrome + 5 * files.gridSize().width() + spare_width, 1000)
    qtbot.wait(20)
    browser._main_idx = 0
    files.setCurrentRow(0)
    start = _cell_center(browser, 0)

    browser._handle_key_main(Qt.Key.Key_Down)

    landed = _cell_center(browser, files.currentRow())
    assert files.currentRow() > 0
    assert abs(landed.x() - start.x()) < files.gridSize().width() // 2


def test_an_empty_folder_still_counts_one_column(qtbot):
    assert _browser_showing(qtbot, [])._icon_cols() == 1
