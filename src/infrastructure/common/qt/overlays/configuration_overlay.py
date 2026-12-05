"""Centred modal with Kasual Desktop's settings."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

import qtawesome as qta
from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent, QShowEvent
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from domain.appearance.accent import NAMED_ACCENTS, AccentSelection, accent_color, accent_label
from domain.appearance.roundness import Roundness, RoundnessSelection
from domain.appearance.theme import ThemeSelection
from domain.audio.kasual_output import OutputPicker, output_choices
from domain.display.choices import screen_choices
from domain.display.selection import DisplaySelection
from domain.input.pad_control import PadControl
from domain.navigation import hints as home_hints
from kasual_kit.hints import Hints
from kasual_kit.navigation import Event
from domain.menu.cursor import MenuCursor
from domain.shared.choice import Choice
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.text import truncate
from domain.system.actions import ACTIONS, CONFIGURATION
from domain.system.autostart import Autostart, autostart_label
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row, choice_row_label, style_choice_row,
)
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.nav_key_map import nav_key_map
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
from .base_overlay import BaseOverlay
from .color_picker import ColorExtra, ColorPicker

_CARD_WIDTH       = 640
_ROWS_SHOWN_AT_ONCE = 3
_ROW_SPACING      = 8
_GAP_BEFORE_SCROLLBAR = 8
_MAX_LABEL_CHARS  = 44
_MARK_GLYPH = "fa5s.check"
_SLIDER_VALUE_WIDTH = 150


@dataclass(frozen=True)
class _Row:
    frame: QFrame
    section: int
    activate: Callable[[], None]
    pickable: bool = True
    chosen: bool = False
    adjust: Callable[[int], None] | None = None


class ConfigurationOverlay(BaseOverlay):
    closed = pyqtSignal()
    hints_changed = pyqtSignal(object)

    def __init__(
        self,
        gamepad: PadControl,
        displays: DisplaySelection,
        audio_output: OutputPicker,
        feedback: Feedback,
        autostart: Autostart | None = None,
        theme_selection: ThemeSelection | None = None,
        accent_selection: AccentSelection | None = None,
        roundness_selection: RoundnessSelection | None = None,
        parent: QWidget | None = None,
        dim: bool = True,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent, dim=dim)
        self._rows: list[_Row] = []
        self._row_to_return_to: list[int] = []
        self._scrolled_lists: list[QScrollArea] = []
        self._roundness_selection = roundness_selection
        self._hints = home_hints.CONFIGURATION
        self._cursor = MenuCursor(
            count=lambda: len(self._rows),
            render=self._render_selection,
            on_activate=self._activate,
            on_dismiss=self._close,
            feedback=feedback,
            is_selectable=lambda index: self._rows[index].pickable,
        )

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = self.build_card(_CARD_WIDTH)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 28, 36, 28)
        layout.setSpacing(18)
        layout.addLayout(self._title_row())

        self._sections = QVBoxLayout()
        self._sections.setSpacing(_ROW_SPACING)
        self._add_section(translate("Kasual Desktop", "Screen"),
                          screen_choices(displays), displays.choose)
        if audio_output.options():
            self._separate_sections()
            self._add_section(translate("Kasual Desktop", "Audio output"),
                              output_choices(audio_output), audio_output.choose)
        if theme_selection is not None:
            self._separate_sections()
            self._add_section(translate("Kasual Desktop", "Theme"),
                              theme_selection.choices(), theme_selection.choose)
        if accent_selection is not None:
            self._separate_sections()
            self._add_accent_section(accent_selection)
        if roundness_selection is not None:
            self._separate_sections()
            self._add_roundness_section(roundness_selection)
        if autostart is not None:
            self._separate_sections()
            self._add_startup_section(autostart)
        layout.addLayout(self._sections)

        outer.addWidget(card)

        self._cursor.reset(self._initially_selected())
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _title_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(qta.icon(ACTIONS[CONFIGURATION].icon, color=styles.colors().text).pixmap(28, 28))
        icon.setStyleSheet("background: transparent;")
        title = QLabel(translate("Kasual Desktop", "Configuration"))
        title.setStyleSheet(styles.label(24))
        row.addWidget(icon)
        row.addWidget(title)
        row.addStretch()
        return row

    def _add_section(self, title: str, choices: list[Choice], pick: Callable) -> None:
        section = self._open_section(title)
        frames = [self._choice_frame(choice) for choice in choices]
        self._sections.addWidget(self._list_of(frames))
        for frame, choice in zip(frames, choices):
            self._register(_Row(
                frame,
                section,
                activate=partial(self._close_and, partial(pick, choice.value)),
                pickable=choice.pickable,
                chosen=choice.chosen,
            ))
        self._row_to_return_to[section] = self._row_to_start_from(section)

    def _open_section(self, title: str) -> int:
        self._sections.addWidget(self._section_label(title))
        self._row_to_return_to.append(len(self._rows))
        return len(self._row_to_return_to) - 1

    def _row_to_start_from(self, section: int) -> int:
        pickable = [index for index, row in enumerate(self._rows)
                    if row.section == section and row.pickable]
        return next((index for index in pickable if self._rows[index].chosen), pickable[0])

    def _list_of(self, frames: list[QFrame]) -> QWidget:
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_ROW_SPACING)
        for frame in frames:
            layout.addWidget(frame)
        if len(frames) <= _ROWS_SHOWN_AT_ONCE:
            return content
        layout.setContentsMargins(0, 0, _GAP_BEFORE_SCROLLBAR, 0)
        return self._scrolling(content, frames[0])

    def _scrolling(self, content: QWidget, typical_row: QFrame) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(styles.flat_scrollbar())
        content.ensurePolished()
        scroll.setFixedHeight(
            _ROWS_SHOWN_AT_ONCE * typical_row.sizeHint().height()
            + (_ROWS_SHOWN_AT_ONCE - 1) * _ROW_SPACING)
        self._scrolled_lists.append(scroll)
        return scroll

    def _add_startup_section(self, autostart: Autostart) -> None:
        switch = ToggleSwitch()
        switch.setFixedSize(switch.size())
        switch.set_on(autostart.is_enabled(), animate=False)
        section = self._open_section(translate("Kasual Desktop", "Startup"))
        frame = self._switch_frame(autostart_label(), switch)
        self._sections.addWidget(frame)
        self._register(_Row(
            frame, section, activate=partial(self._flip, autostart, switch)))

    def _add_accent_section(self, selection: AccentSelection) -> None:
        section = self._open_section(translate("Kasual Desktop", "Accent colour"))
        frame = ColorField(accent_label(selection.chosen()), accent_color(selection.chosen(), None))
        self._sections.addWidget(frame)
        self._register(_Row(frame, section, activate=partial(self._pick_accent, selection)))

    def _pick_accent(self, selection: AccentSelection) -> None:
        self.open_above(ColorPicker(
            translate("Kasual Desktop", "Accent colour"), selection.palette, selection.chosen(),
            lambda accent: self._close_and(partial(selection.choose, accent)),
            self._gamepad, self._feedback,
            extras=[ColorExtra(accent, accent_label(accent), accent_color(accent, None))
                    for accent in NAMED_ACCENTS],
            dim=False))

    def _add_roundness_section(self, selection: RoundnessSelection) -> None:
        section = self._open_section(translate("Kasual Desktop", "Rounded corners"))
        frame, layout = choice_row()
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(Roundness.OFF, Roundness.MAXIMAL)
        slider.setPageStep(1)
        slider.setValue(selection.chosen())
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.setStyleSheet(styles.slider())
        value = QLabel(selection.chosen().label)
        value.setFixedWidth(_SLIDER_VALUE_WIDTH)
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value.setStyleSheet(choice_row_label())
        layout.addWidget(slider, 1)
        layout.addWidget(value)
        self._sections.addWidget(frame)

        def show(roundness: Roundness) -> None:
            with QSignalBlocker(slider):
                slider.setValue(roundness)
            value.setText(roundness.label)

        def choose(roundness: Roundness) -> None:
            if selection.choose(roundness):
                show(roundness)
                self._feedback.play(Cue.CURSOR)

        row_index = len(self._rows)

        def drag(raw: int) -> None:
            self._cursor.hover(row_index)
            choose(Roundness(raw))

        slider.valueChanged.connect(drag)
        self._register(_Row(frame, section, activate=lambda: None,
                            adjust=lambda step: choose(selection.chosen().adjusted(step))))

    @property
    def hints(self) -> Hints:
        return self._hints

    def _separate_sections(self) -> None:
        self._sections.addSpacing(10)
        self._sections.addWidget(styles.separator())
        self._sections.addSpacing(10)

    def _register(self, row: _Row) -> None:
        index = len(self._rows)
        if row.pickable:
            row.frame.mousePressEvent = lambda _event: self._activate_by_pointer(index)
        self._rows.append(row)

    @staticmethod
    def _section_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(styles.label(16, styles.colors().text_caption))
        return label

    @staticmethod
    def _switch_frame(text: str, switch: ToggleSwitch) -> QFrame:
        frame, layout = choice_row()
        label = QLabel(text)
        label.setStyleSheet(choice_row_label())
        layout.addWidget(label, 1)
        layout.addWidget(switch)
        return frame

    @staticmethod
    def _choice_frame(choice: Choice) -> QFrame:
        frame, layout = choice_row()
        mark = QLabel()
        mark.setFixedSize(MARK_SIZE, MARK_SIZE)
        mark.setStyleSheet("background: transparent;")
        if choice.chosen:
            mark.setPixmap(
                qta.icon(_MARK_GLYPH, color=styles.colors().accent).pixmap(MARK_SIZE, MARK_SIZE))
        layout.addWidget(mark)
        label = QLabel(truncate(choice.label, _MAX_LABEL_CHARS))
        label.setStyleSheet(choice_row_label(pickable=choice.pickable))
        layout.addWidget(label, 1)
        return frame

    def _initially_selected(self) -> int:
        return next(
            (index for index, row in enumerate(self._rows)
             if row.chosen and row.pickable),
            0,
        )

    def _render_selection(self, index: int) -> None:
        for i, row in enumerate(self._rows):
            style_choice_row(row.frame, selected=i == index)
        if 0 <= index < len(self._rows):
            self._row_to_return_to[self._rows[index].section] = index
            self._scroll_to(self._rows[index])
            self._show_hints_for(self._rows[index])

    def _show_hints_for(self, row: _Row) -> None:
        hints = home_hints.CONFIGURATION if row.adjust is None else home_hints.CONFIGURATION_SLIDER
        if hints is not self._hints:
            self._hints = hints
            self.hints_changed.emit(hints)

    def _scroll_to(self, row: _Row) -> None:
        for scrolled in self._scrolled_lists:
            if scrolled.isAncestorOf(row.frame):
                with_its_neighbours = row.frame.height() + _ROW_SPACING
                scrolled.ensureWidgetVisible(row.frame, 0, with_its_neighbours)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        for row in self._rows:
            if row.chosen:
                self._scroll_to(row)
        self._render_selection(self._cursor.index)

    def _handle_pad(self, event: str) -> None:
        if event == Event.SECTION_PREV:
            self._switch_section(-1)
        elif event == Event.SECTION_NEXT:
            self._switch_section(+1)
        elif event in (Event.LEFT, Event.RIGHT) and self._adjustable_row() is not None:
            self._adjustable_row().adjust(-1 if event == Event.LEFT else +1)
        else:
            self._cursor.handle_pad(event)

    def _adjustable_row(self) -> _Row | None:
        row = self._rows[self._cursor.index]
        return row if row.adjust is not None else None

    def _switch_section(self, delta: int) -> None:
        current = self._rows[self._cursor.index].section
        last = len(self._row_to_return_to) - 1
        target = max(0, min(current + delta, last))
        self._cursor.hover(self._row_to_return_to[target])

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

    def _activate_by_pointer(self, index: int) -> None:
        self._cursor.hover(index)
        self._activate(index)

    def _activate(self, index: int) -> None:
        self._rows[index].activate()

    def _close_and(self, pick: Callable[[], None]) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            pick()
            self._settle()

    def _flip(self, autostart: Autostart, switch: ToggleSwitch) -> None:
        autostart.set_enabled(not autostart.is_enabled())
        switch.set_on(autostart.is_enabled())
        self._feedback.play(Cue.SELECT)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
            self._settle()

    def _settle(self) -> None:
        if self._roundness_selection is not None:
            self._roundness_selection.offer_restart()
