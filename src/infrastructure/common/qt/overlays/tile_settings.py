"""Fullscreen overlay for editing a tile's per-tile settings."""

from collections.abc import Callable, Sequence
from enum import IntEnum

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from domain.input.pad_control import PadControl
from kasual_kit.navigation import Event
from domain.input.vocabulary import TileTrigger
from domain.menu.palette import palette_label
from domain.shared.choice import Choice
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.text import truncate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover
from infrastructure.common.qt.ui.choice_row import CHOICE_ROW_SIDE_MARGIN_PX, style_choice_row
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.picker_field import PickerField
from infrastructure.common.qt.ui.toggle_row import ToggleRow
from .base_overlay import BaseOverlay
from .choice_picker import ChoicePicker
from .color_picker import ColorPicker

_CARD_SIDE_ROOM_PX = 160
_ROW_WIDTH_PX = 812
_MAX_TITLE_CHARS = 40
_TOGGLE_FONT_PX = 20


class _Group(IntEnum):
    RECALL = 0
    MINIMIZE_ON_LAUNCH = 1
    COLOR = 2


def _section_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(styles.label(18, styles.colors().text_soft))
    return label


class TileSettings(BaseOverlay):
    def __init__(
        self,
        app_name: str,
        colors: Sequence[str],
        color: str | None,
        recall_choices: Callable[[], list[Choice[TileTrigger]]],
        minimizes_on_launch: bool,
        on_color_changed: Callable[[str], None],
        on_trigger_changed: Callable[[TileTrigger], None],
        on_minimize_on_launch_changed: Callable[[bool], None],
        on_closed: Callable[[], None],
        gamepad: PadControl,
        feedback: Feedback,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent)
        self._colors = tuple(colors)
        self._color = color
        self._recall_choices = recall_choices
        self._on_color_changed = on_color_changed
        self._on_trigger_changed = on_trigger_changed
        self._minimizes_on_launch = minimizes_on_launch
        self._on_minimize_on_launch_changed = on_minimize_on_launch_changed
        self._on_closed = on_closed

        self._active_group = _Group.RECALL
        self._picker: ColorPicker | None = None

        self._build(app_name)
        self._render_all()
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    @property
    def focused_section(self) -> str:
        return self._active_group.name.lower()

    @property
    def color(self) -> str | None:
        return self._color

    @property
    def picker(self) -> ColorPicker | None:
        return self._picker

    # ── Layout ───────────────────────────────────────────────────────────────

    def _build(self, app_name: str) -> None:
        card = self.build_card(self._card_width())
        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(20)

        layout.addWidget(self._build_title(app_name))
        layout.addWidget(_section_label(translate("Desktop", "Opening the Home Menu:")))
        layout.addWidget(self._build_recall_field(), alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(styles.separator())
        layout.addWidget(self._build_minimize_on_launch_row(), alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(styles.separator())
        layout.addWidget(_section_label(translate("Desktop", "Tile color:")))
        layout.addWidget(self._build_color_field(), alignment=Qt.AlignmentFlag.AlignCenter)

    @staticmethod
    def _card_width() -> int:
        return _CARD_SIDE_ROOM_PX + _ROW_WIDTH_PX

    def _build_title(self, app_name: str) -> QLabel:
        title = QLabel(translate("Desktop", "Settings — {0}")
                       .format(truncate(app_name, _MAX_TITLE_CHARS)))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(styles.label(24))
        return title

    def _build_recall_field(self) -> PickerField:
        self._recall_field = PickerField(self._recall_label())
        self._recall_field.setFixedWidth(_ROW_WIDTH_PX)
        self._recall_field.mousePressEvent = lambda _event: self._open_recall_picker()
        bind_hover(self._recall_field, self._focus_recall)
        return self._recall_field

    def _build_minimize_on_launch_row(self) -> ToggleRow:
        self._minimize_on_launch_row = ToggleRow(
            translate("Desktop", "Minimize the home screen when launching this app"),
            is_on=lambda: self._minimizes_on_launch,
            flip=self._flip_minimize_on_launch,
            font_px=_TOGGLE_FONT_PX,
            toggle_margin_px=CHOICE_ROW_SIDE_MARGIN_PX)
        self._minimize_on_launch_row.setFixedWidth(_ROW_WIDTH_PX)
        self._minimize_on_launch_row.clicked.connect(self._minimize_on_launch_row.flip)
        bind_hover(self._minimize_on_launch_row, self._focus_minimize_on_launch)
        return self._minimize_on_launch_row

    def _build_color_field(self) -> ColorField:
        self._color_field = ColorField(palette_label(self._color, self._colors), self._color)
        self._color_field.setFixedWidth(_ROW_WIDTH_PX)
        self._color_field.mousePressEvent = lambda _event: self._open_picker()
        bind_hover(self._color_field, self._focus_color)
        return self._color_field

    # ── Gamepad ──────────────────────────────────────────────────────────────

    def _handle_pad(self, event: str) -> None:
        if event == Event.CANCEL:
            self._close()
        elif event == Event.SECTION_PREV:
            self._switch_group(-1)
        elif event == Event.SECTION_NEXT:
            self._switch_group(+1)
        elif event == Event.SELECT:
            self._activate()
        elif event == Event.UP:
            self._switch_group(-1)
        elif event == Event.DOWN:
            self._switch_group(+1)

    # ── Pointer ──────────────────────────────────────────────────────────────

    def _on_outside_click(self) -> None:
        self._close()

    # ── Focus groups ─────────────────────────────────────────────────────────

    def _switch_group(self, delta: int) -> None:
        new = max(_Group.RECALL, min(self._active_group + delta, _Group.COLOR))
        if new == self._active_group:
            return
        self._active_group = _Group(new)
        self._render_all()
        self._feedback.play(Cue.CURSOR)

    def _activate(self) -> None:
        if self._active_group == _Group.RECALL:
            self._open_recall_picker()
        elif self._active_group == _Group.MINIMIZE_ON_LAUNCH:
            self._minimize_on_launch_row.flip()
        else:
            self._open_picker()

    def _focus_recall(self) -> None:
        self._focus(_Group.RECALL)

    def _focus_minimize_on_launch(self) -> None:
        self._focus(_Group.MINIMIZE_ON_LAUNCH)

    def _focus_color(self) -> None:
        self._focus(_Group.COLOR)

    def _focus(self, group: _Group) -> None:
        if self._active_group != group:
            self._feedback.play(Cue.CURSOR)
        self._active_group = group
        self._render_all()

    # ── Choosing / closing ───────────────────────────────────────────────────

    def _recall_label(self) -> str:
        return next(choice.label for choice in self._recall_choices() if choice.chosen)

    def _open_recall_picker(self) -> None:
        self._active_group = _Group.RECALL
        self._render_all()
        self.open_above(ChoicePicker(
            translate("Desktop", "Opening the Home Menu"), self._recall_choices(), self._choose_recall,
            self._gamepad, self._feedback, dim=False))

    def _choose_recall(self, trigger: TileTrigger) -> None:
        if any(choice.chosen and choice.value == trigger for choice in self._recall_choices()):
            return
        self._on_trigger_changed(trigger)
        self._recall_field.show_label(self._recall_label())

    def _flip_minimize_on_launch(self) -> None:
        self._active_group = _Group.MINIMIZE_ON_LAUNCH
        self._minimizes_on_launch = not self._minimizes_on_launch
        self._render_all()
        self._on_minimize_on_launch_changed(self._minimizes_on_launch)
        self._feedback.play(Cue.CURSOR)

    def _open_picker(self) -> None:
        self._active_group = _Group.COLOR
        self._render_all()
        self._picker = ColorPicker(
            translate("Desktop", "Tile color"), self._colors, self._color, self._choose_color,
            self._gamepad, self._feedback, dim=False)
        self._picker.closed.connect(self._forget_picker)
        self.open_above(self._picker)

    def _forget_picker(self) -> None:
        self._picker = None

    def _choose_color(self, color: str) -> None:
        if color == self._color:
            return
        self._color = color
        self._render_color_field()
        self._on_color_changed(color)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self._on_closed()

    # ── Rendering ────────────────────────────────────────────────────────────

    def _render_all(self) -> None:
        style_choice_row(self._recall_field, selected=self._active_group == _Group.RECALL)
        self._minimize_on_launch_row.set_selected(
            self._active_group == _Group.MINIMIZE_ON_LAUNCH)
        self._render_color_field()
        self._trail_focus()

    def _trail_focus(self) -> None:
        self._trail.move_to({
            _Group.RECALL: self._recall_field,
            _Group.MINIMIZE_ON_LAUNCH: self._minimize_on_launch_row,
            _Group.COLOR: self._color_field,
        }[self._active_group])

    def _render_color_field(self) -> None:
        self._color_field.show_color(palette_label(self._color, self._colors), self._color)
        style_choice_row(self._color_field, selected=self._active_group == _Group.COLOR)
