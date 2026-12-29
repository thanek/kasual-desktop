import gc
import json
from unittest.mock import MagicMock

import pytest
from PyQt6 import sip
from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QPushButton, QWidget

from domain.appearance.interface_effect import GEL, NO_EFFECT, SMOOTH, InterfaceEffectSelection
from infrastructure.common.catalog import preferences
from infrastructure.common.qt.desktop.app_tile import AppTile
from infrastructure.common.qt.overlays.confirm_dialog import ConfirmDialog
from infrastructure.common.qt.ui import effects
from infrastructure.common.qt.ui.glass import Pane
from kasual_kit.navigation import Event
from infrastructure.common.qt.ui.effects.effect import CENTRE, Direction, InterfaceEffect
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.effects.smooth import growing_in
from infrastructure.common.qt.ui.effects.sway import AT_REST, Pose, Sway, pane_in_motion, sway_of
from infrastructure.common.qt.ui.effects.wobble import Wobble, swing_at


class SpyEffect(InterfaceEffect):
    def __init__(self):
        self.seen = []

    def focus_lost(self, button, towards):
        self.seen.append(("lost", button, towards))

    def focus_gained(self, button, towards):
        self.seen.append(("gained", button, towards))

    def pressed(self, button):
        self.seen.append(("pressed", button))


class FakePreference:
    def __init__(self, stored=NO_EFFECT):
        self.stored = stored

    def chosen(self):
        return self.stored

    def set_chosen(self, effect):
        self.stored = effect


@pytest.fixture(autouse=True)
def still_again_afterwards():
    yield
    effects.wear(NO_EFFECT)


@pytest.fixture
def spy(monkeypatch):
    effect = SpyEffect()
    monkeypatch.setattr(effects, "_worn", effect)
    return effect


@pytest.fixture
def board(qtbot):
    board = QWidget()
    qtbot.addWidget(board)
    board.resize(400, 400)
    board.show()
    return board


def button_at(board, x, y):
    button = QPushButton("A", board)
    button.setGeometry(x, y, 80, 60)
    button.show()
    return button


@pytest.mark.parametrize("x, y, towards", [
    (300, 150, Direction.RIGHT), (0, 150, Direction.LEFT),
    (150, 0, Direction.UP), (170, 300, Direction.DOWN),
])
def test_the_left_button_learns_which_way_the_focus_went(board, spy, x, y, towards):
    left, entered = button_at(board, 150, 150), button_at(board, x, y)
    trail = FocusTrail()
    trail.move_to(left)
    trail.move_to(entered)
    assert spy.seen == [("lost", left, towards), ("gained", entered, towards)]


def test_repainting_the_same_focus_is_no_move(board, spy):
    trail, button = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(button)
    trail.move_to(button)
    assert spy.seen == []


def test_a_hidden_button_does_not_react(board, spy):
    trail, hidden = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(hidden)
    hidden.hide()
    trail.press()
    trail.move_to(button_at(board, 100, 0))
    assert spy.seen == []


def test_a_deleted_button_does_not_react(board, spy):
    trail, gone = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(gone)
    sip.delete(gone)
    trail.move_to(button_at(board, 100, 0))
    assert spy.seen == []


@pytest.mark.parametrize("width, height", [(0, 60), (80, 0)])
def test_a_button_folded_to_nothing_does_not_react(board, width, height):
    effects.wear(GEL)
    trail, folded = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(folded)
    folded.resize(width, height)
    trail.press()
    trail.move_to(button_at(board, 100, 0))
    assert folded.isVisible()
    assert folded.graphicsEffect() is None


def test_a_press_reaches_the_focused_button(board, spy):
    trail, button = FocusTrail(), button_at(board, 0, 0)
    trail.press()
    trail.move_to(button)
    trail.press()
    assert spy.seen == [("pressed", button)]


def test_without_an_effect_buttons_stay_still(board):
    trail, left = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(left)
    trail.press()
    trail.move_to(button_at(board, 100, 0))
    assert left.graphicsEffect() is None


def _inked_columns_beside(board, button):
    picture = board.grab().toImage()
    ground = picture.pixelColor(399, 399)
    middle = button.geometry().center().y()
    return sum(picture.pixelColor(x, middle) != ground
               for x in range(button.geometry().right() + 1, button.geometry().right() + 25))


