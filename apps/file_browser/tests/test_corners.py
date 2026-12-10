"""File Browser wears the corners of the Kasual Desktop that launched it."""

from PyQt6.QtWidgets import QPushButton

from file_browser import FileBrowserWindow
from info_dialog import InfoDialog
from kasual_kit.corners import CORNERS_ENV, Corners


def _browser(qtbot, monkeypatch, corners):
    monkeypatch.setenv(CORNERS_ENV, corners.for_apps())
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    return browser


def test_the_browser_wears_the_corners_of_kasual_desktop(qtbot, monkeypatch):
    browser = _browser(qtbot, monkeypatch, Corners(card_radius=40))
    assert "border-radius: 22px" in browser._view_btn.styleSheet()
    assert "border-radius: 16px" in browser._sidebar_buttons[0].styleSheet()
    assert "border-radius: 16px" in browser._file_list.styleSheet()
    assert "border-radius: 24px" in browser._sort_overlay.styleSheet()


def test_the_browser_is_square_when_kasual_desktop_is(qtbot, monkeypatch):
    browser = _browser(qtbot, monkeypatch, Corners(card_radius=0, roundness=0.0))
    for widget in (browser._view_btn, browser._sidebar_buttons[0], browser._file_list, browser._sort_overlay):
        assert "border-radius: 0px" in widget.styleSheet()


def test_the_button_of_a_message_is_a_capsule(qtbot, monkeypatch):
    monkeypatch.setenv(CORNERS_ENV, Corners(card_radius=40).for_apps())
    dialog = InfoDialog("Cannot open the file")
    qtbot.addWidget(dialog)
    assert "border-radius: 40px" in dialog.findChild(QPushButton).styleSheet()
