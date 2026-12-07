"""Centred modal with Kasual Desktop's settings: section tabs on the left, the chosen section's settings on the right."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

import qtawesome as qta
from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QShowEvent
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from domain.appearance.accent import NAMED_ACCENTS, AccentSelection, accent_color, accent_label
from domain.appearance.roundness import Roundness, RoundnessSelection
from domain.appearance.settings import AppearanceSettings
from domain.appearance.theme import ThemeSelection
from domain.appearance.wallpaper import Animation, WallpaperChoice, WallpaperSelection, WallpaperSource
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
from domain.system.autostart import Autostart, autostart_label
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.scroll_edges import soften_edges
from infrastructure.common.qt.ui.stick_scroll import SCROLL_EVENTS, scroll_with_stick
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row, choice_row_label, lay_out_as_choice_row, style_choice_row,
)
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
from .base_overlay import BaseOverlay
from .color_picker import ColorExtra, ColorPicker
from .animation_colors import AnimationColors
from .file_picker import FilePicker, folder_or_home, is_picture

_CARD_WIDTH = 1100
_CARD_HEIGHT = 620
_TABS_WIDTH = 320
_TAB_ICON_PX = 22
_ROW_SPACING = 8
_GAP_BEFORE_SCROLLBAR = 8
_MAX_LABEL_CHARS = 44
_MARK_GLYPH = "fa5s.check"
_OPTIONS_GLYPH = "fa5s.cog"
_OPTIONS_WIDTH = 56
_SLIDER_VALUE_WIDTH = 150

_SCREEN_ICON = "fa5s.desktop"
_AUDIO_ICON = "fa5s.volume-up"
_APPEARANCE_ICON = "fa5s.palette"
_STARTUP_ICON = "fa5s.power-off"


@dataclass(frozen=True)
class _Row:
    frame: QFrame
    activate: Callable[[], None]
    pickable: bool = True
    chosen: bool = False
    adjust: Callable[[int], None] | None = None
    options: Callable[[], None] | None = None
    options_button: QFrame | None = None
    group: int = 0


@dataclass(frozen=True)
class _ChoiceWidgets:
    frame: QFrame
    mark: QLabel
    label: QLabel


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
    content: list[_Row] = field(default_factory=list)
    row_to_return_to: int = 0
    group_rows_to_return_to: list[int] = field(default_factory=list)
    group_headings: list[QWidget] = field(default_factory=list)


_Fill = Callable[["_Section"], None]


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
        appearance: AppearanceSettings | None = None,
        parent: QWidget | None = None,
        dim: bool = True,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent, dim=dim)
        self._sections: list[_Section] = []
        self._in_section = False
        self._on_the_options = False
        self._appearance = appearance
        self._look_changed = False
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

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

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

        self._add_section(translate("Kasual Desktop", "Screen"), _SCREEN_ICON, [
            (None, partial(self._add_choices, screen_choices(displays), displays.choose))])
        if audio_output.options():
            self._add_section(translate("Kasual Desktop", "Audio output"), _AUDIO_ICON, [
                (None, partial(self._add_choices, output_choices(audio_output),
                               audio_output.choose))])
        if appearance is not None and not appearance.is_empty():
            self._add_section(translate("Kasual Desktop", "Appearance"), _APPEARANCE_ICON,
                              self._appearance_groups(appearance))
        if autostart is not None:
            self._add_section(translate("Kasual Desktop", "Startup"), _STARTUP_ICON, [
                (None, partial(self._add_startup, autostart))])
        self._tabs.addStretch()

        outer.addWidget(card)

        self._tab_cursor.reset(0)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _appearance_groups(self, appearance: AppearanceSettings) -> list[tuple[str, _Fill]]:
        groups = []
        if appearance.wallpaper is not None:
            groups.append((translate("Kasual Desktop", "Wallpaper"),
                           partial(self._add_wallpaper, appearance.wallpaper)))
        if appearance.theme is not None:
            groups.append((translate("Kasual Desktop", "Theme"),
                           partial(self._add_theme, appearance.theme)))
        if appearance.accent is not None:
            groups.append((translate("Kasual Desktop", "Accent colour"),
                           partial(self._add_accent, appearance.accent)))
        if appearance.roundness is not None:
            groups.append((translate("Kasual Desktop", "Rounded corners"),
                           partial(self._add_roundness, appearance.roundness)))
        return groups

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
    def _row(self) -> _Row:
        return self._section.content[self._row_cursor.index]

    @property
    def hints(self) -> Hints:
        return self._hints

    def _add_section(self, title: str, glyph: str, groups: list[tuple[str | None, _Fill]]) -> None:
        section = self._open_section(title, glyph)
        for group_title, fill in groups:
            self._open_group(section, group_title)
            fill(section)
            self._close_group(section)
        section.rows.addStretch()
        section.row_to_return_to = section.group_rows_to_return_to[0]

    def _open_group(self, section: _Section, title: str | None) -> None:
        heading = section.rows.itemAt(0).widget()
        if section.group_rows_to_return_to:
            section.rows.addSpacing(10)
            heading = styles.separator()
            section.rows.addWidget(heading)
            section.rows.addSpacing(10)
        section.group_headings.append(heading)
        if title is not None:
            label = QLabel(title)
            label.setStyleSheet(styles.label(16, styles.colors().text_caption))
            section.rows.addWidget(label)
        section.group_rows_to_return_to.append(len(section.content))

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

    def _add_row(self, section: _Section, row: _Row) -> None:
        index = len(section.content)
        section_index = self._sections.index(section)
        if row.pickable:
            row.frame.mousePressEvent = (
                lambda _event: self._activate_by_pointer(section_index, index))
        if row.options is None:
            section.rows.addWidget(row.frame)
        else:
            button = self._options_button(row.options)
            section.rows.addWidget(self._side_by_side(row.frame, button))
            row = replace(row, options_button=button)
        section.content.append(replace(row, group=len(section.group_rows_to_return_to) - 1))

    @staticmethod
    def _options_button(options: Callable[[], None]) -> QFrame:
        button, layout = choice_row()
        button.setFixedWidth(_OPTIONS_WIDTH)
        icon = QLabel()
        icon.setStyleSheet("background: transparent;")
        icon.setPixmap(qta.icon(_OPTIONS_GLYPH, color=styles.colors().text).pixmap(MARK_SIZE, MARK_SIZE))
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignCenter)
        button.mousePressEvent = lambda _event: options()
        return button

    @staticmethod
    def _side_by_side(frame: QFrame, button: QFrame) -> QWidget:
        side_by_side = QWidget()
        side_by_side.setStyleSheet("background: transparent;")
        row = QHBoxLayout(side_by_side)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(_ROW_SPACING)
        row.addWidget(frame, 1)
        row.addWidget(button)
        return side_by_side

    def _add_choices(self, choices: list[Choice], pick: Callable, section: _Section) -> None:
        for choice in choices:
            self._add_row(section, _Row(
                self._choice_frame(choice).frame,
                activate=partial(self._close_and, partial(pick, choice.value)),
                pickable=choice.pickable,
                chosen=choice.chosen,
            ))

    def _add_theme(self, selection: ThemeSelection, section: _Section) -> None:
        choices = selection.choices()
        marks = []
        for choice in choices:
            widgets = self._choice_frame(choice)
            marks.append(widgets.mark)
            self._add_row(section, _Row(
                widgets.frame, activate=partial(self._wear_theme, selection, choice.value, marks),
                pickable=choice.pickable, chosen=choice.chosen))

    def _wear_theme(self, selection: ThemeSelection, theme: str, marks: list[QLabel]) -> None:
        selection.choose(theme)
        for mark, choice in zip(marks, selection.choices()):
            self._show_mark(mark, choice.chosen)
        self._feedback.play(Cue.SELECT)
        self._look_changed = True

    def _add_wallpaper(self, selection: WallpaperSelection, section: _Section) -> None:
        rows: list[_ChoiceWidgets] = []
        wear: dict[WallpaperChoice, Callable[[], None]] = {
            WallpaperSource.SYSTEM: partial(self._wear_wallpaper, selection.wear_system, selection, rows),
            WallpaperSource.OWN: partial(self._pick_own_wallpaper, selection, rows)}
        wear |= {animation: partial(self._wear_wallpaper, partial(selection.wear_animated, animation),
                                    selection, rows)
                 for animation in Animation}
        for choice in selection.choices():
            widgets = self._choice_frame(choice)
            rows.append(widgets)
            options = (partial(self._open_animation_colors, selection, choice.value, choice.label)
                       if isinstance(choice.value, Animation) else None)
            self._add_row(section, _Row(widgets.frame, activate=wear[choice.value],
                                        pickable=choice.pickable, chosen=choice.chosen,
                                        options=options))

    def _open_animation_colors(self, selection: WallpaperSelection, animation: Animation,
                               title: str) -> None:
        colors = AnimationColors(title, selection, animation, self._gamepad, self._feedback, dim=False)
        colors.hints_changed.connect(self._show_hints)
        colors.closed.connect(lambda: self._show_hints(self._current_hints()))
        self.open_above(colors)
        self._show_hints(home_hints.ANIMATION_COLORS)

    def _wear_wallpaper(self, wear: Callable[[], None], selection: WallpaperSelection,
                        rows: list[_ChoiceWidgets]) -> None:
        wear()
        self._show_wallpaper_choices(selection, rows)
        self._feedback.play(Cue.SELECT)

    def _pick_own_wallpaper(self, selection: WallpaperSelection,
                            rows: list[_ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own picture"),
            folder_or_home(selection.folder_to_pick_from()), is_picture,
            partial(self._wear_own_wallpaper, selection, rows),
            self._gamepad, self._feedback, dim=False, preview=True)
        picker.closed.connect(lambda: self._show_hints(self._current_hints()))
        self.open_above(picker)
        self._show_hints(home_hints.FILE_PICKER)

    def _wear_own_wallpaper(self, selection: WallpaperSelection, rows: list[_ChoiceWidgets],
                            picture: Path) -> None:
        selection.wear_own(str(picture))
        self._show_wallpaper_choices(selection, rows)

    def _show_wallpaper_choices(self, selection: WallpaperSelection,
                                rows: list[_ChoiceWidgets]) -> None:
        for widgets, choice in zip(rows, selection.choices()):
            self._show_mark(widgets.mark, choice.chosen)
            widgets.label.setText(truncate(choice.label, _MAX_LABEL_CHARS))

    def _add_startup(self, autostart: Autostart, section: _Section) -> None:
        switch = ToggleSwitch()
        switch.setFixedSize(switch.size())
        switch.set_on(autostart.is_enabled(), animate=False)
        self._add_row(section, _Row(self._switch_frame(autostart_label(), switch),
                                    activate=partial(self._flip, autostart, switch)))

    def _add_accent(self, selection: AccentSelection, section: _Section) -> None:
        frame = ColorField(accent_label(selection.chosen()), accent_color(selection.chosen(), None))
        self._add_row(section, _Row(frame, activate=partial(self._pick_accent, selection, frame)))

    def _pick_accent(self, selection: AccentSelection, color_field: ColorField) -> None:
        self.open_above(ColorPicker(
            translate("Kasual Desktop", "Accent colour"), selection.palette, selection.chosen(),
            partial(self._wear_accent, selection, color_field),
            self._gamepad, self._feedback,
            extras=[ColorExtra(accent, accent_label(accent), accent_color(accent, None))
                    for accent in NAMED_ACCENTS],
            dim=False))

    def _wear_accent(self, selection: AccentSelection, color_field: ColorField, accent: str) -> None:
        selection.choose(accent)
        color_field.show_color(accent_label(accent), accent_color(accent, None))
        self._look_changed = True

    def _add_roundness(self, selection: RoundnessSelection, section: _Section) -> None:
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

        def show(roundness: Roundness) -> None:
            with QSignalBlocker(slider):
                slider.setValue(roundness)
            value.setText(roundness.label)

        def choose(roundness: Roundness) -> None:
            if selection.choose(roundness):
                show(roundness)
                self._look_changed = True
                self._feedback.play(Cue.CURSOR)

        section_index = len(self._sections) - 1
        row_index = len(section.content)

        def drag(raw: int) -> None:
            self._point_at(section_index, row_index)
            choose(Roundness(raw))

        slider.valueChanged.connect(drag)
        self._add_row(section, _Row(frame, activate=lambda: None,
                                    adjust=lambda step: choose(selection.chosen().adjusted(step))))

    @staticmethod
    def _switch_frame(text: str, switch: ToggleSwitch) -> QFrame:
        frame, layout = choice_row()
        label = QLabel(text)
        label.setStyleSheet(choice_row_label())
        layout.addWidget(label, 1)
        layout.addWidget(switch)
        return frame

    @classmethod
    def _choice_frame(cls, choice: Choice) -> _ChoiceWidgets:
        frame, layout = choice_row()
        mark = QLabel()
        mark.setFixedSize(MARK_SIZE, MARK_SIZE)
        mark.setStyleSheet("background: transparent;")
        cls._show_mark(mark, choice.chosen)
        layout.addWidget(mark)
        label = QLabel(truncate(choice.label, _MAX_LABEL_CHARS))
        label.setStyleSheet(choice_row_label(pickable=choice.pickable))
        layout.addWidget(label, 1)
        return _ChoiceWidgets(frame, mark, label)

    @staticmethod
    def _show_mark(mark: QLabel, chosen: bool) -> None:
        if chosen:
            mark.setPixmap(
                qta.icon(_MARK_GLYPH, color=styles.colors().accent).pixmap(MARK_SIZE, MARK_SIZE))
        else:
            mark.clear()

    def _show_section(self, index: int) -> None:
        self._settle_the_look()
        self._on_the_options = False
        self._row_cursor.index = self._sections[index].row_to_return_to
        self._render()

    def _show_row(self, index: int) -> None:
        self._on_the_options = self._on_the_options and self._row.options is not None
        self._section.row_to_return_to = index
        self._section.group_rows_to_return_to[self._row.group] = index
        self._render()

    def _render(self) -> None:
        for index, section in enumerate(self._sections):
            current = index == self._tab_cursor.index
            self._style_tab(section.tab, focused=current and not self._in_section, current=current)
            for row_index, row in enumerate(section.content):
                selected = current and self._in_section and row_index == self._row_cursor.index
                style_choice_row(row.frame, selected=selected and not self._on_the_options)
                if row.options_button is not None:
                    style_choice_row(row.options_button, selected=selected and self._on_the_options)
        if self._sections:
            self._pages.setCurrentWidget(self._section.page)
            self._scroll_to(self._section, self._row)
            self._show_hints(self._current_hints())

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
            return home_hints.CONFIGURATION_WITH_OPTIONS
        return home_hints.CONFIGURATION

    def _show_hints(self, hints: Hints) -> None:
        if hints is not self._hints:
            self._hints = hints
            self.hints_changed.emit(hints)

    @staticmethod
    def _scroll_to(section: _Section, row: _Row) -> None:
        with_its_neighbours = row.frame.height() + _ROW_SPACING
        section.page.ensureWidgetVisible(row.frame, 0, with_its_neighbours)
        first_of_its_group = next(each for each in section.content if each.group == row.group)
        if row is first_of_its_group:
            section.page.ensureWidgetVisible(section.group_headings[row.group], 0, 0)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._render()

    def _handle_pad(self, event: str) -> None:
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
        elif event == Event.RIGHT and self._row.options is not None:
            self._step_onto_the_options(True)
        elif event == Event.LEFT and self._on_the_options:
            self._step_onto_the_options(False)
        elif event == Event.LEFT:
            self._leave_section()
        elif event == Event.SELECT and self._on_the_options:
            self._row.options()
        elif event == Event.ACTIONS and self._row.options is not None:
            self._row.options()
        elif event in SCROLL_EVENTS:
            self._scroll_with_stick(event)
        else:
            self._row_cursor.handle_pad(event)

    def _step_onto_the_options(self, onto: bool) -> None:
        if self._on_the_options != onto:
            self._on_the_options = onto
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
        self._on_the_options = False
        self._feedback.play(Cue.CURSOR)
        self._render()
        self._settle_the_look()

    def _on_outside_click(self) -> None:
        self._close()

    def _pick_tab_by_pointer(self, index: int) -> None:
        if self._in_section:
            self._leave_section()
        self._tab_cursor.hover(index)

    def _point_at(self, section_index: int, row_index: int) -> None:
        self._tab_cursor.hover(section_index)
        self._in_section = True
        self._on_the_options = False
        self._row_cursor.hover(row_index)
        self._render()

    def _activate_by_pointer(self, section_index: int, row_index: int) -> None:
        self._point_at(section_index, row_index)
        self._activate(row_index)

    def _activate(self, index: int) -> None:
        self._section.content[index].activate()

    def _close_and(self, pick: Callable[[], None]) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            pick()
            self._settle_the_look()

    def _flip(self, autostart: Autostart, switch: ToggleSwitch) -> None:
        autostart.set_enabled(not autostart.is_enabled())
        switch.set_on(autostart.is_enabled())
        self._feedback.play(Cue.SELECT)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()
            self._settle_the_look()

    def _settle_the_look(self) -> None:
        if self._look_changed:
            self._look_changed = False
            self._appearance.offer_restart()
