"""The rounded bar of pad hints, drawn with the glyphs of the pad in the player's hands."""

from __future__ import annotations

import os
from collections.abc import Callable

import qtawesome as qta
from PyQt6.QtCore import QEvent, QObject, QSize, Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

from kasual_kit.hints import Button, ButtonHint, Direction, Hints
from kasual_kit.pad_controls import PadFamily
from kasual_kit.palette import CHROME_BG, HINT_TEXT, SURFACE_HI

CARD_WIDTH = 832
SIDE_MARGIN = 16
HINT_BAR_MARGIN_ENV = "KD_HINT_BAR_MARGIN"
_MARGIN_WITHOUT_KASUAL_DESKTOP = 10

GLYPH_SIZE = 26
ICON_PX    = 15
BAR_HEIGHT = 60
BAR_RADIUS = BAR_HEIGHT // 2

_CLUSTER_GAP = 20
_ACTION_GAP  = 22

_ARROWS = {
    Direction.LEFT:  "fa5s.arrow-left",
    Direction.RIGHT: "fa5s.arrow-right",
    Direction.UP:    "fa5s.arrow-up",
    Direction.DOWN:  "fa5s.arrow-down",
}

_FACE_BUTTONS: dict[PadFamily, dict[Button, tuple[str, str, str]]] = {
    PadFamily.XBOX: {
        Button.A: ("A", "#3a9b35", "white"),
        Button.B: ("B", "#cc3a3a", "white"),
        Button.X: ("X", "#2f6fd1", "white"),
        Button.Y: ("Y", "#e0b00f", "black"),
    },
    PadFamily.PLAYSTATION: {
        Button.A: ("✕", SURFACE_HI, "#8fb4f0"),
        Button.B: ("○", SURFACE_HI, "#f07a7a"),
        Button.X: ("□", SURFACE_HI, "#f09ad0"),
        Button.Y: ("△", SURFACE_HI, "#6fd3ae"),
    },
    PadFamily.NINTENDO: {
        Button.A: ("B", SURFACE_HI, "white"),
        Button.B: ("A", SURFACE_HI, "white"),
        Button.X: ("Y", SURFACE_HI, "white"),
        Button.Y: ("X", SURFACE_HI, "white"),
    },
}

_SHOULDER_BUTTONS: dict[PadFamily, dict[Button, str]] = {
    PadFamily.XBOX:        {Button.LB: "LB", Button.RB: "RB", Button.LT: "LT", Button.RT: "RT"},
    PadFamily.PLAYSTATION: {Button.LB: "L1", Button.RB: "R1", Button.LT: "L2", Button.RT: "R2"},
    PadFamily.NINTENDO:    {Button.LB: "L",  Button.RB: "R",  Button.LT: "ZL", Button.RT: "ZR"},
}

_ICON_BUTTONS = {
    Button.START: "fa5s.bars",
    Button.HOME:  "fa5s.home",
}


def glyph_text(button: Button, family: PadFamily) -> str:
    if button in _FACE_BUTTONS[family]:
        return _FACE_BUTTONS[family][button][0]
    return _SHOULDER_BUTTONS[family].get(button, "")


def _as_written(text: str) -> str:
    return text