def test_gel_bulges_after_the_focus_and_settles(board, qtbot):
    effects.wear(GEL)
    left = button_at(board, 100, 100)
    left.setStyleSheet("background: red; border: none;")
    trail = FocusTrail()
    trail.move_to(left)
    trail.move_to(button_at(board, 300, 100))
    qtbot.waitUntil(lambda: _inked_columns_beside(board, left) > 5)
    qtbot.waitUntil(lambda: not left.graphicsEffect().isEnabled(), timeout=3000)
    assert _inked_columns_beside(board, left) == 0


def test_gel_leaves_a_foreign_effect_alone(board):
    effects.wear(GEL)
    button = button_at(board, 0, 0)
    glow = QGraphicsDropShadowEffect(button)
    button.setGraphicsEffect(glow)
    trail = FocusTrail()
    trail.move_to(button)
    trail.press()
    assert button.graphicsEffect() is glow


def test_a_press_wobbles_a_gel_button(board):
    effects.wear(GEL)
    button = button_at(board, 0, 0)
    trail = FocusTrail()
    trail.move_to(button)
    trail.press()
    assert isinstance(button.graphicsEffect(), Wobble)


def test_collecting_garbage_amid_a_wobble_does_not_stop_it(board, qtbot):
    effects.wear(GEL)
    trail = FocusTrail()
    for x in range(0, 300, 100):
        trail.move_to(button_at(board, x, 0))
    gc.collect()
    wobbles = [button.graphicsEffect() for button in board.findChildren(QPushButton)][:2]
    assert all(isinstance(each, Wobble) for each in wobbles)
    qtbot.waitUntil(lambda: not any(each.isEnabled() for each in wobbles), timeout=3000)


def test_the_swing_starts_and_ends_at_rest_and_rebounds():
    swings = [swing_at(step / 100) for step in range(101)]
    assert swings[0] == 0 and swings[-1] == pytest.approx(0)
    assert max(swings) == pytest.approx(1, abs=0.01)
    assert -0.6 < min(swings) < -0.1


def test_the_chosen_effect_is_worn_from_the_start_and_at_once_when_changed():
    worn, preference = [], FakePreference(GEL)
    selection = InterfaceEffectSelection(preference, worn.append)
    selection.choose(NO_EFFECT)
    assert (worn, preference.stored) == ([GEL, NO_EFFECT], NO_EFFECT)
    assert [(choice.label, choice.chosen) for choice in selection.choices()] == [
        ("No effect", True), ("Smooth", False), ("Gel", False)]


def test_the_preference_starts_smooth_survives_and_ignores_nonsense(monkeypatch):
    stored = {}
    monkeypatch.setattr(preferences, "_read", lambda: dict(stored))
    monkeypatch.setattr(preferences, "_write", lambda data: stored.update(json.loads(json.dumps(data))))
    preference = preferences.DesktopInterfaceEffectPreference()
    assert preference.chosen() == SMOOTH
    preference.set_chosen(GEL)
    assert preference.chosen() == GEL
    stored["interface_effect"] = "lava"
    assert preference.chosen() == SMOOTH


def _card(board, shadowed=False):
    card = QWidget(board)
    card.setStyleSheet("background: red;")
    card.setGeometry(100, 100, 200, 200)
    if shadowed:
        card.setGraphicsEffect(QGraphicsDropShadowEffect(card))
    card.show()
    return card


@pytest.mark.parametrize("effect", [SMOOTH, GEL])
@pytest.mark.parametrize("shadowed", [False, True])
def test_a_panel_enters_smaller_and_comes_to_rest(board, qtbot, shadowed, effect):
    effects.wear(effect)
    card = _card(board, shadowed)
    effects.worn().panel_enters(card, CENTRE)
    sway = sway_of(card)
    assert sway.pose.width < 1 and sway.pose.opacity == 0
    qtbot.waitUntil(lambda: sway.pose == AT_REST, timeout=3000)
    assert board.grab().toImage().pixelColor(200, 200).name() == "#ff0000"


