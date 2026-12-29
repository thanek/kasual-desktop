import sys

import pytest
from PyQt6.QtWidgets import QWidget

from domain.input.menu_shortcut import menu_shortcut_of
from domain.input.recall_buttons import RecallButton
from domain.input.vocabulary import OwnTrigger, Trigger
from kasual_kit.hints import Button, Direction
from kasual_kit.menu_shortcut import PRESS_OF_HOME, MenuShortcut

_PIPE = "kasual-desktop-apps-unit-test"


def test_the_default_is_a_press_of_home():
    assert menu_shortcut_of(Trigger.HOME_PRESS) == PRESS_OF_HOME


def test_an_own_combination_keeps_the_order_it_is_named_in():
    own = OwnTrigger(frozenset({RecallButton.DOWN, RecallButton.LB}), is_hold=True)
    assert menu_shortcut_of(own) == MenuShortcut((Button.LB, Direction.DOWN), is_hold=True)


@pytest.mark.parametrize("button", list(RecallButton))
def test_every_button_survives_the_way_to_an_app(button):
    shortcut = menu_shortcut_of(OwnTrigger(frozenset({button}), is_hold=False))
    assert MenuShortcut.from_json(shortcut.to_json()) == shortcut


@pytest.mark.skipif(sys.platform != "win32", reason="named pipes")
class TestAskingKasualDesktop:
    def test_an_app_hears_the_shortcut_in_effect_each_time_it_comes_forward(self, qtbot):
        from infrastructure.windows.apps_pipe import AppsPipe
        from kasual_kit.menu_shortcut_pipe import MenuShortcutOfAnActiveWindow
        from PyQt6.QtCore import QCoreApplication, QEvent
        in_effect = [menu_shortcut_of(Trigger.START_HOLD), menu_shortcut_of(Trigger.HOME_HOLD)]
        expected = list(in_effect)
        pipe = AppsPipe(lambda: in_effect.pop(0), name=_PIPE)
        window, heard = QWidget(), []
        qtbot.addWidget(window)
        MenuShortcutOfAnActiveWindow(window, heard.append, _PIPE)
        for times in (1, 2):
            QCoreApplication.sendEvent(window, QEvent(QEvent.Type.WindowActivate))
            qtbot.waitUntil(lambda: len(heard) == times, timeout=3000)
        assert heard == expected
        pipe.close()

    def test_without_kasual_desktop_nothing_changes(self, qtbot):
        from kasual_kit.menu_shortcut_pipe import ask_for_the_menu_shortcut
        window, heard = QWidget(), []
        qtbot.addWidget(window)
        ask_for_the_menu_shortcut(heard.append, window, "kasual-desktop-nobody-listens")
        qtbot.wait(100)
        assert heard == []