class HintBarWidget(QWidget):
    def __init__(self, translate: Callable[[str], str] = _as_written,
                 shows_triggers: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translate = translate
        self._shows_triggers = shows_triggers
        self._family = PadFamily.XBOX
        self._hints: Hints | None = None
        self.setObjectName("hintbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(BAR_HEIGHT)
        self.setStyleSheet(f"#hintbar {{ background-color: {CHROME_BG}; border-radius: {BAR_RADIUS}px; }}")
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(20, 0, 20, 0)
        self._row.setSpacing(0)

    @property
    def family(self) -> PadFamily:
        return self._family

    def show_hints(self, hints: Hints) -> None:
        if hints is self._hints:
            return
        self._hints = hints
        self._rebuild()

    def use_family(self, family: PadFamily) -> None:
        if family is self._family:
            return
        self._family = family
        self._rebuild()

    def glyph_text(self, button: Button) -> str:
        return glyph_text(button, self._family)

    def _rebuild(self) -> None:
        self._clear()
        hints = self._hints
        if hints is None:
            return
        if hints.directions:
            self._add_cluster(self._directions(hints.directions, hints.nav_label))
        if hints.adjust:
            self._add_cluster(self._directions(hints.adjust, hints.adjust_label))
        if hints.bumpers:
            self._add_cluster(self._pair(hints.bumpers))
        if hints.triggers and self._shows_triggers:
            self._add_cluster(self._pair(hints.triggers))
        if hints.overlay is not None:
            self._row.addWidget(self._hint(hints.overlay))
        self._row.addStretch(1)
        for index, action in enumerate(hints.actions):
            if index:
                self._row.addSpacing(_ACTION_GAP)
            self._row.addWidget(self._hint(action))
        self._show_the_new_glyphs_before_painting()
        self._row.activate()
        self.repaint()

    def _show_the_new_glyphs_before_painting(self) -> None:
        for index in range(self._row.count()):
            widget = self._row.itemAt(index).widget()
            if widget is not None:
                widget.show()

    def _add_cluster(self, cluster: QWidget) -> None:
        self._row.addWidget(cluster)
        self._row.addSpacing(_CLUSTER_GAP)

    def _clear(self) -> None:
        while self._row.count():
            widget = self._row.takeAt(0).widget()
            if widget is not None:
                # setParent(None) instead would flash each old glyph as a top-level window on KWin.
                widget.hide()
                widget.deleteLater()

    def _hint(self, hint: ButtonHint) -> QWidget:
        return _holder([self._button_glyph(hint.button), self._label(hint.label)], spacing=8)

    def _directions(self, directions: tuple[Direction, ...], label: str) -> QWidget:
        return _holder([*(_arrow(direction) for direction in directions), self._label(label)],
                       spacing=4, gap_before_last=4)

    def _pair(self, pair: tuple[ButtonHint, ...]) -> QWidget:
        return _holder([*(self._button_glyph(hint.button) for hint in pair), self._label(pair[0].label)],
                       spacing=4, gap_before_last=4)

    def _button_glyph(self, button: Button) -> QLabel:
        face = _FACE_BUTTONS[self._family].get(button)
        if face is not None:
            return _disc_letter(*face)
        shoulder = _SHOULDER_BUTTONS[self._family].get(button)
        if shoulder is not None:
            return _pill(shoulder)
        return _disc_icon(_ICON_BUTTONS[button])

    def _label(self, text: str) -> QLabel:
        label = QLabel(self._translate(text))
        label.setStyleSheet(f"color: {HINT_TEXT}; font-size: 14px; background: transparent;")
        return label


class BottomDock(QObject):
    def __init__(self, bar: QWidget, host: QWidget) -> None:
        super().__init__(bar)
        self._bar = bar
        self._host = host
        bar.setParent(host)
        host.installEventFilter(self)
        self._place()
        bar.raise_()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._host and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._place()
            self._bar.raise_()
        return False

    def _place(self) -> None:
        width = min(CARD_WIDTH, self._host.width() - 2 * SIDE_MARGIN)
        self._bar.setGeometry(
            (self._host.width() - width) // 2,
            self._host.height() - BAR_HEIGHT - kasual_desktop_bottom_margin(),
            width, BAR_HEIGHT,
        )


def kasual_desktop_bottom_margin() -> int:
    try:
        return int(os.environ[HINT_BAR_MARGIN_ENV])
    except (KeyError, ValueError):
        return _MARGIN_WITHOUT_KASUAL_DESKTOP


def _holder(widgets: list[QWidget], spacing: int, gap_before_last: int = 0) -> QWidget:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(spacing)
    for widget in widgets[:-1]:
        row.addWidget(widget)
    row.addSpacing(gap_before_last)
    row.addWidget(widgets[-1])
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    holder.setLayout(row)
    return holder


def _arrow(direction: Direction) -> QLabel:
    label = QLabel()
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setStyleSheet("background: transparent;")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setPixmap(qta.icon(_ARROWS[direction], color="white").pixmap(QSize(ICON_PX + 3, ICON_PX + 3)))
    return label


def _pill(text: str) -> QLabel:
    label = QLabel(text)
    label.setFixedSize(GLYPH_SIZE + 12, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background-color: {SURFACE_HI}; color: white; border-radius: {GLYPH_SIZE // 2}px;"
        " font-weight: bold; font-size: 12px;"
    )
    return label


def _disc_letter(letter: str, background: str, foreground: str) -> QLabel:
    label = QLabel(letter)
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background-color: {background}; color: {foreground}; border-radius: {GLYPH_SIZE // 2}px;"
        " font-weight: bold; font-size: 14px;"
    )
    return label


def _disc_icon(glyph: str) -> QLabel:
    label = QLabel()
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(f"background-color: {SURFACE_HI}; border-radius: {GLYPH_SIZE // 2}px;")
    label.setPixmap(qta.icon(glyph, color="white").pixmap(QSize(ICON_PX, ICON_PX)))
    return label
