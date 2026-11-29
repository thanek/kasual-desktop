"""File Browser's hint bar steps aside while Kasual Desktop holds the pad."""

import pytest

from file_browser import FileBrowserWindow


@pytest.fixture
def window(qapp, qtbot):
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    browser.show()
    return browser


def test_bar_is_shown_while_the_app_has_the_pad(window):
    assert window._hint_bar.isVisible()


def test_bar_hides_under_kasual_desktop_and_comes_back(window):
    window.step_aside_for_kasual_desktop(True)
    assert not window._hint_bar.isVisible()
    window.step_aside_for_kasual_desktop(False)
    assert window._hint_bar.isVisible()
