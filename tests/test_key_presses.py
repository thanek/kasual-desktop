"""Key presses an app makes to itself land on its focused widget, or on its window."""

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QApplication, QLineEdit, QVBoxLayout, QWidget

from kasual_kit.key_presses import Key, press


class KeyRecorder(QWidget):
    def __init__(self):
        super().__init__()
        self.seen = []

    def event(self, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            self.seen.append((event.type(), event.key(), event.text()))
            return True
        return super().event(event)


@pytest.fixture
def nothing_has_focus(monkeypatch):
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: None))
    monkeypatch.setattr(QApplication, "activeWindow", staticmethod(lambda: None))


@pytest.fixture
def window(qapp, nothing_has_focus):
    widget = KeyRecorder()
    yield widget
    widget.deleteLater()


def test_window_gets_press_and_release_when_nothing_has_focus(window):
    press(Key.ENTER, window)
    assert window.seen == [
        (QEvent.Type.KeyPress, Qt.Key.Key_Return, "\r"),
        (QEvent.Type.KeyRelease, Qt.Key.Key_Return, "\r"),
    ]


def test_letters_carry_their_text(window):
    press(Key.H, window)
    assert window.seen[0] == (QEvent.Type.KeyPress, Qt.Key.Key_H, "h")


def test_focused_widget_gets_it_instead(qapp, qtbot):
    window = QWidget()
    qtbot.addWidget(window)
    field = QLineEdit(window)
    QVBoxLayout(window).addWidget(field)
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    field.setFocus()
    qtbot.waitUntil(lambda: qapp.focusWidget() is field)
    press(Key.S, window)
    assert field.text() == "s"
