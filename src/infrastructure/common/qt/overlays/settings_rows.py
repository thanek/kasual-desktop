"""The rows the Configuration overlay lays out, and the widgets they are made of."""

from collections.abc import Callable
from dataclasses import dataclass

import qtawesome as qta
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from domain.shared.choice import Choice
from domain.shared.text import truncate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import MARK_SIZE, choice_row, choice_row_label
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch

_MAX_LABEL_CHARS = 44
_MARK_GLYPH = "fa5s.check"
_REFRESH_GLYPH = "fa5s.sync-alt"
_CAPTION_PX = 16


@dataclass(frozen=True)
class Side:
    glyph: str
    press: Callable[[], None]
    enabled: bool = True


@dataclass(frozen=True)
class Row:
    frame: QFrame
    activate: Callable[[], None]
    pickable: bool = True
    chosen: bool = False
    adjust: Callable[[int], None] | None = None
    options: Callable[[], None] | None = None
    sides: tuple[Side, ...] = ()
    side_buttons: tuple[QFrame, ...] = ()
    group: int = 0


@dataclass(frozen=True)
class ChoiceWidgets:
    frame: QFrame
    mark: QLabel
    label: QLabel


def choice_frame(choice: Choice, max_chars: int = _MAX_LABEL_CHARS) -> ChoiceWidgets:
    frame, layout = choice_row()
    mark = QLabel()
    mark.setFixedSize(MARK_SIZE, MARK_SIZE)
    mark.setStyleSheet("background: transparent;")
    show_mark(mark, choice.chosen)
    layout.addWidget(mark)
    label = QLabel(truncate(choice.label, max_chars))
    label.setStyleSheet(choice_row_label(pickable=choice.pickable))
    layout.addWidget(label, 1)
    return ChoiceWidgets(frame, mark, label)


def show_mark(mark: QLabel, chosen: bool) -> None:
    if chosen:
        mark.setPixmap(
            qta.icon(_MARK_GLYPH, color=styles.colors().accent).pixmap(MARK_SIZE, MARK_SIZE))
    else:
        mark.clear()


def show_choices(choices: list[Choice], rows: list[ChoiceWidgets]) -> None:
    for widgets, choice in zip(rows, choices):
        show_mark(widgets.mark, choice.chosen)
        widgets.label.setText(truncate(choice.label, _MAX_LABEL_CHARS))


def labelled_switch(text: str, on: bool) -> tuple[QFrame, QLabel, ToggleSwitch]:
    frame, layout = choice_row()
    label = QLabel(text)
    label.setStyleSheet(choice_row_label())
    switch = ToggleSwitch()
    switch.setFixedSize(switch.size())
    switch.set_on(on, animate=False)
    layout.addWidget(label, 1)
    layout.addWidget(switch)
    return frame, label, switch


def refresh_caption(text: str) -> QWidget:
    color = styles.colors().text_caption
    icon = QLabel()
    icon.setStyleSheet("background: transparent;")
    icon.setPixmap(qta.icon(_REFRESH_GLYPH, color=color).pixmap(MARK_SIZE, MARK_SIZE))
    caption = QLabel(text)
    caption.setStyleSheet(styles.label(_CAPTION_PX, color))
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(icon)
    layout.addWidget(caption)
    return holder
