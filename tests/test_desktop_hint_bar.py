import pytest

from infrastructure.common.qt.desktop.hint_bar import HintBar
from kasual_kit.hints import Button, ButtonHint, Hints

APP_HINTS = Hints(directions=(), overlay=None, actions=(ButtonHint(Button.A, "Open"),))
DESKTOP_HINTS = Hints(directions=(), overlay=None, actions=(ButtonHint(Button.A, "Launch"),))


@pytest.fixture
def hint_bar(qapp):
    bar = HintBar()
    yield bar
    bar.deleteLater()


def test_a_fresh_bar_shows_no_app_hints(hint_bar):
    assert hint_bar.shows_app_hints() is False


def test_the_bar_tells_it_shows_an_apps_hints(hint_bar):
    hint_bar.show_app_hints(APP_HINTS)
    assert hint_bar.shows_app_hints() is True


def test_kasual_desktops_own_hints_take_the_bar_back_from_the_app(hint_bar):
    hint_bar.show_app_hints(APP_HINTS)
    hint_bar.show_hints(DESKTOP_HINTS)
    assert hint_bar.shows_app_hints() is False
