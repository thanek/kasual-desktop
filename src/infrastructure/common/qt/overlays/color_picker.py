"""Centred modal for picking a colour from the palette, offered over the field that shows it, with optional extra choices above the swatches."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import IntEnum

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QKeyEvent, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from domain.input.pad_control import PadControl
from domain.menu.grid_cursor import GridCursor
from domain.shared.feedback import Cue, Feedback
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover
from infrastructure.common.qt.ui.nav_key_map import nav_key_map
from infrastructure.common.qt.ui.swatch_grid import (
    COLUMNS, SWATCH_GAP_PX, SWATCH_PX, SwatchGrid, grid_width, is_in_bottom_row, is_in_top_row,
)
from kasual_kit.navigation import Event
from .base_overlay import BaseOverlay

_CARD_SIDE_ROOM_PX = 160
_EXTRA_WIDTH_PX = 400
_EXTRA_SWATCH_PX = 28
_EXTRA_SWATCH_RADIUS_PX = 6


@dataclass(frozen=True)
class ColorExtra:
    value: str
    label: str
    color: str | None = None


class _Group(IntEnum):
    EXTRAS = 0
    PALETTE = 1


def _swatch_icon(color: str) -> QIcon:
    canvas = QPixmap(_EXTRA_SWATCH_PX, _EXTRA_SWATCH_PX)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(styles.qcolor(color))
    painter.drawRoundedRect(0, 0, _EXTRA_SWATCH_PX, _EXTRA_SWATCH_PX,
                            _EXTRA_SWATCH_RADIUS_PX, _EXTRA_SWATCH_RADIUS_PX)
    painter.end()
    return QIcon(canvas)


class ColorPicker(BaseOverlay):
    closed = pyqtSignal()

    def __init__(
        self,
        title: str,
        palette: Sequence[str],
        chosen: str | None,
        on_pick: Callable[[str], None],
        gamepad: PadControl,
        feedback: Feedback,
        extras: Sequence[ColorExtra] = (),
        parent: QWidget | None = None,
        dim: bool = True,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent, dim=dim)
        self._palette = tuple(palette)
        self._extras = tuple(extras)
        self._chosen = chosen
        self._on_pick = on_pick
        extra_values = [extra.value for extra in self._extras]
        self._group = _Group.EXTRAS if chosen in extra_values else _Group.PALETTE
        self._extra_index = extra_values.index(chosen) if chosen in extra_values else 0
        self._cursor = GridCursor(
            count=lambda: len(self._palette),
            columns=COLUMNS,
            render=lambda _index: self._render(),
            on_activate=self._pick_from_palette,
            on_dismiss=self._close,
            feedback=feedback,
        )
        self._build(title)
        self._cursor.reset(self._palette.index(chosen) if chosen in self._palette else 0)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    @property
    def focused_section(self) -> str:
        return self._group.name.lower()

    @property
    def palette(self) -> tuple[str, ...]:
        return self._palette

    @property
    def columns(self) -> int:
        return COLUMNS

    @property
    def color_under_cursor(self) -> str:
        if self._group == _Group.EXTRAS:
            return self._extras[self._extra_index].value
        return self._palette[self._cursor.index]

    def _build(self, title: str) -> None:
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = self.build_card(_CARD_SIDE_ROOM_PX + grid_width(len(self._palette)))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(20)
        layout.addWidget(self._title(title))
        self._extra_buttons = [self._extra_button(index) for index in range(len(self._extras))]
        if self._extra_buttons:
            layout.addLayout(self._extras_row())
            layout.addWidget(styles.separator())
        self._swatches = SwatchGrid(self._palette, self._pick_from_palette, self._hover_swatch)
        layout.addWidget(self._swatches)
        outer.addWidget(card)

    @staticmethod
    def _title(text: str) -> QLabel:
        title = QLabel(text)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(styles.label(24))
        return title

    def _extras_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SWATCH_GAP_PX)
        row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for button in self._extra_buttons:
            row.addWidget(button)
        return row

    def _extra_button(self, index: int) -> QPushButton:
        extra = self._extras[index]
        button = QPushButton(extra.label)
        button.setFixedSize(_EXTRA_WIDTH_PX, SWATCH_PX)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if extra.color is not None:
            button.setIcon(_swatch_icon(extra.color))
            button.setIconSize(QSize(_EXTRA_SWATCH_PX, _EXTRA_SWATCH_PX))
        button.clicked.connect(lambda _checked=False: self._pick(extra.value))
        bind_hover(button, lambda: self._hover_extra(index))
        return button

    def _handle_pad(self, event: str) -> None:
        if event == Event.CANCEL:
            self._close()
        elif event == Event.SECTION_PREV:
            self._focus(_Group.EXTRAS)
        elif event == Event.SECTION_NEXT:
            self._focus(_Group.PALETTE)
        elif self._group == _Group.EXTRAS:
            self._extras_nav(event)
        else:
            self._palette_nav(event)

    def _extras_nav(self, event: str) -> None:
        if event == Event.SELECT:
            self._pick(self._extras[self._extra_index].value)
        elif event == Event.DOWN:
            self._focus(_Group.PALETTE)
        elif event in (Event.LEFT, Event.RIGHT):
            step = -1 if event == Event.LEFT else 1
            self._hover_extra((self._extra_index + step) % len(self._extras))

    def _palette_nav(self, event: str) -> None:
        index = self._cursor.index
        if event == Event.UP and is_in_top_row(index):
            self._focus(_Group.EXTRAS)
        elif not (event == Event.DOWN and is_in_bottom_row(index, len(self._palette))):
            self._cursor.handle_pad(event)

    def _hover_extra(self, index: int) -> None:
        moved = self._group != _Group.EXTRAS or index != self._extra_index
        self._group = _Group.EXTRAS
        self._extra_index = index
        self._render()
        if moved:
            self._feedback.play(Cue.CURSOR)

    def _hover_swatch(self, index: int) -> None:
        self._focus(_Group.PALETTE)
        self._cursor.hover(index)

    def _focus(self, group: _Group) -> None:
        if group == self._group or (group == _Group.EXTRAS and not self._extras):
            return
        self._group = group
        self._render()
        self._feedback.play(Cue.CURSOR)

    def _render(self) -> None:
        on_extras = self._group == _Group.EXTRAS
        for index, (button, extra) in enumerate(zip(self._extra_buttons, self._extras)):
            styles.style_dialog_button(
                button,
                role="selected" if extra.value == self._chosen else "secondary",
                focused=on_extras and index == self._extra_index)
        self._swatches.render(focused=None if on_extras else self._cursor.index,
                              chosen=self._chosen)

    _KEY_MAP = {
        **nav_key_map(),
        Qt.Key.Key_BracketLeft:  Event.SECTION_PREV,
        Qt.Key.Key_BracketRight: Event.SECTION_NEXT,
    }

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mapped = self._KEY_MAP.get(event.key())
        if mapped is not None:
            self._handle_pad(mapped)

    def _on_outside_click(self) -> None:
        self._close()

    def _pick_from_palette(self, index: int) -> None:
        self._pick(self._palette[index])

    def _pick(self, color: str) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            self._on_pick(color)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
