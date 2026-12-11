"""Centred modal with the colours an animated wallpaper glows in: each picked from the palette, or all taken from a picture."""

from collections.abc import Callable
from enum import IntEnum
from functools import partial
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from domain.appearance.palette import Rgb, from_hex, to_hex
from domain.appearance.wallpaper import Animation, WallpaperSelection
from domain.input.pad_control import PadControl
from domain.menu.cursor import MenuCursor
from domain.menu.palette import TILE_COLORS
from domain.navigation import hints
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import style_choice_row
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.hover import ParkedCursorGate, bind_hover
from infrastructure.common.qt.ui.picture_preview import PicturePreview
from kasual_kit.navigation import Event
from .base_overlay import BaseOverlay
from .color_picker import ColorPicker
from .file_picker import PICTURES, FilePicker, folder_or_home

_CARD_WIDTH = 900
_ROW_SPACING = 8
_GROUND = 0


class _Group(IntEnum):
    SOURCES = 0
    COLORS = 1


class AnimationColors(BaseOverlay):
    closed = pyqtSignal()
    hints_changed = pyqtSignal(object)

    def __init__(
        self,
        title: str,
        selection: WallpaperSelection,
        animation: Animation,
        gamepad: PadControl,
        feedback: Feedback,
        dim: bool = True,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, dim=dim)
        self._selection = selection
        self._animation = animation
        self._group = _Group.COLORS
        self._source_index = 0
        self._sources: list[tuple[QPushButton, Callable[[], None]]] = []
        self._fields: list[ColorField] = []
        self._hover_gate = ParkedCursorGate()
        self._hover_gate.park_here()
        self._cursor = MenuCursor(
            count=lambda: len(self._fields),
            render=lambda _index: self._render(),
            on_activate=self._pick_color,
            on_dismiss=self._close,
            feedback=feedback,
        )
        self._build(title)
        self._cursor.reset(0)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    @property
    def fields(self) -> list[ColorField]:
        return self._fields

    def _build(self, title: str) -> None:
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = self.build_card(_CARD_WIDTH)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(40, 32, 40, 32)
        layout.setSpacing(_ROW_SPACING)
        heading = QLabel(title)
        heading.setStyleSheet(styles.label(24) + "padding-bottom: 10px;")
        layout.addWidget(heading)
        layout.addLayout(self._sources_row())
        layout.addSpacing(10)
        layout.addWidget(styles.separator())
        layout.addSpacing(10)
        for place, color in enumerate(self._colors()):
            field = ColorField(_color_label(place), to_hex(color))
            field.mousePressEvent = partial(self._pick_color_by_pointer, place)
            bind_hover(field, partial(self._hover_color, place))
            self._fields.append(field)
            layout.addWidget(field)
        outer.addWidget(card)

    def _sources_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(_ROW_SPACING * 2)
        for label, take in (
                (translate("Kasual Desktop", "Take colours from the system wallpaper"),
                 self._take_from_system),
                (translate("Kasual Desktop", "Take colours from a picture"), self._pick_picture)):
            button = QPushButton(label)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, take=take: take())
            bind_hover(button, partial(self._hover_source, len(self._sources)))
            self._sources.append((button, take))
            row.addWidget(button, 1)
        return row

    def _colors(self) -> tuple[Rgb, ...]:
        return self._selection.colors_of(self._animation).colors

    def _take_from_system(self) -> None:
        self._trail.press()
        self._selection.take_colors_from_system(self._animation)
        self._show_colors()
        self._feedback.play(Cue.SELECT)

    def _pick_picture(self) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Take colours from a picture"),
            folder_or_home(self._selection.folder_to_pick_from()), PICTURES,
            self._take_from_picture, self._gamepad, self._feedback, dim=False,
            preview=PicturePreview)
        picker.closed.connect(lambda: self.hints_changed.emit(hints.ANIMATION_COLORS))
        self.open_above(picker)
        self.hints_changed.emit(hints.FILE_PICKER)

    def _take_from_picture(self, picture: Path) -> None:
        self._selection.take_colors_from_picture(self._animation, str(picture))
        self._show_colors()

    def _pick_color(self, place: int) -> None:
        self.open_above(ColorPicker(
            _color_label(place), TILE_COLORS, to_hex(self._colors()[place]),
            partial(self._recolor, place), self._gamepad, self._feedback, dim=False))

    def _pick_color_by_pointer(self, place: int, _event) -> None:
        self._focus_color(place)
        self._pick_color(place)

    def _hover_color(self, place: int) -> None:
        if self._hover_gate.lets_through():
            self._focus_color(place)

    def _focus_color(self, place: int) -> None:
        if self._group == _Group.COLORS:
            self._cursor.hover(place)
        else:
            self._cursor.index = place
            self._focus(_Group.COLORS)

    def _recolor(self, place: int, picked: str) -> None:
        color = from_hex(picked)
        if color is not None:
            self._selection.recolor(self._animation, place, color)
            self._show_colors()

    def _show_colors(self) -> None:
        for place, (field, color) in enumerate(zip(self._fields, self._colors())):
            field.show_color(_color_label(place), to_hex(color))

    def _handle_pad(self, event: str) -> None:
        self._hover_gate.park_here()
        if event == Event.CANCEL:
            self._close()
        elif self._group == _Group.SOURCES:
            self._sources_nav(event)
        elif event == Event.UP and self._cursor.index == 0:
            self._focus(_Group.SOURCES)
        else:
            self._cursor.handle_pad(event)

    def _sources_nav(self, event: str) -> None:
        if event == Event.SELECT:
            self._sources[self._source_index][1]()
        elif event == Event.DOWN:
            self._focus(_Group.COLORS)
        elif event in (Event.LEFT, Event.RIGHT):
            step = -1 if event == Event.LEFT else 1
            self._hover_source((self._source_index + step) % len(self._sources))

    def _hover_source(self, index: int) -> None:
        moved = self._group != _Group.SOURCES or index != self._source_index
        self._group = _Group.SOURCES
        self._source_index = index
        self._render()
        if moved:
            self._feedback.play(Cue.CURSOR)

    def _focus(self, group: _Group) -> None:
        if group != self._group:
            self._group = group
            self._render()
            self._feedback.play(Cue.CURSOR)

    def _render(self) -> None:
        on_sources = self._group == _Group.SOURCES
        for index, (button, _take) in enumerate(self._sources):
            styles.style_dialog_button(button, role="secondary",
                                       focused=on_sources and index == self._source_index)
        for index, field in enumerate(self._fields):
            style_choice_row(field, selected=not on_sources and index == self._cursor.index)
        self._trail.move_to(self._sources[self._source_index][0] if on_sources
                            else self._fields[self._cursor.index])

    def _on_outside_click(self) -> None:
        self._close()

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()


def _color_label(place: int) -> str:
    if place == _GROUND:
        return translate("Kasual Desktop", "Background")
    return translate("Kasual Desktop", "Light {0}").format(place)
