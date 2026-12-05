"""Fullscreen overlay for editing a tile's per-tile settings."""

from collections.abc import Callable, Sequence
from enum import IntEnum

import qtawesome as qta
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon, QKeyEvent, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout, QWidget

from domain.input.pad_control import PadControl
from kasual_kit.navigation import Event
from domain.input.vocabulary import Trigger
from domain.menu.palette import palette_label
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.text import truncate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover
from infrastructure.common.qt.ui.choice_row import style_choice_row
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.swatch_grid import SWATCH_GAP_PX, SWATCH_PX
from .base_overlay import BaseOverlay
from .color_picker import ColorPicker

_RECALL_BUTTON_WIDTH_PX = 400
_CARD_SIDE_ROOM_PX = 160
_ROW_WIDTH_PX = 2 * _RECALL_BUTTON_WIDTH_PX + SWATCH_GAP_PX
_MAX_TITLE_CHARS = 40

_RECALL_OPTIONS: tuple[tuple[str, str], ...] = (
    (translate("Desktop", "Pressing"), Trigger.CLICK),
    (translate("Desktop", "Holding"),  Trigger.HOLD_1S),
)

_HINT_BAR_HOME_GLYPH = "fa5s.home"
_GLYPH_DISC_PX = 40
_GLYPH_INNER_PX = 22
_GAP_BETWEEN_LABEL_AND_GLYPH_PX = 14

_KEY_EVENTS = {
    Qt.Key.Key_Return:       Event.SELECT,
    Qt.Key.Key_Enter:        Event.SELECT,
    Qt.Key.Key_Escape:       Event.CANCEL,
    Qt.Key.Key_Left:         Event.LEFT,
    Qt.Key.Key_Right:        Event.RIGHT,
    Qt.Key.Key_Up:           Event.UP,
    Qt.Key.Key_Down:         Event.DOWN,
    Qt.Key.Key_BracketLeft:  Event.SECTION_PREV,
    Qt.Key.Key_BracketRight: Event.SECTION_NEXT,
}


class _Group(IntEnum):
    RECALL = 0
    COLOR = 1


def _home_glyph_on_dark_disc() -> QIcon:
    canvas = QPixmap(_GAP_BETWEEN_LABEL_AND_GLYPH_PX + _GLYPH_DISC_PX, _GLYPH_DISC_PX)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(styles.qcolor(styles.colors().surface_hi))
    painter.drawEllipse(
        _GAP_BETWEEN_LABEL_AND_GLYPH_PX, 0, _GLYPH_DISC_PX, _GLYPH_DISC_PX)
    house = qta.icon(_HINT_BAR_HOME_GLYPH, color=styles.colors().text).pixmap(
        QSize(_GLYPH_INNER_PX, _GLYPH_INNER_PX))
    inset = (_GLYPH_DISC_PX - _GLYPH_INNER_PX) // 2
    painter.drawPixmap(_GAP_BETWEEN_LABEL_AND_GLYPH_PX + inset, inset, house)
    painter.end()
    return QIcon(canvas)


