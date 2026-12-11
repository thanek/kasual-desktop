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
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.roundness import Roundness, RoundnessSelection
from domain.appearance.settings import AppearanceSettings
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.appearance.wallpaper import Animation, WallpaperChoice, WallpaperSelection, WallpaperSource
from domain.audio.background_sound import (
    FULL_VOLUME, SILENT, VOLUME_STEP, BackgroundSoundChoice, BackgroundSoundSelection, LibrarySound,
    SoundSource, volume_label,
)
from domain.audio.kasual_output import OutputPicker, output_choices
from domain.display.choices import screen_choices
from domain.display.selection import DisplaySelection
from domain.input.pad_control import PadControl
from domain.navigation import hints as home_hints
from domain.provisioning.library_arrangement import LibraryArrangement
from kasual_kit.hints import Hints
from kasual_kit.navigation import Event
from domain.menu.cursor import MenuCursor
from domain.shared.choice import Choice
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.text import truncate
from domain.system.autostart import Autostart, autostart_label
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import ParkedCursorGate, bind_hover
from infrastructure.common.qt.ui.scroll_edges import soften_edges
from infrastructure.common.qt.ui.stick_scroll import SCROLL_EVENTS, scroll_with_stick
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row, choice_row_label, lay_out_as_choice_row, style_choice_row,
)
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.picture_preview import PicturePreview
from infrastructure.common.qt.ui.sound_preview import SoundPreview
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
from .base_overlay import BaseOverlay
from .color_picker import ColorExtra, ColorPicker
from .animation_colors import AnimationColors
from .file_picker import PICTURES, SOUNDS, FilePicker, folder_or_home
from .sound_credits import SoundCredits

_CARD_WIDTH = 1100
_CARD_HEIGHT = 620
_TABS_WIDTH = 320
_TAB_ICON_PX = 22
_ROW_SPACING = 8
_GAP_BEFORE_SCROLLBAR = 8
_MAX_LABEL_CHARS = 44
_MARK_GLYPH = "fa5s.check"
_OPTIONS_GLYPH = "fa5s.cog"
_CREDITS_GLYPH = "fa5s.copyright"
_SIDE_BUTTON_WIDTH = 56
_SLIDER_VALUE_WIDTH = 150
_VOLUME_GLYPH = "fa5s.volume-down"
_MOVE_UP_GLYPH = "fa5s.arrow-up"
_MOVE_DOWN_GLYPH = "fa5s.arrow-down"

_SCREEN_ICON = "fa5s.desktop"
_AUDIO_ICON = "fa5s.volume-up"
_PERSONALIZATION_ICON = "fa5s.palette"
_STARTUP_ICON = "fa5s.power-off"
_LIBRARIES_ICON = "mdi6.bookshelf"


@dataclass(frozen=True)
class _Side:
    glyph: str
    press: Callable[[], None]
    enabled: bool = True


