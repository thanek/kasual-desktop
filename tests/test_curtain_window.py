"""Tests for the picture held over the screen while Kasual Desktop restarts."""

from PyQt6.QtGui import QPixmap

from infrastructure.common.qt.ui.curtain_window import CurtainWindow


def test_says_it_is_shown_once_drawn_and_fades_when_lifted(qtbot):
    curtain = CurtainWindow(QPixmap(8, 8))
    qtbot.addWidget(curtain)
    with qtbot.waitSignal(curtain.shown, timeout=2000):
        curtain.hold()
    with qtbot.waitSignal(curtain.lifted, timeout=2000):
        curtain.lift()
