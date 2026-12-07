"""The keys that stand in for the pad's buttons and directions."""

from PyQt6.QtCore import Qt

from kasual_kit.navigation import Event

KEY_EVENTS: dict[Qt.Key, Event] = {
    Qt.Key.Key_Up:           Event.UP,
    Qt.Key.Key_Down:         Event.DOWN,
    Qt.Key.Key_Left:         Event.LEFT,
    Qt.Key.Key_Right:        Event.RIGHT,
    Qt.Key.Key_Enter:        Event.SELECT,
    Qt.Key.Key_Return:       Event.SELECT,
    Qt.Key.Key_Escape:       Event.CANCEL,
    Qt.Key.Key_Space:        Event.ACTIONS,
    Qt.Key.Key_BracketLeft:  Event.SECTION_PREV,
    Qt.Key.Key_BracketRight: Event.SECTION_NEXT,
    Qt.Key.Key_Minus:        Event.VOLUME_DOWN,
    Qt.Key.Key_Equal:        Event.VOLUME_UP,
    Qt.Key.Key_PageUp:       Event.SCROLL_UP,
    Qt.Key.Key_PageDown:     Event.SCROLL_DOWN,
}
