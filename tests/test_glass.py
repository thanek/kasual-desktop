"""Tests for reporting a window's frosted panes to the compositor."""

import pytest
from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass
from infrastructure.common.qt.ui.theme import RimLight


class RecordingBackdrop:
    refracts = False

    def __init__(self):
        self.prepared = []
        self.frosted = []

    def prepare(self, window):
        self.prepared.append(window)

    def frost(self, window, panes):
        self.frosted.append(panes)


@pytest.fixture
def backdrop():
    recording = RecordingBackdrop()
    glass.use(recording)
    yield recording
    glass.use(glass.NoBackdrop())


@pytest.fixture
def window(qtbot):
    widget = QWidget()
    widget.resize(400, 300)
    card = QWidget(widget)
    card.setGeometry(50, 40, 200, 100)
    qtbot.addWidget(widget)
    return widget, card


def frost_the_card(window, card):
    return glass.frost(window, lambda: [glass.pane_over(card, window, 24)], watched=[card])


def test_reports_the_pane_where_it_sits_in_its_window(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    assert backdrop.frosted[-1] == (glass.Pane(QRect(50, 40, 200, 100), 24),)


def test_follows_the_pane_as_it_moves(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    card.move(60, 40)
    qtbot.waitUntil(lambda: backdrop.frosted[-1][0].rect.x() == 60)


def test_a_hidden_pane_is_no_longer_frosted(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    card.hide()
    qtbot.waitUntil(lambda: backdrop.frosted[-1] == ())


def test_says_nothing_while_the_panes_stay_put(qtbot, backdrop, window):
    widget, card = window
    frosted = frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    reports = len(backdrop.frosted)
    frosted.refresh()
    qtbot.wait(20)
    assert len(backdrop.frosted) == reports


def test_reports_unmoved_panes_again_on_another_screen(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    reports = len(backdrop.frosted)
    widget.windowHandle().screenChanged.emit(widget.screen())
    qtbot.waitUntil(lambda: len(backdrop.frosted) == reports + 1)
    assert backdrop.frosted[-1] == backdrop.frosted[-2]


def test_follows_the_screen_once_however_often_the_window_shows(qtbot, backdrop, window, monkeypatch):
    moves = []
    monkeypatch.setattr(glass.FrostedWindow, "_report_at_the_new_scale",
                        lambda _self: moves.append(True))
    widget, card = window
    frost_the_card(widget, card)
    for _ in range(3):
        widget.show()
        widget.hide()
    widget.windowHandle().screenChanged.emit(widget.screen())
    assert len(moves) == 1


def test_prepares_the_window_before_it_shows(backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    assert backdrop.prepared == [widget]


def test_without_a_backdrop_nothing_is_frosted(window):
    widget, card = window
    assert frost_the_card(widget, card) is None


class RefractingBackdrop(RecordingBackdrop):
    refracts = True


@pytest.fixture
def outlined():
    glass.outline_with(RimLight(lit=150, shaded=25, counterlit=90))
    yield
    glass.outline_with(None)


def _rims_in(widget):
    return [child for child in widget.children() if isinstance(child, glass.PaneRims)]


def test_without_a_compositor_lens_the_panes_are_outlined(qtbot, outlined, window):
    widget, card = window
    frost_the_card(widget, card)
    assert len(_rims_in(widget)) == 1


def test_a_refracting_compositor_draws_the_edges_itself(qtbot, outlined, window):
    glass.use(RefractingBackdrop())
    try:
        widget, card = window
        frost_the_card(widget, card)
        assert _rims_in(widget) == []
    finally:
        glass.use(glass.NoBackdrop())


def test_a_theme_without_rims_outlines_nothing(qtbot, window):
    widget, card = window
    frost_the_card(widget, card)
    assert _rims_in(widget) == []


def test_the_outline_covers_the_window_and_stays_on_top(qtbot, outlined, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    card.raise_()
    widget.resize(500, 320)
    rims = _rims_in(widget)[0]
    assert rims.geometry() == widget.rect()
    assert widget.children()[-1] is rims


def test_an_outlined_card_stays_glass_instead_of_going_solid(qapp, outlined):
    from infrastructure.common.qt.ui import styles
    from infrastructure.common.qt.ui.theme import GLASS_THEME, SIMPLE_THEME

    styles.use(GLASS_THEME)
    try:
        card = styles.make_card(300)
        assert GLASS_THEME.colors.card in card.styleSheet()
        assert card.graphicsEffect() is None
    finally:
        styles.use(SIMPLE_THEME)


def _mattes_in(widget):
    return [child for child in widget.children() if isinstance(child, glass.PaneMatte)]


def test_nothing_blurring_behind_mattes_the_panes_under_their_content(qtbot, outlined, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    widget.resize(500, 320)
    matte = _mattes_in(widget)[0]
    assert matte.geometry() == widget.rect()
    assert widget.children()[0] is matte


def test_a_compositor_blur_needs_no_matte(qtbot, outlined, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    assert len(_rims_in(widget)) == 1
    assert _mattes_in(widget) == []


def test_the_grain_stays_faint():
    from infrastructure.common.qt.ui import glass_matte
    grain = glass_matte._grain()
    alphas = {grain.pixelColor(x, y).alpha() for x in range(0, 160, 7) for y in range(0, 160, 7)}
    assert max(alphas) <= glass_matte._GRAIN_MAX_ALPHA