def _put_icon_after_label(btn: QPushButton, icon: QIcon) -> None:
    btn.setIcon(icon)
    btn.setIconSize(
        QSize(_GAP_BETWEEN_LABEL_AND_GLYPH_PX + _GLYPH_DISC_PX, _GLYPH_DISC_PX))
    btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)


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
        trigger: str,
        on_color_changed: Callable[[str], None],
        on_trigger_changed: Callable[[str], None],
        on_closed: Callable[[], None],
        gamepad: PadControl,
        feedback: Feedback,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent)
        self._colors = tuple(colors)
        self._color = color
        self._trigger = trigger
        self._on_color_changed = on_color_changed
        self._on_trigger_changed = on_trigger_changed
        self._on_closed = on_closed

        self._active_group = _Group.RECALL
        self._recall_index = self._index_of_current_trigger()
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
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = self.build_card(self._card_width())
        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(20)

        layout.addWidget(self._build_title(app_name))
        layout.addWidget(_section_label(translate("Desktop", "Call Kasual Desktop menu:")))
        layout.addLayout(self._build_recall_row())
        layout.addWidget(styles.separator())
        layout.addWidget(_section_label(translate("Desktop", "Tile color:")))
        layout.addWidget(self._build_color_field(), alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(card)

    @staticmethod
    def _card_width() -> int:
        return _CARD_SIDE_ROOM_PX + _ROW_WIDTH_PX

    def _build_title(self, app_name: str) -> QLabel:
        title = QLabel(translate("Desktop", "Settings — {0}")
                       .format(truncate(app_name, _MAX_TITLE_CHARS)))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(styles.label(24))
        return title

    def _build_recall_row(self) -> QLayout:
        row = QHBoxLayout()
        row.setSpacing(SWATCH_GAP_PX)
        row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        home_icon = _home_glyph_on_dark_disc()
        self._recall_buttons: list[QPushButton] = []
        for i, (label, _trigger) in enumerate(_RECALL_OPTIONS):
            btn = QPushButton(translate("Desktop", label))
            _put_icon_after_label(btn, home_icon)
            btn.setFixedSize(_RECALL_BUTTON_WIDTH_PX, SWATCH_PX)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(
                lambda _checked=False, idx=i: self._choose_recall(idx))
            bind_hover(btn, lambda idx=i: self._focus_recall(idx))
            row.addWidget(btn)
            self._recall_buttons.append(btn)
        return row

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
        elif self._active_group == _Group.RECALL:
            self._recall_nav(event)
        elif event == Event.UP:
            self._switch_group(-1)

    def _recall_nav(self, event: str) -> None:
        if event == Event.LEFT:
            self._choose_recall((self._recall_index - 1) % len(_RECALL_OPTIONS))
        elif event == Event.RIGHT:
            self._choose_recall((self._recall_index + 1) % len(_RECALL_OPTIONS))
        elif event == Event.DOWN:
            self._switch_group(+1)

    # ── Keyboard / mouse ─────────────────────────────────────────────────────

    def _on_outside_click(self) -> None:
        self._close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mapped = _KEY_EVENTS.get(event.key())
        if mapped is not None:
            self._handle_pad(mapped)

    # ── Focus groups ─────────────────────────────────────────────────────────

    def _switch_group(self, delta: int) -> None:
        new = max(_Group.RECALL, min(self._active_group + delta, _Group.COLOR))
        if new == self._active_group:
            return
        if new == _Group.RECALL:
            self._recall_index = self._index_of_current_trigger()
        self._active_group = _Group(new)
        self._render_all()
        self._feedback.play(Cue.CURSOR)

    def _activate(self) -> None:
        if self._active_group == _Group.RECALL:
            self._choose_recall(self._recall_index)
        else:
            self._open_picker()

    def _focus_recall(self, index: int) -> None:
        self._move_focus(_Group.RECALL, changed=self._recall_index != index)
        self._recall_index = index
        self._render_all()

    def _focus_color(self) -> None:
        self._move_focus(_Group.COLOR, changed=False)
        self._render_all()

    def _move_focus(self, group: _Group, *, changed: bool) -> None:
        if self._active_group != group or changed:
            self._feedback.play(Cue.CURSOR)
        self._active_group = group

    # ── Choosing / closing ───────────────────────────────────────────────────

    def _index_of_current_trigger(self) -> int:
        return [trigger for _label, trigger in _RECALL_OPTIONS].index(self._trigger)

    def _choose_recall(self, index: int) -> None:
        self._recall_index = index
        _label, trigger = _RECALL_OPTIONS[index]
        if trigger == self._trigger:
            self._render_recall()
            return
        self._trigger = trigger
        self._render_recall()
        self._on_trigger_changed(trigger)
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
        self._render_recall()
        self._render_color_field()

    def _render_recall(self) -> None:
        group_focused = self._active_group == _Group.RECALL
        for i, btn in enumerate(self._recall_buttons):
            _label, trigger = _RECALL_OPTIONS[i]
            styles.style_dialog_button(
                btn,
                role="selected" if trigger == self._trigger else "secondary",
                focused=group_focused and i == self._recall_index)

    def _render_color_field(self) -> None:
        self._color_field.show_color(palette_label(self._color, self._colors), self._color)
        style_choice_row(self._color_field, selected=self._active_group == _Group.COLOR)
