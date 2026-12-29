"""Centred modal with Kasual Desktop's settings: section tabs on the left, the chosen section's settings on the right."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import partial

import qtawesome as qta
from PyQt6.QtCore import QSignalBlocker, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QShowEvent
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from domain.appearance.settings import AppearanceSettings, SettingsPlace
from domain.audio.background_sound import BackgroundSoundSelection
from domain.audio.kasual_output import OutputPicker
from domain.display.selection import DisplaySelection
from domain.input.pad_control import PadControl
from domain.input.recall_shortcut import RecallShortcut
from domain.navigation import hints as home_hints
from domain.provisioning.library_arrangement import LibraryArrangement
from domain.provisioning.library_shortcuts import LibraryShortcuts
from domain.setup.readiness import SetupReadiness
from kasual_kit.hints import Hints
from kasual_kit.navigation import Event
from domain.menu.cursor import MenuCursor
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.system.autostart import Autostart
from domain.updates.watch import UpdateWatch
from domain.system.clock_display import ClockDisplay
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import ParkedCursorGate, bind_hover
from infrastructure.common.qt.ui.scroll_edges import soften_edges
from infrastructure.common.qt.ui.stick_scroll import SCROLL_EVENTS, scroll_with_stick
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row, choice_row_label, lay_out_as_choice_row, style_choice_row,
)
from .base_overlay import BaseOverlay
from .hud_setup_group import HudSetupGroup
from .settings_groups import (
    Heading, LibrariesGroup, LibraryTitlesGroup, SettingsGroup,
    audio_groups, personalization_groups, screen_groups, system_groups,
)
from .settings_rows import Row, Side
from .updates_group import updates_groups

_CARD_WIDTH = 1100
_CARD_HEIGHT = 620
_TABS_WIDTH = 320
_TAB_ICON_PX = 22
_ROW_SPACING = 8
_GAP_BEFORE_SCROLLBAR = 8
_SIDE_BUTTON_WIDTH = 56
_SLIDER_VALUE_WIDTH = 150
_LOOK_SETTLES_AFTER_MS = 1000

_SCREEN_ICON = "fa5s.desktop"
_AUDIO_ICON = "fa5s.volume-up"
_PERSONALIZATION_ICON = "fa5s.palette"
_SYSTEM_ICON = "fa5s.sliders-h"
_LIBRARIES_ICON = "mdi6.bookshelf"
_HUD_ICON = "fa5s.tachometer-alt"


@dataclass
class _Tab:
    frame: QFrame
    icon: QLabel
    glyph: str


@dataclass
class _Section:
    tab: _Tab
    page: QScrollArea
    rows: QVBoxLayout
    content: list[Row] = field(default_factory=list)
    row_to_return_to: int = 0
    group_rows_to_return_to: list[int] = field(default_factory=list)
    group_headings: list[QWidget] = field(default_factory=list)


class ConfigurationOverlay(BaseOverlay):
    closed = pyqtSignal()
    hints_changed = pyqtSignal(object)
    libraries_changed = pyqtSignal()

    def __init__(
        self,
        gamepad: PadControl,
        displays: DisplaySelection,
        audio_output: OutputPicker,
        feedback: Feedback,
        autostart: Autostart | None = None,
        appearance: AppearanceSettings | None = None,
        background_sound: BackgroundSoundSelection | None = None,
        libraries: LibraryArrangement | None = None,
        hud_setup: SetupReadiness | None = None,
        clock: ClockDisplay | None = None,
        recall_shortcut: RecallShortcut | None = None,
        library_shortcuts: LibraryShortcuts | None = None,
        updates: UpdateWatch | None = None,
        return_to: SettingsPlace | None = None,
        parent: QWidget | None = None,
        dim: bool = True,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent, dim=dim)
        self._sections: list[_Section] = []
        self._in_section = False
        self._side = 0
        self._hover_gate = ParkedCursorGate()
        self._hover_gate.park_here()
        self._appearance = appearance
        self._adjusted_look_place: SettingsPlace | None = None
        self._look_settles = QTimer(self, singleShot=True, interval=_LOOK_SETTLES_AFTER_MS)
        self._look_settles.timeout.connect(self._settle_the_look)
        self._hints = home_hints.CONFIGURATION_SECTIONS
        self._tab_cursor = MenuCursor(
            count=lambda: len(self._sections),
            render=self._show_section,
            on_activate=lambda _index: self._enter_section(),
            on_dismiss=self._close,
            feedback=feedback,
        )
        self._row_cursor = MenuCursor(
            count=lambda: len(self._section.content),
            render=self._show_row,
            on_activate=self._activate,
            on_dismiss=self._leave_section,
            feedback=feedback,
            is_selectable=lambda index: self._section.content[index].pickable,
        )

        card = self.build_card(_CARD_WIDTH)
        card.setFixedHeight(_CARD_HEIGHT)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(24)
        self._tabs = QVBoxLayout()
        self._tabs.setSpacing(_ROW_SPACING)
        self._pages = QStackedWidget()
        self._pages.setStyleSheet("background: transparent;")
        layout.addWidget(self._tab_column())
        layout.addWidget(self._column_divider())
        layout.addWidget(self._pages, 1)

        self._add_section(translate("Kasual Desktop", "Screen"), _SCREEN_ICON,
                          screen_groups(displays, appearance))
        if audio := audio_groups(audio_output, background_sound):
            self._add_section(translate("Kasual Desktop", "Sound"), _AUDIO_ICON, audio)
        if personalization := personalization_groups(appearance):
            self._add_section(translate("Kasual Desktop", "Personalization"), _PERSONALIZATION_ICON,
                              personalization)
        if libraries is not None:
            self._add_section(translate("Kasual Desktop", "Libraries"), _LIBRARIES_ICON, [
                (None, LibrariesGroup(libraries, library_shortcuts)), (None, LibraryTitlesGroup(libraries))])
        if hud_setup is not None:
            self._add_section("MangoHud", _HUD_ICON, [(None, HudSetupGroup(hud_setup))])
        if system := [*system_groups(recall_shortcut, clock, autostart), *updates_groups(updates)]:
            self._add_section(translate("ConfigurationOverlay", "System"), _SYSTEM_ICON, system)
        self._tabs.addStretch()

        self._tab_cursor.reset(0)
        if return_to is not None:
            self._come_back_to(return_to)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _tab_column(self) -> QWidget:
        column = QWidget()
        column.setFixedWidth(_TABS_WIDTH)
        column.setStyleSheet("background: transparent;")
        column.setLayout(self._tabs)
        self._tabs.setContentsMargins(0, 0, 0, 0)
        return column

    @staticmethod
    def _column_divider() -> QFrame:
        line = QFrame()
        line.setFixedWidth(1)
        line.setStyleSheet(f"background-color: {styles.colors().surface_hi};")
        return line

    @property
    def _section(self) -> _Section:
        return self._sections[self._tab_cursor.index]

    @property
    def _row(self) -> Row:
        return self._section.content[self._row_cursor.index]

    @property
    def hints(self) -> Hints:
        return self._hints

    def _add_section(self, title: str, glyph: str,
                     groups: list[tuple[Heading | None, SettingsGroup]]) -> None:
        section = self._open_section(title, glyph)
        for heading, group in groups:
            self._open_group(section, heading)
            group.fill(self, section)
            self._close_group(section)
        section.rows.addStretch()
        section.row_to_return_to = section.group_rows_to_return_to[0]

    def _open_group(self, section: _Section, heading: Heading | None) -> None:
        top = section.rows.itemAt(0).widget()
        if section.group_rows_to_return_to:
            section.rows.addSpacing(10)
            top = styles.separator()
            section.rows.addWidget(top)
            section.rows.addSpacing(10)
        section.group_headings.append(top)
        if heading is not None:
            if heading.notice is not None:
                section.rows.addWidget(self._notice(heading.notice))
            label = QLabel(heading.title)
            label.setStyleSheet(styles.label(16, styles.colors().text_caption))
            section.rows.addWidget(label)
        section.group_rows_to_return_to.append(len(section.content))

    @staticmethod
    def _notice(text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet(styles.label(13, styles.colors().text_caption))
        return label

    @staticmethod
    def _close_group(section: _Section) -> None:
        group = len(section.group_rows_to_return_to) - 1
        pickable = [index for index, row in enumerate(section.content)
                    if row.group == group and row.pickable]
        section.group_rows_to_return_to[group] = next(
            (index for index in pickable if section.content[index].chosen), pickable[0])

    def _open_section(self, title: str, glyph: str) -> _Section:
        if self._sections:
            self._tabs.addWidget(styles.separator())
        tab = self._tab(title, glyph)
        self._tabs.addWidget(tab.frame)
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        rows = QVBoxLayout(content)
        rows.setContentsMargins(0, 0, _GAP_BEFORE_SCROLLBAR, 0)
        rows.setSpacing(_ROW_SPACING)
        rows.addWidget(self._page_title(title))
        page = self._scrolling(content)
        self._pages.addWidget(page)
        section = _Section(tab, page, rows)
        self._sections.append(section)
        index = len(self._sections) - 1
        tab.frame.mousePressEvent = lambda _event: self._pick_tab_by_pointer(index)
        bind_hover(tab.frame, partial(self._hover_tab, index))
        return section

    @staticmethod
    def _tab(title: str, glyph: str) -> _Tab:
        frame = QFrame()
        layout = lay_out_as_choice_row(frame)
        icon = QLabel()
        icon.setFixedSize(_TAB_ICON_PX, _TAB_ICON_PX)
        icon.setStyleSheet("background: transparent;")
        label = QLabel(title)
        label.setStyleSheet(choice_row_label())
        layout.addWidget(icon)
        layout.addWidget(label, 1)
        return _Tab(frame, icon, glyph)

    @staticmethod
    def _page_title(title: str) -> QLabel:
        label = QLabel(title)
        label.setStyleSheet(styles.label(26) + "padding-bottom: 10px;")
        return label

    @staticmethod
    def _scrolling(content: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(styles.flat_scrollbar())
        soften_edges(scroll)
        return scroll

    def add_row(self, section: _Section, row: Row) -> None:
        index = len(section.content)
        section_index = self._sections.index(section)
        if row.pickable:
            row.frame.mousePressEvent = (
                lambda _event: self._activate_by_pointer(section_index, index))
            bind_hover(row.frame, partial(self._hover_row, index))
        if not row.sides:
            section.rows.addWidget(row.frame)
        else:
            buttons = tuple(
                self._side_button(side, partial(self._press_side_by_pointer, section_index, index, place),
                                  partial(self._hover_row, index, place))
                for place, side in enumerate(row.sides, start=1))
            section.rows.addWidget(self._side_by_side(row.frame, buttons))
            row = replace(row, side_buttons=buttons)
        section.content.append(replace(row, group=len(section.group_rows_to_return_to) - 1))

    @staticmethod
    def add_widget(section: _Section, widget: QWidget) -> None:
        section.rows.addWidget(widget)

    @staticmethod
    def _side_button(side: Side, press: Callable[[], None], hover: Callable[[], None]) -> QFrame:
        button, layout = choice_row()
        button.setFixedWidth(_SIDE_BUTTON_WIDTH)
        icon = QLabel()
        icon.setStyleSheet("background: transparent;")
        color = styles.colors().text if side.enabled else styles.colors().text_unavailable
        icon.setPixmap(qta.icon(side.glyph, color=color).pixmap(MARK_SIZE, MARK_SIZE))
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignCenter)
        if side.enabled:
            button.mousePressEvent = lambda _event: press()
            bind_hover(button, hover)
        return button

    @staticmethod
    def _side_by_side(frame: QFrame, buttons: tuple[QFrame, ...]) -> QWidget:
        side_by_side = QWidget()
        side_by_side.setStyleSheet("background: transparent;")
        row = QHBoxLayout(side_by_side)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(_ROW_SPACING)
        row.addWidget(frame, 1)
        for button in buttons:
            row.addWidget(button)
        return side_by_side

    def add_slider(self, section: _Section, steps: range, chosen: Callable[[], int],
                   label_of: Callable[[int], str], choose: Callable[[int], bool],
                   glyph: str | None = None) -> None:
        lowest, highest = steps[0], steps[-1]
        frame, layout = choice_row()
        if glyph is not None:
            icon = QLabel()
            icon.setFixedSize(MARK_SIZE, MARK_SIZE)
            icon.setStyleSheet("background: transparent;")
            icon.setPixmap(qta.icon(glyph, color=styles.colors().text).pixmap(MARK_SIZE, MARK_SIZE))
            layout.addWidget(icon)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(lowest, highest)
        slider.setSingleStep(steps.step)
        slider.setPageStep(steps.step)
        slider.setValue(chosen())
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.setStyleSheet(styles.slider())
        value = QLabel(label_of(chosen()))
        value.setFixedWidth(_SLIDER_VALUE_WIDTH)
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value.setStyleSheet(choice_row_label())
        layout.addWidget(slider, 1)
        layout.addWidget(value)

        def take(raw: int) -> None:
            if choose(raw):
                with QSignalBlocker(slider):
                    slider.setValue(raw)
                value.setText(label_of(raw))
                self._feedback.play(Cue.CURSOR)

        section_index = len(self._sections) - 1
        row_index = len(section.content)

        def drag(raw: int) -> None:
            self._point_at(section_index, row_index)
            take(raw)

        def adjust(step: int) -> None:
            take(max(lowest, min(highest, chosen() + step * steps.step)))

        slider.valueChanged.connect(drag)
        self.add_row(section, Row(frame, activate=lambda: None, adjust=adjust))

    @property
    def gamepad(self) -> PadControl:
        return self._gamepad

    @property
    def feedback(self) -> Feedback:
        return self._feedback

    def open_above_with_hints(self, overlay: BaseOverlay, hints: Hints) -> None:
        overlay.closed.connect(lambda: self.show_hints(self._current_hints()))
        self.open_above(overlay)
        self.show_hints(hints)

    def look_changed(self) -> None:
        self._adjusted_look_place = None
        self._look_settles.stop()
        self._appearance.wear_by_restarting_back_to(self._place())

    def look_adjusted(self) -> None:
        self._adjusted_look_place = self._place()
        self._look_settles.start()

    def _place(self) -> SettingsPlace:
        return SettingsPlace(self._tab_cursor.index, self._row_cursor.index)

    def _come_back_to(self, place: SettingsPlace) -> None:
        if not 0 <= place.section < len(self._sections):
            return
        self._tab_cursor.reset(place.section)
        if 0 <= place.row < len(self._section.content) and self._section.content[place.row].pickable:
            self._in_section = True
            self._row_cursor.index = place.row
            self._return_later_to(place.row)

    def press_trail(self) -> None:
        self._trail.press()

    def move_row_cursor(self, step: int) -> None:
        self._row_cursor.reset(self._row_cursor.index + step)

    def announce_libraries_changed(self) -> None:
        self.libraries_changed.emit()

    def _show_section(self, index: int) -> None:
        self._settle_the_look()
        self._side = 0
        self._row_cursor.index = self._sections[index].row_to_return_to
        self._render()

    def _show_row(self, index: int) -> None:
        self._side = self._nearest_side(min(self._side, len(self._row.sides)), -1)
        self._return_later_to(index)
        self._render()

    def _return_later_to(self, index: int) -> None:
        self._section.row_to_return_to = index
        self._section.group_rows_to_return_to[self._row.group] = index

    def _render(self) -> None:
        self._paint_selection()
        if self._sections:
            self._pages.setCurrentWidget(self._section.page)
            self._scroll_to(self._section, self._row)
            self.show_hints(self._current_hints())

    def _paint_selection(self) -> None:
        for index, section in enumerate(self._sections):
            current = index == self._tab_cursor.index
            self._style_tab(section.tab, focused=current and not self._in_section, current=current)
            for row_index, row in enumerate(section.content):
                selected = current and self._in_section and row_index == self._row_cursor.index
                style_choice_row(row.frame, selected=selected and self._side == 0)
                for place, button in enumerate(row.side_buttons, start=1):
                    style_choice_row(button, selected=selected and self._side == place)
        if self._sections:
            self._trail.move_to(self._focused_frame())

    def _focused_frame(self) -> QFrame:
        if not self._in_section:
            return self._section.tab.frame
        return (self._row.frame, *self._row.side_buttons)[self._side]

    @staticmethod
    def _style_tab(tab: _Tab, *, focused: bool, current: bool) -> None:
        style_choice_row(tab.frame, selected=focused, marked=current, quiet=not current)
        colors = styles.colors()
        tab.icon.setPixmap(qta.icon(tab.glyph, color=colors.accent if current else colors.text)
                           .pixmap(_TAB_ICON_PX, _TAB_ICON_PX))

    def _current_hints(self) -> Hints:
        if not self._in_section:
            return home_hints.CONFIGURATION_SECTIONS
        if self._row.adjust is not None:
            return home_hints.CONFIGURATION_SLIDER
        if self._row.options is not None:
            return (home_hints.CONFIGURATION_SWITCH_WITH_OPTIONS if self.focus_is_on_a_switch()
                    else home_hints.CONFIGURATION_WITH_OPTIONS)
        if self._row.sides:
            return home_hints.CONFIGURATION_WITH_BUTTONS
        return home_hints.CONFIGURATION

    def show_hints(self, hints: Hints) -> None:
        if hints is not self._hints:
            self._hints = hints
            self.hints_changed.emit(hints)

    @staticmethod
    def _scroll_to(section: _Section, row: Row) -> None:
        with_its_neighbours = row.frame.height() + _ROW_SPACING
        section.page.ensureWidgetVisible(row.frame, 0, with_its_neighbours)
        first_of_its_group = next(each for each in section.content if each.group == row.group)
        if row is first_of_its_group:
            section.page.ensureWidgetVisible(section.group_headings[row.group], 0, 0)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._render()

    def _handle_pad(self, event: str) -> None:
        self._hover_gate.park_here()
        if event == Event.SECTION_PREV:
            self._switch_section(-1)
        elif event == Event.SECTION_NEXT:
            self._switch_section(+1)
        elif self._in_section:
            self._handle_pad_in_section(event)
        elif event == Event.RIGHT:
            self._enter_section()
        else:
            self._tab_cursor.handle_pad(event)

    def _handle_pad_in_section(self, event: str) -> None:
        adjust = self._row.adjust
        if event in (Event.LEFT, Event.RIGHT) and adjust is not None:
            adjust(-1 if event == Event.LEFT else +1)
        elif event == Event.RIGHT and self._nearest_side(self._side + 1, +1) > self._side:
            self._step_to_side(self._nearest_side(self._side + 1, +1))
        elif event == Event.LEFT and self._side > 0:
            self._step_to_side(self._nearest_side(self._side - 1, -1))
        elif event == Event.LEFT:
            self._leave_section()
        elif event == Event.SELECT and self._side > 0:
            self._press_side()
        elif event == Event.ACTIONS and self._row.options is not None:
            self._row.options()
        elif event in SCROLL_EVENTS:
            self._scroll_with_stick(event)
        else:
            self._row_cursor.handle_pad(event)

    def _nearest_side(self, place: int, step: int) -> int:
        sides = self._row.sides
        while 0 < place <= len(sides) and not sides[place - 1].enabled:
            place += step
        return place if 0 <= place <= len(sides) else self._side

    def _step_to_side(self, place: int) -> None:
        if self._side != place:
            self._side = place
            self._feedback.play(Cue.CURSOR)
            self._render()

    def _scroll_with_stick(self, event: str) -> None:
        section = self._section
        index = scroll_with_stick(section.page, event, [row.frame for row in section.content],
                                  self._row_cursor.index, self._row.frame.height() + _ROW_SPACING,
                                  lambda index: section.content[index].pickable)
        if index != self._row_cursor.index:
            self._row_cursor.hover(index)

    def _switch_section(self, delta: int) -> None:
        if self._in_section and self._switch_group(delta):
            return
        target = max(0, min(self._tab_cursor.index + delta, len(self._sections) - 1))
        if target == self._tab_cursor.index:
            return
        self._tab_cursor.hover(target)
        if self._in_section:
            groups = self._section.group_rows_to_return_to
            self._row_cursor.index = groups[0 if delta > 0 else -1]
            self._show_row(self._row_cursor.index)

    def _switch_group(self, delta: int) -> bool:
        group = self._row.group + delta
        groups = self._section.group_rows_to_return_to
        if not 0 <= group < len(groups):
            return False
        self._row_cursor.hover(groups[group])
        return True

    def _enter_section(self) -> None:
        self._in_section = True
        self._feedback.play(Cue.CURSOR)
        self._render()

    def _leave_section(self) -> None:
        self._in_section = False
        self._side = 0
        self._feedback.play(Cue.CURSOR)
        self._render()
        self._settle_the_look()

    def _on_outside_click(self) -> None:
        self._close()

    def _pick_tab_by_pointer(self, index: int) -> None:
        if self._in_section:
            self._leave_section()
        self._tab_cursor.hover(index)

    def _hover_tab(self, index: int) -> None:
        if index != self._tab_cursor.index and self._hover_gate.lets_through():
            self._feedback.play(Cue.CURSOR)

    def _hover_row(self, index: int, side: int = 0) -> None:
        already_there = self._in_section and (self._row_cursor.index, self._side) == (index, side)
        if already_there or not self._hover_gate.lets_through():
            return
        self._in_section = True
        self._row_cursor.index = index
        self._side = side
        self._return_later_to(index)
        self._paint_selection()
        self.show_hints(self._current_hints())
        self._feedback.play(Cue.CURSOR)

    def _point_at(self, section_index: int, row_index: int) -> None:
        self._tab_cursor.hover(section_index)
        self._in_section = True
        self._side = 0
        self._row_cursor.hover(row_index)
        self._render()

    def _activate_by_pointer(self, section_index: int, row_index: int) -> None:
        self._point_at(section_index, row_index)
        self._activate(row_index)

    def _press_side_by_pointer(self, section_index: int, row_index: int, place: int) -> None:
        self._point_at(section_index, row_index)
        self._side = place
        self._render()
        self._press_side()

    def _activate(self, index: int) -> None:
        self._trail.press()
        self._section.content[index].activate()

    def _press_side(self) -> None:
        self._trail.press()
        self._row.sides[self._side - 1].press()

    def close_and(self, pick: Callable[[], None]) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            pick()
            self._settle_the_look()

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
            self._settle_the_look()

    def _settle_the_look(self) -> None:
        place, self._adjusted_look_place = self._adjusted_look_place, None
        self._look_settles.stop()
        if place is not None:
            self._appearance.wear_by_restarting_back_to(place)