@dataclass(frozen=True)
class _Row:
    frame: QFrame
    activate: Callable[[], None]
    pickable: bool = True
    chosen: bool = False
    adjust: Callable[[int], None] | None = None
    options: Callable[[], None] | None = None
    sides: tuple[_Side, ...] = ()
    side_buttons: tuple[QFrame, ...] = ()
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
        if personalization := self._personalization_groups(appearance, background_sound):
            self._add_section(translate("Kasual Desktop", "Personalization"), _PERSONALIZATION_ICON,
                              personalization)
        if libraries is not None:
            self._add_section(translate("Kasual Desktop", "Libraries"), _LIBRARIES_ICON, [
                (None, partial(self._add_libraries, libraries)),
                (None, partial(self._add_library_titles, libraries))])
        if autostart is not None:
            self._add_section(translate("Kasual Desktop", "Startup"), _STARTUP_ICON, [
                (None, partial(self._add_startup, autostart))])
        self._tabs.addStretch()

        outer.addWidget(card)

        self._tab_cursor.reset(0)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    def _personalization_groups(self, appearance: AppearanceSettings | None,
                                background_sound: BackgroundSoundSelection | None,
                                ) -> list[tuple[str, _Fill]]:
        look = appearance or AppearanceSettings(None, None)
        groups = []
        if look.wallpaper is not None:
            groups.append((translate("Kasual Desktop", "Wallpaper"),
                           partial(self._add_wallpaper, look.wallpaper)))
        if background_sound is not None:
            groups.append((translate("Kasual Desktop", "Background sound"),
                           partial(self._add_background_sound, background_sound)))
        if look.theme is not None:
            groups.append((translate("Kasual Desktop", "Theme"),
                           partial(self._add_look_choices, look.theme)))
        if look.font is not None:
            groups.append((translate("Kasual Desktop", "Fonts"),
                           partial(self._add_look_choices, look.font)))
        if look.accent is not None:
            groups.append((translate("Kasual Desktop", "Accent colour"),
                           partial(self._add_accent, look.accent)))
        if look.roundness is not None:
            groups.append((translate("Kasual Desktop", "Rounded corners"),
                           partial(self._add_roundness, look.roundness)))
        if look.interface_effect is not None:
            groups.append((translate("Kasual Desktop", "Interface effect"),
                           partial(self._add_interface_effect, look.interface_effect)))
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

    def _add_row(self, section: _Section, row: _Row) -> None:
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
    def _side_button(side: _Side, press: Callable[[], None], hover: Callable[[], None]) -> QFrame:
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

    def _add_choices(self, choices: list[Choice], pick: Callable, section: _Section) -> None:
        for choice in choices:
            self._add_row(section, _Row(
                self._choice_frame(choice).frame,
                activate=partial(self._close_and, partial(pick, choice.value)),
                pickable=choice.pickable,
                chosen=choice.chosen,
            ))

    def _add_look_choices(self, selection: WornAfterRestart, section: _Section) -> None:
        choices = selection.choices()
        marks = []
        for choice in choices:
            widgets = self._choice_frame(choice)
            marks.append(widgets.mark)
            self._add_row(section, _Row(
                widgets.frame, activate=partial(self._wear_after_restart, selection, choice.value, marks),
                pickable=choice.pickable, chosen=choice.chosen))

    def _wear_after_restart(self, selection: WornAfterRestart, look: str,
                            marks: list[QLabel]) -> None:
        selection.choose(look)
        for mark, choice in zip(marks, selection.choices()):
            self._show_mark(mark, choice.chosen)
        self._feedback.play(Cue.SELECT)
        self._look_changed = True

    def _add_interface_effect(self, selection: InterfaceEffectSelection, section: _Section) -> None:
        rows: list[_ChoiceWidgets] = []
        for choice in selection.choices():
            widgets = self._choice_frame(choice)
            rows.append(widgets)
            self._add_row(section, _Row(
                widgets.frame, activate=partial(self._wear_interface_effect, selection, choice.value, rows),
                pickable=choice.pickable, chosen=choice.chosen))

    def _wear_interface_effect(self, selection: InterfaceEffectSelection, effect: str,
                            rows: list[_ChoiceWidgets]) -> None:
        selection.choose(effect)
        self._trail.press()
        self._show_choices(selection.choices(), rows)
        self._feedback.play(Cue.SELECT)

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
            sides = (_Side(_OPTIONS_GLYPH, options),) if options is not None else ()
            self._add_row(section, _Row(widgets.frame, activate=wear[choice.value],
                                        pickable=choice.pickable, chosen=choice.chosen,
                                        options=options, sides=sides))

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
        self._show_choices(selection.choices(), rows)
        self._feedback.play(Cue.SELECT)

    def _pick_own_wallpaper(self, selection: WallpaperSelection,
                            rows: list[_ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own picture"),
            folder_or_home(selection.folder_to_pick_from()), PICTURES,
            partial(self._wear_own_wallpaper, selection, rows),
            self._gamepad, self._feedback, dim=False, preview=PicturePreview)
        picker.closed.connect(lambda: self._show_hints(self._current_hints()))
        self.open_above(picker)
        self._show_hints(home_hints.FILE_PICKER)

    def _wear_own_wallpaper(self, selection: WallpaperSelection, rows: list[_ChoiceWidgets],
                            picture: Path) -> None:
        selection.wear_own(str(picture))
        self._show_choices(selection.choices(), rows)

    def _show_choices(self, choices: list[Choice], rows: list[_ChoiceWidgets]) -> None:
        for widgets, choice in zip(rows, choices):
            self._show_mark(widgets.mark, choice.chosen)
            widgets.label.setText(truncate(choice.label, _MAX_LABEL_CHARS))

    def _add_background_sound(self, selection: BackgroundSoundSelection, section: _Section) -> None:
        rows: list[_ChoiceWidgets] = []
        for choice in selection.choices():
            widgets = self._choice_frame(choice)
            rows.append(widgets)
            sides = ((_Side(_CREDITS_GLYPH, partial(self._open_sound_credits, choice.value)),)
                     if isinstance(choice.value, LibrarySound) else ())
            self._add_row(section, _Row(
                widgets.frame, activate=self._background_sound_action(selection, choice.value, rows),
                pickable=choice.pickable, chosen=choice.chosen, sides=sides))
        self._add_slider(section, range(SILENT, FULL_VOLUME + 1, VOLUME_STEP), selection.volume,
                         volume_label, selection.set_volume, glyph=_VOLUME_GLYPH)

    def _open_sound_credits(self, sound: LibrarySound) -> None:
        sound_credits = SoundCredits(sound, self._gamepad, self._feedback, dim=False)
        sound_credits.closed.connect(lambda: self._show_hints(self._current_hints()))
        self.open_above(sound_credits)
        self._show_hints(home_hints.SOUND_CREDITS)

    def _background_sound_action(self, selection: BackgroundSoundSelection,
                                 choice: BackgroundSoundChoice,
                                 rows: list[_ChoiceWidgets]) -> Callable[[], None]:
        if choice is SoundSource.OWN:
            return partial(self._pick_own_sound, selection, rows)
        play = (partial(selection.play_from_library, choice) if isinstance(choice, LibrarySound)
                else selection.play_nothing)
        return partial(self._play_background_sound, play, selection, rows)

    def _play_background_sound(self, play: Callable[[], None], selection: BackgroundSoundSelection,
                               rows: list[_ChoiceWidgets]) -> None:
        play()
        self._show_choices(selection.choices(), rows)
        self._feedback.play(Cue.SELECT)

    def _pick_own_sound(self, selection: BackgroundSoundSelection,
                        rows: list[_ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own sound"),
            folder_or_home(selection.folder_to_pick_from()), SOUNDS,
            partial(self._play_own_sound, selection, rows),
            self._gamepad, self._feedback, dim=False,
            preview=partial(SoundPreview, listen=partial(_audition, selection)))
        picker.gone.connect(selection.end_audition)
        picker.closed.connect(lambda: self._show_hints(self._current_hints()))
        self.open_above(picker)
        self._show_hints(home_hints.FILE_PICKER)

    def _play_own_sound(self, selection: BackgroundSoundSelection, rows: list[_ChoiceWidgets],
                        sound: Path) -> None:
        selection.play_own(str(sound))
        self._show_choices(selection.choices(), rows)

    def _add_startup(self, autostart: Autostart, section: _Section) -> None:
        frame, _label, switch = self._labelled_switch(autostart_label(), autostart.is_enabled())
        self._add_row(section, _Row(frame, activate=partial(self._flip, autostart, switch)))

    def _add_libraries(self, arrangement: LibraryArrangement, section: _Section) -> None:
        rows: list[tuple[QLabel, ToggleSwitch]] = []
        last = len(arrangement.libraries()) - 1
        for place, library in enumerate(arrangement.libraries()):
            frame, label, switch = self._labelled_switch(library.launcher, library.visible)
            rows.append((label, switch))
            self._add_row(section, _Row(
                frame, activate=partial(self._flip_library, arrangement, place, rows),
                sides=(_Side(_MOVE_UP_GLYPH, partial(self._move_library, arrangement, place, -1, rows),
                             enabled=place > 0),
                       _Side(_MOVE_DOWN_GLYPH, partial(self._move_library, arrangement, place, +1, rows),
                             enabled=place < last))))

    def _add_library_titles(self, arrangement: LibraryArrangement, section: _Section) -> None:
        frame, _label, switch = self._labelled_switch(
            translate("Kasual Desktop", "Show library labels"), arrangement.titles_shown())
        self._add_row(section, _Row(frame, activate=partial(self._flip_library_titles, arrangement, switch)))

    def _flip_library_titles(self, arrangement: LibraryArrangement, switch: ToggleSwitch) -> None:
        arrangement.flip_titles()
        switch.set_on(arrangement.titles_shown())
        self._feedback.play(Cue.SELECT)
        self.libraries_changed.emit()

    def _flip_library(self, arrangement: LibraryArrangement, place: int,
                      rows: list[tuple[QLabel, ToggleSwitch]]) -> None:
        arrangement.flip(arrangement.libraries()[place].launcher)
        self._show_libraries(arrangement, rows)
        self._feedback.play(Cue.SELECT)
        self.libraries_changed.emit()

    def _move_library(self, arrangement: LibraryArrangement, place: int, step: int,
                      rows: list[tuple[QLabel, ToggleSwitch]]) -> None:
        if not arrangement.move(arrangement.libraries()[place].launcher, step):
            return
        self._show_libraries(arrangement, rows, animate=False)
        self._feedback.play(Cue.SELECT)
        self._row_cursor.reset(self._row_cursor.index + step)
        self.libraries_changed.emit()

    @staticmethod
    def _show_libraries(arrangement: LibraryArrangement, rows: list[tuple[QLabel, ToggleSwitch]],
                        animate: bool = True) -> None:
        for (label, switch), library in zip(rows, arrangement.libraries()):
            label.setText(library.launcher)
            switch.set_on(library.visible, animate=animate)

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
        self._add_slider(section, range(Roundness.OFF, Roundness.MAXIMAL + 1), selection.chosen,
                         lambda raw: Roundness(raw).label,
                         partial(self._choose_roundness, selection))

    def _choose_roundness(self, selection: RoundnessSelection, raw: int) -> bool:
        chosen = selection.choose(Roundness(raw))
        self._look_changed = self._look_changed or chosen
        return chosen

    def _add_slider(self, section: _Section, steps: range, chosen: Callable[[], int],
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
        self._add_row(section, _Row(frame, activate=lambda: None, adjust=adjust))

    @staticmethod
    def _labelled_switch(text: str, on: bool) -> tuple[QFrame, QLabel, ToggleSwitch]:
        frame, layout = choice_row()
        label = QLabel(text)
        label.setStyleSheet(choice_row_label())
        switch = ToggleSwitch()
        switch.setFixedSize(switch.size())
        switch.set_on(on, animate=False)
        layout.addWidget(label, 1)
        layout.addWidget(switch)
        return frame, label, switch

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
            self._show_hints(self._current_hints())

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
            return home_hints.CONFIGURATION_WITH_OPTIONS
        if self._row.sides:
            return home_hints.CONFIGURATION_WITH_BUTTONS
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
        self._show_hints(self._current_hints())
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


def _audition(selection: BackgroundSoundSelection, sound: Path | None) -> None:
    selection.audition(str(sound) if sound is not None else None)
