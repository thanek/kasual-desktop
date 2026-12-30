"""What the pad does on each File Browser screen, for the hint bar along its bottom."""

from PyQt6.QtCore import QCoreApplication, QT_TRANSLATE_NOOP

from kasual_kit.hints import Button, ButtonHint, Direction, Hints

CONTEXT = "Hints"

_MENU = ButtonHint(Button.HOME, QT_TRANSLATE_NOOP("Hints", "Menu"))
_FILE = (ButtonHint(Button.LB, QT_TRANSLATE_NOOP("Hints", "File"), key="↑"),
         ButtonHint(Button.RB, QT_TRANSLATE_NOOP("Hints", "File"), key="↓"))
_CLOSE = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Close"), key="Esc")
_SELECT = ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Select"), key="Enter")
_BACK = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Back"), key="Esc")
_GO_HOME = ButtonHint(Button.Y, QT_TRANSLATE_NOOP("Hints", "Home"), key="H")
_GO_UP = ButtonHint(Button.B, QT_TRANSLATE_NOOP("Hints", "Up"), key="Esc")
_OPEN = ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Open"), key="Enter")
_NAVIGATE = QT_TRANSLATE_NOOP("Hints", "Navigate")

_ALL_WAYS = (Direction.LEFT, Direction.RIGHT, Direction.UP, Direction.DOWN)
_UP_DOWN = (Direction.UP, Direction.DOWN)
_LEFT_RIGHT = (Direction.LEFT, Direction.RIGHT)

FILES = Hints(
    directions=_ALL_WAYS, nav_label=_NAVIGATE, overlay=_MENU,
    actions=(_OPEN, ButtonHint(Button.X, QT_TRANSLATE_NOOP("Hints", "Sort"), key="S"), _GO_HOME, _GO_UP),
)

SIDEBAR = Hints(directions=_UP_DOWN, nav_label=_NAVIGATE, overlay=_MENU,
                actions=(_OPEN, _GO_HOME, _GO_UP))

TOPBAR = Hints(directions=_LEFT_RIGHT, nav_label=_NAVIGATE, overlay=_MENU,
               actions=(_SELECT, _BACK))

SORT_MENU = Hints(directions=_UP_DOWN, nav_label=_NAVIGATE, overlay=_MENU,
                  actions=(_SELECT, _BACK))

_ZOOM = (ButtonHint(Button.LT, QT_TRANSLATE_NOOP("Hints", "Zoom"), key="["),
         ButtonHint(Button.RT, QT_TRANSLATE_NOOP("Hints", "Zoom"), key="]"))

IMAGE = Hints(
    directions=(), overlay=_MENU, bumpers=_FILE, triggers=_ZOOM,
    actions=(ButtonHint(Button.X, QT_TRANSLATE_NOOP("Hints", "Rotate"), key="R"), _CLOSE),
)

VIDEO = Hints(
    directions=_LEFT_RIGHT, nav_label=QT_TRANSLATE_NOOP("Hints", "Seek"), overlay=_MENU, bumpers=_FILE,
    actions=(ButtonHint(Button.A, QT_TRANSLATE_NOOP("Hints", "Play/Pause"), key="Enter"),
             ButtonHint(Button.Y, QT_TRANSLATE_NOOP("Hints", "Mute"), key="H"), _CLOSE),
)

INFO = Hints(directions=(), overlay=_MENU, bumpers=_FILE, actions=(_CLOSE,))


def translated(label: str) -> str:
    return QCoreApplication.translate(CONTEXT, label)