@pytest.mark.parametrize("effect", [SMOOTH, GEL])
def test_a_panel_at_rest_still_casts_its_shadow(board, qtbot, effect):
    board.setStyleSheet("background: white;")
    effects.wear(effect)
    card = _card(board, shadowed=True)
    card.graphicsEffect().setOffset(0, 8)
    effects.worn().panel_enters(card, CENTRE)
    qtbot.waitUntil(lambda: sway_of(card).pose == AT_REST, timeout=3000)
    below = board.grab().toImage().pixelColor(200, 302)
    assert below.lightness() < 200


@pytest.mark.parametrize("effect", [SMOOTH, GEL])
def test_a_glowing_widget_shows_on_a_shadowed_panel_at_rest(board, qtbot, effect):
    effects.wear(effect)
    card = _card(board, shadowed=True)
    effects.worn().panel_enters(card, CENTRE)
    qtbot.waitUntil(lambda: sway_of(card).pose == AT_REST, timeout=3000)
    glowing = QWidget(card)
    glowing.setStyleSheet("background: blue;")
    glowing.setGeometry(50, 50, 100, 100)
    glowing.setGraphicsEffect(QGraphicsDropShadowEffect(glowing))
    glowing.show()
    assert board.grab().toImage().pixelColor(200, 200).name() == "#0000ff"


@pytest.mark.parametrize("effect", [SMOOTH, GEL])
def test_a_panel_at_rest_casts_its_shadow_wherever_it_moves(board, qtbot, effect):
    board.setStyleSheet("background: white;")
    effects.wear(effect)
    card = _card(board, shadowed=True)
    card.graphicsEffect().setOffset(0, 8)
    effects.worn().panel_enters(card, CENTRE)
    qtbot.waitUntil(lambda: sway_of(card).pose == AT_REST, timeout=3000)
    card.move(50, 50)
    below = board.grab().toImage().pixelColor(150, 252)
    assert below.lightness() < 200


@pytest.mark.parametrize("effect", [SMOOTH, GEL])
def test_a_panel_is_gone_only_after_it_left(board, qtbot, effect):
    effects.wear(effect)
    card, gone = _card(board), []
    effects.worn().panel_leaves(card, CENTRE, lambda: gone.append(True))
    gc.collect()
    assert gone == []
    qtbot.waitUntil(lambda: gone == [True], timeout=3000)


def test_without_an_effect_a_panel_is_gone_at_once(board):
    card, gone = _card(board), []
    effects.worn().panel_enters(card, CENTRE)
    effects.worn().panel_leaves(card, CENTRE, lambda: gone.append(True))
    assert gone == [True] and card.graphicsEffect() is None


def test_the_glass_shrinks_with_its_panel_and_waits_until_it_can_be_seen(board):
    card = _card(board)
    pane = Pane(card.geometry(), 10)
    sway = Sway(card, CENTRE)
    sway.pose = Pose(0.5, 0.5, 1.0)
    assert pane_in_motion(pane, card).rect == QRect(150, 150, 100, 100)
    sway.pose = Pose(0.5, 0.5, 0.2)
    assert pane_in_motion(pane, card) is None


def test_a_closed_gel_dialog_answers_at_once_and_leaves_later(mock_gamepad, qtbot):
    effects.wear(GEL)
    answers = []
    dialog = ConfirmDialog("?", lambda: answers.append("yes"), lambda: answers.append("no"),
                           mock_gamepad, MagicMock())
    dialog._handle_pad(Event.SELECT)
    assert answers == ["yes"] and dialog.isVisible()
    qtbot.waitUntil(lambda: sip.isdeleted(dialog) or not dialog.isVisible(), timeout=3000)


def test_smooth_leaves_buttons_alone_and_never_overshoots(board):
    effects.wear(SMOOTH)
    trail, left = FocusTrail(), button_at(board, 0, 0)
    trail.move_to(left)
    trail.press()
    trail.move_to(button_at(board, 100, 0))
    assert left.graphicsEffect() is None
    widths = [growing_in(step / 50).width for step in range(51)]
    assert widths == sorted(widths) and widths[-1] == 1


def test_smooth_grows_a_tile_more_slowly(qtbot):
    durations = []
    for effect in (NO_EFFECT, SMOOTH):
        effects.wear(effect)
        tile = AppTile("A", "fa5s.gamepad", "#8e44ad")
        qtbot.addWidget(tile)
        tile.set_selected(True)
        durations.append(tile._scale_anim.duration())
    assert durations[0] < durations[1]
