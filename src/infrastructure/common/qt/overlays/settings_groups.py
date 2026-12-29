"""The groups of settings the Configuration overlay offers, each filling its rows through a SettingsHost."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Protocol

from PyQt6.QtWidgets import QLabel, QWidget

from domain.appearance.accent import NAMED_ACCENTS, AccentSelection, accent_color, accent_label
from domain.appearance.roundness import Roundness, RoundnessSelection
from domain.appearance.settings import AppearanceSettings
from domain.appearance.wallpaper import Animation, WallpaperChoice, WallpaperSelection, WallpaperSource
from domain.appearance.look_choices import LookChoices
from domain.audio.background_sound import (
    FULL_VOLUME, SILENT, VOLUME_STEP, BackgroundSoundChoice, BackgroundSoundSelection, LibrarySound,
    SoundSource, volume_label,
)
from domain.audio.kasual_output import OutputPicker, output_choices
from domain.display.choices import screen_choices
from domain.display.selection import DisplaySelection
from domain.input.own_shortcut import ways_to_use
from domain.input.pad_control import PadControl
from domain.input.recall_shortcut import OwnShortcut, RecallShortcut
from domain.input.vocabulary import Shortcut
from domain.input.recall_buttons import RecallButton
from domain.navigation import hints as home_hints
from domain.provisioning.library_arrangement import LibraryArrangement
from domain.provisioning.library_shortcuts import LibraryShortcuts
from domain.provisioning.recommended_apps import library_name
from domain.shared.choice import Choice
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.switch import Switch
from domain.system.autostart import Autostart, autostart_label
from domain.system.clock_display import ClockDisplay, ClockOption, clock_option_label
from infrastructure.common.qt.ui.color_field import ColorField
from infrastructure.common.qt.ui.picture_preview import PicturePreview
from infrastructure.common.qt.ui.sound_preview import SoundPreview
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
from infrastructure.common.qt.ui.video_preview import VideoPreview
from kasual_kit.hints import Hints
from .animation_settings import AnimationSettings
from .base_overlay import BaseOverlay
from .choice_picker import ChoicePicker
from .color_picker import ColorExtra, ColorPicker
from .file_picker import PICTURES, SOUNDS, VIDEOS, FilePicker, folder_or_home
from .settings_rows import ChoiceWidgets, Row, Side, choice_frame, labelled_switch, show_choices
from .shortcut_recorder import ShortcutRecorder
from .sound_credits import SoundCredits

_OPTIONS_GLYPH = "fa5s.cog"
_CREDITS_GLYPH = "fa5s.copyright"
_VOLUME_GLYPH = "fa5s.volume-down"
_MOVE_UP_GLYPH = "fa5s.arrow-up"
_MOVE_DOWN_GLYPH = "fa5s.arrow-down"


class SettingsHost(Protocol):
    @property
    def gamepad(self) -> PadControl: ...
    @property
    def feedback(self) -> Feedback: ...
    def add_row(self, section: object, row: Row) -> None: ...
    def add_widget(self, section: object, widget: QWidget) -> None: ...
    def add_slider(self, section: object, steps: range, chosen: Callable[[], int],
                   label_of: Callable[[int], str], choose: Callable[[int], bool],
                   glyph: str | None = None) -> None: ...
    def open_above(self, overlay: BaseOverlay) -> None: ...
    def open_above_with_hints(self, overlay: BaseOverlay, hints: Hints) -> None: ...
    def show_hints(self, hints: Hints) -> None: ...
    def close_and(self, pick: Callable[[], None]) -> None: ...
    def look_changed(self) -> None: ...
    def look_adjusted(self) -> None: ...
    def press_trail(self) -> None: ...
    def move_row_cursor(self, step: int) -> None: ...
    def announce_libraries_changed(self) -> None: ...


class SettingsGroup(Protocol):
    def fill(self, host: SettingsHost, section: object) -> None: ...


@dataclass(frozen=True)
class Heading:
    title: str
    notice: str | None = None


Offered = list[tuple[Heading | None, SettingsGroup]]


def _offered_only(
        offered: list[tuple[Heading, SettingsGroup | None]]) -> list[tuple[Heading, SettingsGroup]]:
    return [(heading, group) for heading, group in offered if group is not None]


def screen_groups(displays: DisplaySelection, appearance: AppearanceSettings | None) -> Offered:
    offered: Offered = [(None, ChoicesGroup(screen_choices(displays), displays.choose))]
    if appearance is not None and appearance.interface_size is not None:
        offered += _worn_after_restart([
            (Heading(translate("Kasual Desktop", "Interface size")), LookGroup(appearance.interface_size))])
    return offered


def audio_groups(audio_output: OutputPicker,
                 background_sound: BackgroundSoundSelection | None) -> Offered:
    offered: list[tuple[Heading, SettingsGroup | None]] = [
        (Heading(translate("Kasual Desktop", "Audio output")),
         ChoicesGroup(output_choices(audio_output), audio_output.choose) if audio_output.options() else None),
        (Heading(translate("Kasual Desktop", "Background sound")),
         BackgroundSoundGroup(background_sound) if background_sound is not None else None),
    ]
    return _offered_only(offered)


def system_groups(recall_shortcut: RecallShortcut | None, clock: ClockDisplay | None,
                  autostart: Autostart | None) -> Offered:
    return _offered_only([
        (Heading(translate("Kasual Desktop", "Opening the Home Menu")),
         RecallShortcutGroup(recall_shortcut) if recall_shortcut is not None else None),
        (Heading(translate("Kasual Desktop", "Date and time")),
         ClockGroup(clock) if clock is not None else None),
        (Heading(translate("Kasual Desktop", "Startup")),
         SwitchGroup(autostart_label(), autostart) if autostart is not None else None),
    ])


def personalization_groups(appearance: AppearanceSettings | None) -> Offered:
    look = appearance or AppearanceSettings(None, None)
    worn_at_once = _offered_only([
        (Heading(translate("Kasual Desktop", "Wallpaper")),
         WallpaperGroup(look.wallpaper) if look.wallpaper is not None else None),
        (Heading(translate("Kasual Desktop", "Interface effect")),
         InterfaceEffectGroup(look.interface_effect) if look.interface_effect is not None else None),
        (Heading(translate("Kasual Desktop", "Fonts")),
         WornAtOnceGroup(look.font) if look.font is not None else None),
    ])
    worn_after_restart = _offered_only([
        (Heading(translate("Kasual Desktop", "Theme")),
         LookGroup(look.theme) if look.theme is not None else None),
        (Heading(translate("Kasual Desktop", "Rounded corners")),
         RoundnessGroup(look.roundness) if look.roundness is not None else None),
        (Heading(translate("Kasual Desktop", "Accent colour")),
         AccentGroup(look.accent) if look.accent is not None else None),
    ])
    return worn_at_once + _worn_after_restart(worn_after_restart)


def _worn_after_restart(offered: list[tuple[Heading, SettingsGroup]]) -> Offered:
    if not offered:
        return []
    notice = translate(
        "Kasual Desktop", "Changing the settings below restarts Kasual Desktop and brings you back here.")
    (heading, group), *rest = offered
    return [(replace(heading, notice=notice), group), *rest]


def _show_rechosen(host: SettingsHost, choices: list[Choice], rows: list[ChoiceWidgets]) -> None:
    show_choices(choices, rows)
    host.feedback.play(Cue.SELECT)


class ChoicesGroup:
    def __init__(self, choices: list[Choice], pick: Callable) -> None:
        self._choices = choices
        self._pick = pick

    def fill(self, host: SettingsHost, section: object) -> None:
        for choice in self._choices:
            host.add_row(section, Row(
                choice_frame(choice).frame,
                activate=partial(host.close_and, partial(self._pick, choice.value)),
                pickable=choice.pickable,
                chosen=choice.chosen,
            ))


class _WornChoicesGroup:
    def __init__(self, selection: LookChoices) -> None:
        self._selection = selection

    def fill(self, host: SettingsHost, section: object) -> None:
        rows: list[ChoiceWidgets] = []
        for choice in self._selection.choices():
            widgets = choice_frame(choice)
            rows.append(widgets)
            host.add_row(section, Row(
                widgets.frame, activate=partial(self._wear, host, choice.value, rows),
                pickable=choice.pickable, chosen=choice.chosen))

    def _wear(self, host: SettingsHost, value: str, rows: list[ChoiceWidgets]) -> None:
        raise NotImplementedError


class LookGroup(_WornChoicesGroup):
    def _wear(self, host: SettingsHost, look: str, rows: list[ChoiceWidgets]) -> None:
        self._selection.choose(look)
        _show_rechosen(host, self._selection.choices(), rows)
        host.look_changed()


class WornAtOnceGroup(_WornChoicesGroup):
    def _wear(self, host: SettingsHost, look: str, rows: list[ChoiceWidgets]) -> None:
        self._selection.choose(look)
        _show_rechosen(host, self._selection.choices(), rows)


class RecallShortcutGroup:
    def __init__(self, shortcut: RecallShortcut) -> None:
        self._shortcut = shortcut

    def fill(self, host: SettingsHost, section: object) -> None:
        rows: list[ChoiceWidgets] = []
        for choice in self._shortcut.choices():
            widgets = choice_frame(choice)
            rows.append(widgets)
            activate = (partial(self._record, host, rows) if isinstance(choice.value, OwnShortcut)
                        else partial(self._choose, host, rows, choice.value))
            host.add_row(section, Row(
                widgets.frame, activate=activate, pickable=choice.pickable, chosen=choice.chosen))

    def _choose(self, host: SettingsHost, rows: list[ChoiceWidgets], shortcut: Shortcut) -> None:
        self._shortcut.choose(shortcut)
        _show_rechosen(host, self._shortcut.choices(), rows)

    def _record(self, host: SettingsHost, rows: list[ChoiceWidgets]) -> None:
        host.open_above_with_hints(
            ShortcutRecorder(partial(self._take_recorded, host, rows), self._shortcut.family,
                             host.gamepad, host.feedback, dim=False),
            home_hints.SHORTCUT_RECORDER)

    def _take_recorded(self, host: SettingsHost, rows: list[ChoiceWidgets],
                       buttons: frozenset[RecallButton]) -> None:
        ways = ways_to_use(buttons)
        if len(ways) == 1:
            self._choose(host, rows, ways[0])
            return
        host.open_above(ChoicePicker(
            translate("Kasual Desktop", "Press or hold?"),
            [Choice(self._shortcut.label(way), way, pickable=True, chosen=False) for way in ways],
            partial(self._choose, host, rows), host.gamepad, host.feedback, dim=False))


class InterfaceEffectGroup(_WornChoicesGroup):
    def _wear(self, host: SettingsHost, effect: str, rows: list[ChoiceWidgets]) -> None:
        self._selection.choose(effect)
        host.press_trail()
        _show_rechosen(host, self._selection.choices(), rows)


class WallpaperGroup:
    def __init__(self, selection: WallpaperSelection) -> None:
        self._selection = selection

    def fill(self, host: SettingsHost, section: object) -> None:
        rows: list[ChoiceWidgets] = []
        selection = self._selection
        wear: dict[WallpaperChoice, Callable[[], None]] = {
            WallpaperSource.SYSTEM: partial(self._wear, host, selection.wear_system, rows),
            WallpaperSource.OWN: partial(self._pick_own_picture, host, rows),
            WallpaperSource.VIDEO: partial(self._pick_own_video, host, rows)}
        wear |= {animation: partial(self._wear, host, partial(selection.wear_animated, animation), rows)
                 for animation in Animation}
        for choice in selection.choices():
            widgets = choice_frame(choice)
            rows.append(widgets)
            options = (partial(self._open_animation_settings, host, choice.value, choice.label)
                       if isinstance(choice.value, Animation) else None)
            sides = (Side(_OPTIONS_GLYPH, options),) if options is not None else ()
            host.add_row(section, Row(widgets.frame, activate=wear[choice.value],
                                      pickable=choice.pickable, chosen=choice.chosen,
                                      options=options, sides=sides))

    def _open_animation_settings(self, host: SettingsHost, animation: Animation, title: str) -> None:
        settings = AnimationSettings(title, self._selection, animation, host.gamepad, host.feedback,
                                     dim=False)
        settings.hints_changed.connect(host.show_hints)
        host.open_above_with_hints(settings, home_hints.ANIMATION_SETTINGS)

    def _wear(self, host: SettingsHost, wear: Callable[[], None], rows: list[ChoiceWidgets]) -> None:
        wear()
        _show_rechosen(host, self._selection.choices(), rows)

    def _pick_own_picture(self, host: SettingsHost, rows: list[ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own picture"),
            folder_or_home(self._selection.folder_to_pick_from()), PICTURES,
            partial(self._wear_own, self._selection.wear_own, rows),
            host.gamepad, host.feedback, dim=False, preview=PicturePreview)
        host.open_above_with_hints(picker, home_hints.FILE_PICKER)

    def _pick_own_video(self, host: SettingsHost, rows: list[ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own video"),
            folder_or_home(self._selection.folder_to_pick_video_from()), VIDEOS,
            partial(self._wear_own, self._selection.wear_own_video, rows),
            host.gamepad, host.feedback, dim=False, preview=VideoPreview)
        host.open_above_with_hints(picker, home_hints.FILE_PICKER)

    def _wear_own(self, wear: Callable[[str], None], rows: list[ChoiceWidgets], file: Path) -> None:
        wear(str(file))
        show_choices(self._selection.choices(), rows)


class BackgroundSoundGroup:
    def __init__(self, selection: BackgroundSoundSelection) -> None:
        self._selection = selection

    def fill(self, host: SettingsHost, section: object) -> None:
        rows: list[ChoiceWidgets] = []
        selection = self._selection
        for choice in selection.choices():
            widgets = choice_frame(choice)
            rows.append(widgets)
            sides = ((Side(_CREDITS_GLYPH, partial(self._open_credits, host, choice.value)),)
                     if isinstance(choice.value, LibrarySound) else ())
            host.add_row(section, Row(
                widgets.frame, activate=self._action(host, choice.value, rows),
                pickable=choice.pickable, chosen=choice.chosen, sides=sides))
        host.add_slider(section, range(SILENT, FULL_VOLUME + 1, VOLUME_STEP), selection.volume,
                        volume_label, selection.set_volume, glyph=_VOLUME_GLYPH)

    @staticmethod
    def _open_credits(host: SettingsHost, sound: LibrarySound) -> None:
        host.open_above_with_hints(SoundCredits(sound, host.gamepad, host.feedback, dim=False),
                                   home_hints.SOUND_CREDITS)

    def _action(self, host: SettingsHost, choice: BackgroundSoundChoice,
                rows: list[ChoiceWidgets]) -> Callable[[], None]:
        if choice is SoundSource.OWN:
            return partial(self._pick_own, host, rows)
        play = (partial(self._selection.play_from_library, choice)
                if isinstance(choice, LibrarySound) else self._selection.play_nothing)
        return partial(self._play, host, play, rows)

    def _play(self, host: SettingsHost, play: Callable[[], None], rows: list[ChoiceWidgets]) -> None:
        play()
        _show_rechosen(host, self._selection.choices(), rows)

    def _pick_own(self, host: SettingsHost, rows: list[ChoiceWidgets]) -> None:
        picker = FilePicker(
            translate("Kasual Desktop", "Own sound"),
            folder_or_home(self._selection.folder_to_pick_from()), SOUNDS,
            partial(self._play_own, rows),
            host.gamepad, host.feedback, dim=False,
            preview=partial(SoundPreview, listen=self._audition))
        picker.gone.connect(self._selection.end_audition)
        host.open_above_with_hints(picker, home_hints.FILE_PICKER)

    def _play_own(self, rows: list[ChoiceWidgets], sound: Path) -> None:
        self._selection.play_own(str(sound))
        show_choices(self._selection.choices(), rows)

    def _audition(self, sound: Path | None) -> None:
        self._selection.audition(str(sound) if sound is not None else None)


class ClockGroup:
    def __init__(self, clock: ClockDisplay) -> None:
        self._clock = clock

    def fill(self, host: SettingsHost, section: object) -> None:
        for option in ClockOption:
            frame, _label, switch = labelled_switch(clock_option_label(option), self._clock.is_on(option))
            host.add_row(section, Row(frame, activate=partial(self._flip, host, option, switch)))

    def _flip(self, host: SettingsHost, option: ClockOption, switch: ToggleSwitch) -> None:
        self._clock.flip(option)
        switch.set_on(self._clock.is_on(option))
        host.feedback.play(Cue.SELECT)


class SwitchGroup:
    def __init__(self, label: str, setting: Switch) -> None:
        self._label = label
        self._setting = setting

    def fill(self, host: SettingsHost, section: object) -> None:
        frame, _label, switch = labelled_switch(self._label, self._setting.is_enabled())
        host.add_row(section, Row(frame, activate=partial(self._flip, host, switch)))

    def _flip(self, host: SettingsHost, switch: ToggleSwitch) -> None:
        self._setting.set_enabled(not self._setting.is_enabled())
        switch.set_on(self._setting.is_enabled())
        host.feedback.play(Cue.SELECT)


class LibrariesGroup:
    def __init__(self, arrangement: LibraryArrangement, shortcuts: LibraryShortcuts | None) -> None:
        self._arrangement = arrangement
        self._shortcuts = shortcuts

    def fill(self, host: SettingsHost, section: object) -> None:
        rows: list[tuple[QLabel, ToggleSwitch]] = []
        libraries = self._arrangement.libraries()
        last = len(libraries) - 1
        for place, library in enumerate(libraries):
            frame, label, switch = labelled_switch(library_name(library.launcher), library.visible)
            rows.append((label, switch))
            options = (partial(self._open_shortcuts, host, place, self._shortcuts)
                       if self._shortcuts is not None else None)
            host.add_row(section, Row(
                frame, activate=partial(self._flip, host, place, rows), options=options,
                sides=(Side(_MOVE_UP_GLYPH, partial(self._move, host, place, -1, rows),
                            enabled=place > 0),
                       Side(_MOVE_DOWN_GLYPH, partial(self._move, host, place, +1, rows),
                            enabled=place < last),
                       *((Side(_OPTIONS_GLYPH, options),) if options is not None else ()))))

    def _flip(self, host: SettingsHost, place: int, rows: list[tuple[QLabel, ToggleSwitch]]) -> None:
        self._arrangement.flip(self._arrangement.libraries()[place].launcher)
        self._show(rows)
        host.feedback.play(Cue.SELECT)
        host.announce_libraries_changed()

    def _open_shortcuts(self, host: SettingsHost, place: int, shortcuts: LibraryShortcuts) -> None:
        library = self._arrangement.libraries()[place].launcher
        host.open_above(ChoicePicker(
            translate("Kasual Desktop", "{0} — opening the Home Menu").format(library_name(library)),
            shortcuts.choices(library), partial(shortcuts.choose, library),
            host.gamepad, host.feedback, dim=False))

    def _move(self, host: SettingsHost, place: int, step: int,
              rows: list[tuple[QLabel, ToggleSwitch]]) -> None:
        if not self._arrangement.move(self._arrangement.libraries()[place].launcher, step):
            return
        self._show(rows, animate=False)
        host.feedback.play(Cue.SELECT)
        host.move_row_cursor(step)
        host.announce_libraries_changed()

    def _show(self, rows: list[tuple[QLabel, ToggleSwitch]], animate: bool = True) -> None:
        for (label, switch), library in zip(rows, self._arrangement.libraries()):
            label.setText(library_name(library.launcher))
            switch.set_on(library.visible, animate=animate)


class LibraryTitlesGroup:
    def __init__(self, arrangement: LibraryArrangement) -> None:
        self._arrangement = arrangement

    def fill(self, host: SettingsHost, section: object) -> None:
        frame, _label, switch = labelled_switch(
            translate("Kasual Desktop", "Show library labels"), self._arrangement.titles_shown())
        host.add_row(section, Row(frame, activate=partial(self._flip, host, switch)))

    def _flip(self, host: SettingsHost, switch: ToggleSwitch) -> None:
        self._arrangement.flip_titles()
        switch.set_on(self._arrangement.titles_shown())
        host.feedback.play(Cue.SELECT)
        host.announce_libraries_changed()


class AccentGroup:
    def __init__(self, selection: AccentSelection) -> None:
        self._selection = selection

    def fill(self, host: SettingsHost, section: object) -> None:
        chosen = self._selection.chosen()
        frame = ColorField(accent_label(chosen), accent_color(chosen, None))
        host.add_row(section, Row(frame, activate=partial(self._pick, host, frame)))

    def _pick(self, host: SettingsHost, color_field: ColorField) -> None:
        host.open_above(ColorPicker(
            translate("Kasual Desktop", "Accent colour"), self._selection.palette,
            self._selection.chosen(), partial(self._wear, host, color_field),
            host.gamepad, host.feedback,
            extras=[ColorExtra(accent, accent_label(accent), accent_color(accent, None))
                    for accent in NAMED_ACCENTS],
            dim=False))

    def _wear(self, host: SettingsHost, color_field: ColorField, accent: str) -> None:
        self._selection.choose(accent)
        color_field.show_color(accent_label(accent), accent_color(accent, None))
        host.look_changed()


class RoundnessGroup:
    def __init__(self, selection: RoundnessSelection) -> None:
        self._selection = selection

    def fill(self, host: SettingsHost, section: object) -> None:
        host.add_slider(section, range(Roundness.OFF, Roundness.MAXIMAL + 1), self._selection.chosen,
                        lambda raw: Roundness(raw).label, partial(self._choose, host))

    def _choose(self, host: SettingsHost, raw: int) -> bool:
        chosen = self._selection.choose(Roundness(raw))
        if chosen:
            host.look_adjusted()
        return chosen
