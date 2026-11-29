"""What the pad does on each File Browser screen, for the hint bar along its bottom."""

from PyQt6.QtCore import QCoreApplication, QT_TRANSLATE_NOOP

from kasual_kit.hints import Button, ButtonHint, Direction, Hints

CONTEXT = "Hints"

_MENU = ButtonHint(Button.HOME, QT_TRANSLATE_NOOP("Hints", "Menu"))
_FILE = (ButtonHint(Button.LB, QT_TRANSLATE_NOOP("Hints", "File")),
         ButtonHint(Button.RB, QT_TRANSLATE_NOOP("Hints", "File")))
_CLOSE = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Close"))
_SELECT = ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Select"))
_BACK = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Back"))
_GO_HOME = ButtonHint(Button.Y, QT_TRANSLATE_NOOP("Hints", "Home"))
_GO_UP = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Up"))
_OPEN = ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Open"))
_NAVIGATE = QT_TRANSLATE_NOOP("Hints", "Navigate")

_ALL_WAYS = (Direction.LEFT, Direction.RIGHT, Direction.UP, Direction.DOWN)
_UP_DOWN = (Direction.UP, Direction.DOWN)
_LEFT_RIGHT = (Direction.LEFT, Direction.RIGHT)

FILES = Hints(
    directions=_ALL_WAYS, nav_label=_NAVIGATE, overlay=_MENU,
    actions=(_OPEN, ButtonHint(Button.X, QT_TRANSLATE_NOOP("Hints", "Sort")), _GO_HOME, _GO_UP),
)

SIDEBAR = Hints(directions=_UP_DOWN, nav_label=_NAVIGATE, overlay=_MENU,
                actions=(_OPEN, _GO_HOME, _GO_UP))

TOPBAR = Hints(directions=_LEFT_RIGHT, nav_label=_NAVIGATE, overlay=_MENU,
               actions=(_SELECT, _BACK))

SORT_MENU = Hints(directions=_UP_DOWN, nav_label=_NAVIGATE, overlay=_MENU,
                  actions=(_SELECT, _BACK))

_ZOOM = (ButtonHint(Button.LT, QT_TRANSLATE_NOOP("Hints", "Zoom")),
         ButtonHint(Button.RT, QT_TRANSLATE_NOOP("Hints", "Zoom")))

IMAGE = Hints(
    directions=(), overlay=_MENU, bumpers=_FILE, triggers=_ZOOM,
    actions=(ButtonHint(Button.X, QT_TRANSLATE_NOOP("Hints", "Rotate")), _CLOSE),
)

VIDEO = Hints(
    directions=_LEFT_RIGHT, nav_label=QT_TRANSLATE_NOOP("Hints", "Seek"), overlay=_MENU, bumpers=_FILE,
    actions=(ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Play/Pause")),
             ButtonHint(Button.Y, QT_TRANSLATE_NOOP("Hints", "Mute")), _CLOSE),
)

INFO = Hints(directions=(), overlay=_MENU, bumpers=_FILE, actions=(_CLOSE,))


def translated(label: str) -> str:
    return QCoreApplication.translate(CONTEXT, label)
