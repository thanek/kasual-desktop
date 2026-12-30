from unittest.mock import patch

import pytest
from PyQt6.QtWidgets import QLabel

from infrastructure.common.qt.desktop.hint_bar import HintBar
from infrastructure.common.qt.ui.top_surface import home_chrome_edge_margin
from kasual_kit.glyph_set import KEYBOARD
from kasual_kit.hints import Button, ButtonHint, Hints
from kasual_kit.pad_controls import PadFamily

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


@pytest.mark.parametrize("scale", [1.0, 2.0, 0.8])
def test_the_bar_keeps_clear_of_the_desktops_bottom_bars(qapp, scale):
    with patch("infrastructure.common.qt.ui.top_surface.kasual_desktop_scale_on", return_value=scale):
        bar = HintBar()
        bar.layout().activate()
        gap_below = bar.height() - bar._bar.geometry().bottom() - 1
        assert gap_below == home_chrome_edge_margin()
    bar.deleteLater()


@pytest.mark.parametrize("glyphs, shown", [(PadFamily.PLAYSTATION, "✕"), (KEYBOARD, "Enter")])
def test_an_apps_hints_follow_the_controls_in_hand(hint_bar, glyphs, shown):
    hint_bar.use_family(glyphs)
    hint_bar.show_app_hints(Hints(directions=(), overlay=None, actions=(ButtonHint(Button.A, "Open", "Enter"),)))
    assert shown in [label.text() for label in hint_bar.findChildren(QLabel)]
