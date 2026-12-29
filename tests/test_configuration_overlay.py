"""The Configuration modal and the screen and audio-output choices it offers."""

from unittest.mock import MagicMock

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QLabel, QScrollArea

from domain.appearance.accent import DEFAULT_ACCENT, SYSTEM_ACCENT
from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.font import PLUS_JAKARTA_SANS, FontSelection
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.interface_size import COMPACT, STANDARD, InterfaceSizeSelection
from domain.appearance.roundness import Roundness
from domain.appearance.settings import AppearanceSettings, SettingsPlace
from domain.appearance.palette import NIGHT_SKY, from_hex, palette_of
from domain.menu.palette import TILE_COLORS
from domain.appearance.wallpaper import (
    Animation, AnimatedWallpaper, VideoWallpaper, WallpaperSelection, WallpaperSource,
)
from domain.audio.background_sound import BackgroundSoundSelection, LibrarySound, License
from domain.audio.kasual_output import output_choices
from domain.audio.output import AudioOutput
from domain.display.choices import screen_choices
from domain.display.display import SYSTEM_DECIDES, Display
from domain.shared.choice import Choice
from domain.shared.feedback import Cue
from domain.shell.wallpaper import Wallpaper
from kasual_kit.navigation import Event
from domain.navigation import hints
from kasual_kit.hints import Button
from domain.system.actions import CONFIGURATION, ActionDeps
from domain.input.recall_buttons import RecallButton
from domain.input.recall_shortcut import RecallShortcut, UnsavedRecallShortcut
from domain.input.vocabulary import GlobalTrigger, OwnTrigger, Trigger
from domain.provisioning.library_shortcuts import LibraryShortcuts, UnsavedLibraryShortcuts
from domain.system.clock_display import ClockDisplay, ClockOption, UnsavedClockPreference
from domain.system.runner import ActionRunner
from tests.pointer import enter

MONITORS = [Display("DP-1", "Dell (DP-1)"), Display("HDMI-A-1", "LG TV (HDMI-A-1)")]
ABSENT = Display("DP-3", "DP-3", connected=False)
SPEAKERS = AudioOutput("alsa.speaker", "USB Audio Speakers")
HDMI = AudioOutput("alsa.hdmi", "HDMI Audio")
HEADPHONES = AudioOutput("alsa.headphones", "USB Audio Front Headphones", connected=False)


class FakeDisplays:
    def __init__(self, options=(), chosen=SYSTEM_DECIDES):
        self._options = list(options)
        self._chosen = chosen
        self.choices = []

    def options(self):
        return self._options

    def chosen(self):
        return self._chosen

    def choose(self, display_id):
        self.choices.append(display_id)
        self._chosen = display_id


class FakeOutputPicker:
    def __init__(self, outputs=(), chosen=SYSTEM_DECIDES):
        self._outputs = list(outputs)
        self._chosen = chosen
        self.choices = []

    def options(self):
        return self._outputs

    def chosen(self):
        return self._chosen

    def choose(self, output_id):
        self.choices.append(output_id)
        self._chosen = output_id


class FakeAutostart:
    def __init__(self, enabled=False, writable=True):
        self._enabled = enabled
        self._writable = writable

    def is_enabled(self):
        return self._enabled

    def set_enabled(self, enabled):
        if self._writable:
            self._enabled = enabled


class FakeAccentSelection:
    palette = ("#1d4ed8", "#dc2626")

    def __init__(self, chosen=SYSTEM_ACCENT):
        self._chosen = self._worn = chosen
        self.choices = []

    def chosen(self):
        return self._chosen

    def choose(self, accent):
        self.choices.append(accent)
        self._chosen = accent

    def awaits_restart(self):
        return self._chosen != self._worn


class FakeRoundnessSelection:
    def __init__(self, chosen=Roundness.MAXIMAL):
        self._chosen = self._worn = chosen

    def chosen(self):
        return self._chosen

    def choose(self, roundness):
        changed = roundness != self._chosen
        self._chosen = roundness
        return changed

    def awaits_restart(self):
        return self._chosen != self._worn


class FakeThemeSelection:
    def __init__(self):
        self._chosen = self._worn = "simple"
        self.choices_made = []

    def choices(self):
        return [Choice(label, theme, True, theme == self._chosen)
                for label, theme in (("System", "system"), ("Simple", "simple"))]

    def choose(self, theme):
        self.choices_made.append(theme)
        self._chosen = theme

    def awaits_restart(self):
        return self._chosen != self._worn


class FakeFontPreference:
    def __init__(self, stored="system"):
        self.stored = stored

    def chosen(self):
        return self.stored

    def set_chosen(self, font):
        self.stored = font


class RestartsBackTo:
    def __init__(self):
        self.places = []
        self._kept = None

    def keep(self, place):
        self._kept = place

    def take(self):
        place, self._kept = self._kept, None
        return place

    def restart(self):
        self.places.append(self.take())


def _overlay(mock_gamepad, displays, audio_output=None, autostart=None,
             accent_selection=None, roundness_selection=None, theme_selection=None, restarts=None,
             wallpaper_selection=None, background_sound=None, font_selection=None, libraries=None,
             interface_effect_selection=None, hud_setup=None, interface_size_selection=None,
             clock=None, recall_shortcut=None, library_shortcuts=None, updates=None, return_to=None):
    from infrastructure.common.qt.overlays.configuration_overlay import ConfigurationOverlay
    restarts = restarts or RestartsBackTo()
    appearance = AppearanceSettings(
        restarts, restarts, theme=theme_selection, font=font_selection,
        accent=accent_selection, roundness=roundness_selection, wallpaper=wallpaper_selection,
        interface_effect=interface_effect_selection, interface_size=interface_size_selection)
    return ConfigurationOverlay(
        mock_gamepad, displays, audio_output or FakeOutputPicker(), MagicMock(),
        autostart=autostart, appearance=appearance, background_sound=background_sound,
        libraries=libraries, hud_setup=hud_setup, clock=clock,
        recall_shortcut=recall_shortcut, library_shortcuts=library_shortcuts, updates=updates,
        return_to=return_to)


def _labels(overlay):
    return [label.text() for label in overlay.findChildren(QLabel)]


def _tab_titles(overlay):
    return [section.tab.frame.findChildren(QLabel)[-1].text() for section in overlay._sections]


def _switch_row(overlay):
    from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
    return next(row for section in overlay._sections for row in section.content
                if row.frame.findChild(ToggleSwitch))


def _press(overlay, *events):
    for event in events:
        overlay._handle_pad(event)


def _open(overlay, title):
    _press(overlay, *[Event.DOWN] * _tab_titles(overlay).index(title), Event.SELECT)


class TestScreenChoices:
    def test_the_system_comes_first_then_every_screen(self):
        choices = screen_choices(FakeDisplays(MONITORS))
        assert [c.value for c in choices] == [SYSTEM_DECIDES, "DP-1", "HDMI-A-1"]

    def test_marks_only_the_chosen_screen(self):
        choices = screen_choices(FakeDisplays(MONITORS, chosen="HDMI-A-1"))
        assert [c.chosen for c in choices] == [False, False, True]

    def test_a_remembered_absent_screen_is_shown_but_not_pickable(self):
        absent = screen_choices(FakeDisplays([*MONITORS, ABSENT], chosen="DP-3"))[-1]
        assert (absent.chosen, absent.pickable) == (True, False)
        assert "DP-3" in absent.label


class TestOutputChoices:
    def test_the_system_comes_first_then_every_output_with_the_chosen_one_marked(self):
        choices = output_choices(FakeOutputPicker([SPEAKERS, HDMI], chosen="alsa.hdmi"))
        assert [(c.value, c.chosen) for c in choices] == [
            (SYSTEM_DECIDES, False), ("alsa.speaker", False), ("alsa.hdmi", True)]

    def test_an_unplugged_output_is_shown_but_not_pickable(self):
        unplugged = output_choices(FakeOutputPicker([HEADPHONES]))[1]
        assert unplugged.pickable is False
        assert "Headphones" in unplugged.label


class TestConfigurationAction:
    def test_opens_the_configuration_overlay(self):
        desktop = MagicMock()
        ActionRunner(ActionDeps(desktop=desktop, power=MagicMock()),
                     confirm=MagicMock()).run(CONFIGURATION)
        desktop.open_configuration_overlay.assert_called_once_with()


class TestConfigurationOverlay:
    def test_lists_every_screen_choice(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert {"Chosen by the system", "Dell (DP-1)", "LG TV (HDMI-A-1)"} <= set(_labels(overlay))

    def test_opens_on_the_first_section_tab(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS),
                           FakeOutputPicker([SPEAKERS]), autostart=FakeAutostart())
        assert (overlay._tab_cursor.index, overlay._in_section) == (0, False)
        assert overlay.hints is hints.CONFIGURATION_SECTIONS

    def test_entering_the_section_starts_on_the_chosen_screen(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS, chosen="HDMI-A-1"))
        _press(overlay, Event.SELECT)
        assert (overlay._in_section, overlay._row_cursor.index) == (True, 2)

    def test_right_enters_the_section_too(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        _press(overlay, Event.RIGHT)
        assert overlay._in_section is True

    def test_back_leaves_the_section_for_its_tab(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        for back in (Event.CANCEL, Event.LEFT):
            _press(overlay, Event.SELECT, back)
            assert overlay._in_section is False
            assert overlay._handle_pad in mock_gamepad._stack

    def test_picking_a_screen_chooses_it_and_closes(self, mock_gamepad):
        displays = FakeDisplays(MONITORS)
        overlay = _overlay(mock_gamepad, displays)
        closed = []
        overlay.closed.connect(lambda: closed.append(True))
        _press(overlay, Event.SELECT, Event.DOWN, Event.SELECT)
        assert displays.choices == ["DP-1"]
        assert closed == [True]

    def test_picking_the_system_chooses_no_screen(self, mock_gamepad):
        displays = FakeDisplays(MONITORS, chosen="DP-1")
        overlay = _overlay(mock_gamepad, displays)
        _press(overlay, Event.SELECT, Event.UP, Event.SELECT)
        assert displays.choices == [SYSTEM_DECIDES]

    def test_skips_a_screen_that_is_not_connected(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays([*MONITORS, ABSENT]))
        _press(overlay, Event.SELECT)
        visited = []
        for _ in range(3):
            _press(overlay, Event.DOWN)
            visited.append(overlay._row_cursor.index)
        assert visited == [1, 2, 2]

    def test_cancel_on_the_tabs_closes_without_choosing(self, mock_gamepad):
        displays = FakeDisplays(MONITORS)
        overlay = _overlay(mock_gamepad, displays)
        _press(overlay, Event.CANCEL)
        assert displays.choices == []
        assert overlay._handle_pad not in mock_gamepad._stack

    def test_the_hint_bar_offers_going_back_inside_a_section(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        shown = []
        overlay.hints_changed.connect(shown.append)
        _press(overlay, Event.SELECT, Event.CANCEL)
        assert shown == [hints.CONFIGURATION, hints.CONFIGURATION_SECTIONS]


class TestInterfaceSize:
    def _open_sizes(self, mock_gamepad, preference, restarts):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), restarts=restarts,
                           interface_size_selection=InterfaceSizeSelection(preference))
        _open(overlay, "Screen")
        _press(overlay, Event.SECTION_NEXT)
        return overlay

    def test_stands_below_the_screens_on_the_size_in_use(self, qapp, mock_gamepad):
        overlay = self._open_sizes(mock_gamepad, FakeFontPreference(STANDARD), RestartsBackTo())
        assert [text for text in _labels(overlay) if text in ("Large", "Standard", "Compact")] == [
            "Large", "Standard", "Compact"]
        assert overlay._row.chosen

    def test_picking_another_size_restarts_back_to_it(self, qapp, mock_gamepad):
        preference, restarts = FakeFontPreference(STANDARD), RestartsBackTo()
        overlay = self._open_sizes(mock_gamepad, preference, restarts)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert (preference.stored, restarts.places) == (
            COMPACT, [SettingsPlace(0, overlay._row_cursor.index)])

    def test_is_left_out_when_kasual_desktop_does_not_set_the_scale(self, qapp, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert "Interface size" not in _labels(overlay)


class TestAudioSection:
    def test_lists_every_output_under_its_own_tab(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS),
                           FakeOutputPicker([SPEAKERS, HDMI]))
        assert _tab_titles(overlay) == ["Screen", "Sound"]
        assert {"USB Audio Speakers", "HDMI Audio"} <= set(_labels(overlay))
        assert _labels(overlay).count("Chosen by the system") == 2

    def test_is_left_out_when_the_system_offers_no_outputs(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert "Sound" not in _tab_titles(overlay)
        assert "Audio output" not in _labels(overlay)

    def test_picking_an_output_chooses_it_for_kasual_and_leaves_the_screen_alone(
            self, mock_gamepad):
        displays = FakeDisplays(MONITORS)
        outputs = FakeOutputPicker([SPEAKERS, HDMI])
        overlay = _overlay(mock_gamepad, displays, outputs)
        _open(overlay, "Sound")
        _press(overlay, Event.DOWN, Event.DOWN, Event.SELECT)
        assert outputs.choices == ["alsa.hdmi"]
        assert displays.choices == []

    def test_picking_the_system_hands_the_choice_back(self, mock_gamepad):
        outputs = FakeOutputPicker([SPEAKERS, HDMI], chosen="alsa.hdmi")
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), outputs)
        _open(overlay, "Sound")
        _press(overlay, Event.UP, Event.UP, Event.SELECT)
        assert outputs.choices == [SYSTEM_DECIDES]

    def test_skips_an_unplugged_output(self, mock_gamepad):
        outputs = FakeOutputPicker([SPEAKERS, HEADPHONES, HDMI])
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), outputs)
        _open(overlay, "Sound")
        _press(overlay, Event.DOWN, Event.DOWN, Event.SELECT)
        assert outputs.choices == ["alsa.hdmi"]


class TestLibrariesSection:
    def _overlay(self, mock_gamepad, order=(), hidden=(), titles_shown=True, shortcuts=None):
        from domain.provisioning.library_arrangement import LibraryArrangement
        from tests.test_library_arrangement import FakePreference
        preference = FakePreference(order, hidden, titles_shown)
        arrangement = LibraryArrangement(preference, ["Steam", "Heroic"])
        overlay = _overlay(mock_gamepad, FakeDisplays(), libraries=arrangement,
                           library_shortcuts=shortcuts)
        _open(overlay, "Libraries")
        return overlay, preference

    @staticmethod
    def _shown(overlay):
        from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
        return [(row.frame.findChildren(QLabel)[0].text(), row.frame.findChild(ToggleSwitch).isChecked())
                for row in overlay._section.content if row.group == 0]

    @staticmethod
    def _labels_switch(overlay):
        from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
        return overlay._section.content[-1].frame.findChild(ToggleSwitch)

    def test_is_left_out_without_libraries(self, mock_gamepad):
        assert "Libraries" not in _tab_titles(_overlay(mock_gamepad, FakeDisplays()))

    def test_lists_each_library_in_the_chosen_order_with_its_visibility(self, mock_gamepad):
        overlay, _preference = self._overlay(mock_gamepad, order=["Heroic", "Steam"], hidden=["Steam"])
        assert self._shown(overlay) == [("Heroic", True), ("Steam", False)]

    def test_a_hides_the_library(self, mock_gamepad):
        overlay, preference = self._overlay(mock_gamepad)
        _press(overlay, Event.SELECT)
        assert preference.stored_hidden == {"Steam"}
        assert self._shown(overlay) == [("Steam", False), ("Heroic", True)]

    def test_right_steps_past_the_greyed_up_button_onto_down(self, mock_gamepad):
        overlay, _preference = self._overlay(mock_gamepad)
        _press(overlay, Event.RIGHT)
        assert overlay._side == 2
        assert overlay.hints is hints.CONFIGURATION_WITH_BUTTONS

    def test_moving_down_carries_the_cursor_with_the_library(self, mock_gamepad):
        overlay, preference = self._overlay(mock_gamepad)
        _press(overlay, Event.RIGHT, Event.SELECT)
        assert preference.stored_order == ["Heroic", "Steam"]
        assert self._shown(overlay) == [("Heroic", True), ("Steam", True)]
        assert (overlay._row_cursor.index, overlay._side) == (1, 1)

    def test_moving_up_brings_it_back(self, mock_gamepad):
        overlay, preference = self._overlay(mock_gamepad)
        _press(overlay, Event.RIGHT, Event.SELECT, Event.SELECT)
        assert preference.stored_order == ["Steam", "Heroic"]
        assert overlay._row_cursor.index == 0

    def test_every_change_is_announced_at_once(self, mock_gamepad):
        overlay, _preference = self._overlay(mock_gamepad)
        changes = []
        overlay.libraries_changed.connect(lambda: changes.append(overlay._row_cursor.index))
        _press(overlay, Event.SELECT, Event.RIGHT, Event.SELECT, Event.LEFT, Event.UP)
        assert changes == [0, 1]

    def test_left_from_the_buttons_comes_back_to_the_switch(self, mock_gamepad):
        overlay, _preference = self._overlay(mock_gamepad)
        _press(overlay, Event.DOWN, Event.RIGHT, Event.LEFT)
        assert overlay._in_section and overlay._side == 0

    def test_y_picks_the_shortcut_of_the_library_even_after_it_was_moved(self, mock_gamepad):
        shortcuts = LibraryShortcuts(UnsavedLibraryShortcuts(), RecallShortcut(UnsavedRecallShortcut()))
        overlay, _preference = self._overlay(mock_gamepad, shortcuts=shortcuts)
        _press(overlay, Event.RIGHT, Event.SELECT, Event.LEFT, Event.ACTIONS)
        for event in (Event.DOWN, Event.SELECT):
            mock_gamepad.top_handler()(event)
        assert [choice.value for choice in shortcuts.choices("Steam") if choice.chosen] == [
            Trigger.SELECT_START_PRESS]
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_shows_whether_the_labels_are_on(self, mock_gamepad):
        on, _preference = self._overlay(mock_gamepad)
        off, _preference = self._overlay(mock_gamepad, titles_shown=False)
        assert self._labels_switch(on).isChecked() is True
        assert self._labels_switch(off).isChecked() is False

    def test_the_last_row_turns_every_label_off(self, mock_gamepad):
        overlay, preference = self._overlay(mock_gamepad)
        changes = []
        overlay.libraries_changed.connect(lambda: changes.append(True))
        _press(overlay, Event.DOWN, Event.DOWN, Event.SELECT)
        assert preference.stored_titles_shown is False
        assert self._labels_switch(overlay).isChecked() is False
        assert changes == [True]


class TestNewVersionsSection:
    def _opened(self, mock_gamepad, **about):
        from tests.test_update_watch import build
        updates = build(**about)
        overlay = _overlay(mock_gamepad, FakeDisplays(), updates=updates.watch)
        _open(overlay, "System")
        return overlay, updates

    def test_the_switch_turns_the_notices_off(self, mock_gamepad):
        overlay, updates = self._opened(mock_gamepad)
        _press(overlay, Event.SELECT)
        assert updates.watch.is_enabled() is False

    def test_check_now_shows_what_it_found(self, mock_gamepad):
        overlay, updates = self._opened(mock_gamepad, latest="1.6.0")
        assert "Installed version: 1.5.0" in _labels(overlay)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert "Checking for a new version…" in _labels(overlay)
        updates.lookup.finish()
        assert "Version 1.6.0 is available" in _labels(overlay)
        assert any("github.com/thanek/kasual-desktop/releases" in label for label in _labels(overlay))

    def test_an_answer_after_the_window_is_gone_does_no_harm(self, mock_gamepad):
        from PyQt6 import sip
        overlay, updates = self._opened(mock_gamepad, latest="1.6.0")
        updates.watch.check_now()
        sip.delete(overlay)
        updates.lookup.finish()
        assert updates.watch.available == "1.6.0"


class TestStartupSection:
    def _switch(self, overlay):
        from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
        return overlay.findChild(ToggleSwitch)

    def test_is_left_out_where_the_session_cannot_autostart(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert "Startup" not in _labels(overlay)

    def test_shows_the_current_state(self, mock_gamepad):
        on = _overlay(mock_gamepad, FakeDisplays(), autostart=FakeAutostart(enabled=True))
        off = _overlay(mock_gamepad, FakeDisplays(), autostart=FakeAutostart())
        assert self._switch(on).isChecked() is True
        assert self._switch(off).isChecked() is False

    def test_selecting_it_flips_it_and_stays_open(self, mock_gamepad):
        autostart, displays = FakeAutostart(), FakeDisplays(MONITORS)
        overlay = _overlay(mock_gamepad, displays, autostart=autostart)
        _open(overlay, "System")
        _press(overlay, Event.SELECT)
        assert autostart.is_enabled() is True
        assert self._switch(overlay).isChecked() is True
        assert overlay._handle_pad in mock_gamepad._stack
        _press(overlay, Event.SELECT)
        assert autostart.is_enabled() is False
        assert displays.choices == []

    def test_clicking_it_flips_it(self, mock_gamepad):
        autostart = FakeAutostart()
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), autostart=autostart)
        _switch_row(overlay).frame.mousePressEvent(None)
        assert autostart.is_enabled() is True
        assert overlay._in_section is True

    def test_a_refused_change_is_not_shown_as_made(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           autostart=FakeAutostart(writable=False))
        _open(overlay, "System")
        _press(overlay, Event.SELECT)
        assert self._switch(overlay).isChecked() is False


class TestRecallShortcutSettings:
    def test_choosing_works_at_once_and_stays_open(self, mock_gamepad):
        shortcut = RecallShortcut(UnsavedRecallShortcut())
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), recall_shortcut=shortcut)
        _open(overlay, "System")
        _press(overlay, Event.DOWN, Event.DOWN, Event.SELECT)
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) is Trigger.SELECT_START_PRESS
        assert overlay._handle_pad in mock_gamepad._stack

    def _record(self, mock_gamepad, *steps):
        shortcut = RecallShortcut(UnsavedRecallShortcut())
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), recall_shortcut=shortcut)
        _open(overlay, "System")
        _press(overlay, *[Event.DOWN] * len(Trigger), Event.SELECT)
        self._hold(mock_gamepad, *steps)
        return overlay, shortcut

    @staticmethod
    def _hold(mock_gamepad, *steps):
        for button, down in steps:
            mock_gamepad._on_heard_hop(button, down)

    def test_a_recorded_button_is_worn_as_a_hold(self, mock_gamepad):
        overlay, shortcut = self._record(mock_gamepad, (RecallButton.L3, True), (RecallButton.L3, False))
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) == OwnTrigger(frozenset({RecallButton.L3}), True)
        assert "Own: Hold L3" in _labels(overlay)
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_a_recorded_combination_asks_whether_to_press_or_hold(self, mock_gamepad):
        overlay, shortcut = self._record(
            mock_gamepad, (RecallButton.LB, True), (RecallButton.DOWN, True),
            (RecallButton.LB, False), (RecallButton.DOWN, False))
        for event in (Event.DOWN, Event.SELECT):
            mock_gamepad.top_handler()(event)
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) == OwnTrigger(
            frozenset({RecallButton.LB, RecallButton.DOWN}), True)
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_a_refused_button_is_explained_and_recording_goes_on(self, mock_gamepad):
        overlay, shortcut = self._record(mock_gamepad, (RecallButton.LB, True), (RecallButton.LB, False))
        assert "only together" in overlay._above.note
        self._hold(mock_gamepad, (RecallButton.R3, True), (RecallButton.R3, False))
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) == OwnTrigger(frozenset({RecallButton.R3}), True)

    @pytest.mark.parametrize("by_keyboard", [True, False])
    def test_backing_out_changes_nothing(self, mock_gamepad, by_keyboard):
        overlay, shortcut = self._record(mock_gamepad)
        if by_keyboard:
            mock_gamepad.inject(Event.CANCEL)
        else:
            self._hold(mock_gamepad, (RecallButton.B, True))
        assert shortcut.over(GlobalTrigger.NOT_CHOSEN) is Trigger.HOME_PRESS
        assert mock_gamepad.top_handler() == overlay._handle_pad


class TestClockSettings:
    def _overlay(self, mock_gamepad, autostart=None):
        clock = ClockDisplay(UnsavedClockPreference())
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), clock=clock, autostart=autostart)
        _open(overlay, "System")
        return overlay, clock

    def test_stand_above_the_startup_setting(self, mock_gamepad):
        overlay, _clock = self._overlay(mock_gamepad, FakeAutostart())
        labels = _labels(overlay)
        shown = ["Date and time", "24-hour time", "Show seconds", "Show date", "Show day of the week", "Startup"]
        assert [label for label in labels if label in shown] == shown

    def test_stay_where_the_session_cannot_autostart(self, mock_gamepad):
        overlay, _clock = self._overlay(mock_gamepad)
        assert "Startup" not in _labels(overlay)

    def test_selecting_one_flips_only_it(self, mock_gamepad):
        overlay, clock = self._overlay(mock_gamepad)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert [option for option in ClockOption if not clock.is_on(option)] == [ClockOption.SECONDS]


class FakeHudEnvironment:
    def __init__(self, carried):
        self.carried = carried

    def carried_by_session(self):
        return self.carried


class FakeHud:
    def __init__(self, available=True):
        self.available = available

    def is_available(self):
        return self.available


class NoFacts:
    def machine(self):
        from domain.setup.plan import MachineProfile
        return MachineProfile(arch="x86_64")

    def has_command(self, name):
        return False

    def path_exists(self, pattern):
        return False


def _hud_setup(environment, hud=None):
    from domain.setup.readiness import SetupReadiness
    from domain.system.hud_setup import HudInSession
    from domain.system.hud_setup_recipes import all_recipes
    return SetupReadiness(HudInSession(environment, hud or FakeHud()), NoFacts(), all_recipes())


class TestMangoHudSection:
    def test_is_left_out_where_there_is_no_hud_to_set_up(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert "MangoHud" not in _tab_titles(overlay)

    def test_a_session_carrying_the_hud_needs_no_instructions(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(), hud_setup=_hud_setup(FakeHudEnvironment(True)))
        labels = _labels(overlay)
        assert "Every game in this session can show the HUD" in labels
        assert not any("Let Kasual Desktop start your launcher" in label for label in labels)

    def test_a_session_without_it_shows_the_ways_out(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(), hud_setup=_hud_setup(FakeHudEnvironment(False)))
        labels = _labels(overlay)
        assert "Only games Kasual Desktop starts get the HUD" in labels
        assert any("Let Kasual Desktop start your launcher" in label for label in labels)
        assert any("MANGOHUD=1 >" in label for label in labels)

    def test_without_mangohud_it_says_how_to_set_it_up(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           hud_setup=_hud_setup(FakeHudEnvironment(True), FakeHud(available=False)))
        labels = _labels(overlay)
        assert "Kasual Desktop does not see MangoHud" in labels
        assert any("Install MangoHud" in label for label in labels)

    def test_checking_again_shows_what_changed_since(self, mock_gamepad):
        environment = FakeHudEnvironment(False)
        overlay = _overlay(mock_gamepad, FakeDisplays(), hud_setup=_hud_setup(environment))
        environment.carried = True
        _open(overlay, "MangoHud")
        _press(overlay, Event.SELECT)
        assert "Every game in this session can show the HUD" in _labels(overlay)
        assert overlay._handle_pad in mock_gamepad._stack


class TestLongLists:
    MANY_SCREENS = [Display(f"DP-{n}", f"Screen {n}") for n in range(30)]

    def _overlay(self, mock_gamepad, qapp, screen=None):
        overlay = _overlay(mock_gamepad, FakeDisplays(self.MANY_SCREENS, chosen=screen))
        overlay.show()
        qapp.processEvents()
        return overlay

    def _fully_visible(self, row):
        return row.frame.visibleRegion().boundingRect().height() == row.frame.height()

    def test_a_short_section_has_nothing_to_scroll(self, mock_gamepad, qapp):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        overlay.show()
        qapp.processEvents()
        assert all(self._fully_visible(row) for row in overlay._section.content)

    def test_opens_with_the_chosen_row_in_view(self, mock_gamepad, qapp):
        overlay = self._overlay(mock_gamepad, qapp, screen="DP-29")
        assert self._fully_visible(overlay._section.content[-1])

    def test_the_selected_row_is_always_visible(self, mock_gamepad, qapp):
        overlay = self._overlay(mock_gamepad, qapp)
        rows = overlay._section.content
        _press(overlay, Event.SELECT)
        for event in [Event.DOWN] * len(rows) + [Event.UP] * len(rows):
            assert self._fully_visible(rows[overlay._row_cursor.index])
            _press(overlay, event)
            qapp.processEvents()


class TestSectionSwitching:
    def _overlay(self, mock_gamepad, screen=None, output=None, outputs=(SPEAKERS, HDMI)):
        return _overlay(
            mock_gamepad, FakeDisplays(MONITORS, chosen=screen),
            FakeOutputPicker(outputs, chosen=output), autostart=FakeAutostart())

    def test_up_and_down_walk_the_tabs_and_show_their_sections(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        visited = []
        for event in (Event.DOWN, Event.DOWN, Event.DOWN, Event.UP):
            _press(overlay, event)
            visited.append(overlay._pages.currentIndex())
        assert visited == [1, 2, 2, 1]
        assert overlay._in_section is False

    def test_bumpers_jump_between_sections_and_stop_at_the_ends(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        visited = []
        for event in [Event.SECTION_NEXT] * 3 + [Event.SECTION_PREV] * 3:
            _press(overlay, event)
            visited.append(overlay._tab_cursor.index)
        assert visited == [1, 2, 2, 1, 0, 0]

    def test_bumpers_inside_a_section_land_on_what_is_chosen_there(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad, output="alsa.hdmi")
        _press(overlay, Event.SELECT, Event.SECTION_NEXT)
        assert (overlay._in_section, overlay._tab_cursor.index, overlay._row_cursor.index) == (
            True, 1, 2)

    def test_returns_to_the_row_it_left(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _press(overlay, Event.SELECT, Event.DOWN, Event.SECTION_NEXT, Event.SECTION_PREV)
        assert overlay._row_cursor.index == 1

    def test_never_lands_on_an_unplugged_output(self, mock_gamepad):
        overlay = self._overlay(
            mock_gamepad, output=HEADPHONES.id, outputs=(HEADPHONES, HDMI))
        _open(overlay, "Sound")
        assert overlay._row_cursor.index == 0

    def test_staying_put_makes_no_sound(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        overlay._feedback.reset_mock()
        _press(overlay, Event.SECTION_PREV, Event.UP)
        overlay._feedback.play.assert_not_called()

    def test_clicking_a_tab_shows_its_section(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _press(overlay, Event.SELECT)
        overlay._sections[2].tab.frame.mousePressEvent(None)
        assert (overlay._tab_cursor.index, overlay._in_section) == (2, False)

    def test_the_hint_bar_mentions_the_bumpers(self):
        assert [hint.button for hint in hints.CONFIGURATION.bumpers] == [
            Button.LB, Button.RB]


class TestAppearance:
    SIMPLE, CORNERS, ACCENT = 1, 2, 3

    def _overlay(self, mock_gamepad, theme=True, restarts=None):
        return _overlay(mock_gamepad, FakeDisplays(), autostart=FakeAutostart(),
                        theme_selection=FakeThemeSelection() if theme else None,
                        accent_selection=FakeAccentSelection(),
                        roundness_selection=FakeRoundnessSelection(), restarts=restarts)

    def test_gathers_the_theme_the_accent_and_the_corners_under_one_tab(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        assert _tab_titles(overlay) == ["Screen", "Personalization", "System"]
        assert {"Theme", "Accent colour", "Rounded corners"} <= set(_labels(overlay))

    def test_puts_what_is_worn_at_once_before_what_waits_for_a_restart(self, mock_gamepad):
        wallpaper = WallpaperSelection(FakeWallpaperPreference(), FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        effect = InterfaceEffectSelection(FakeFontPreference(stored="none"), lambda _effect: None)
        overlay = _overlay(mock_gamepad, FakeDisplays(), wallpaper_selection=wallpaper,
                           interface_effect_selection=effect, theme_selection=FakeThemeSelection(),
                           roundness_selection=FakeRoundnessSelection(),
                           accent_selection=FakeAccentSelection(),
                           font_selection=FontSelection(FakeFontPreference(), lambda _font: None))
        headings = ["Wallpaper", "Interface effect", "Fonts", "Theme", "Rounded corners", "Accent colour"]
        labels = _labels(overlay)
        assert sorted(headings, key=labels.index) == headings

    RESTART_NOTICE = "Changing the settings below restarts Kasual Desktop and brings you back here."

    def test_warns_of_the_restart_just_above_the_theme(self, mock_gamepad):
        effect = InterfaceEffectSelection(FakeFontPreference(stored="none"), lambda _effect: None)
        overlay = _overlay(mock_gamepad, FakeDisplays(), interface_effect_selection=effect,
                           theme_selection=FakeThemeSelection(),
                           roundness_selection=FakeRoundnessSelection())
        labels = _labels(overlay)
        assert labels.count(self.RESTART_NOTICE) == 1
        assert labels.index("Smooth") < labels.index(self.RESTART_NOTICE) == labels.index("Theme") - 1

    def test_warns_above_the_first_setting_awaiting_a_restart(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(), roundness_selection=FakeRoundnessSelection())
        labels = _labels(overlay)
        assert labels.index(self.RESTART_NOTICE) == labels.index("Rounded corners") - 1

    def test_does_not_warn_when_nothing_awaits_a_restart(self, mock_gamepad):
        effect = InterfaceEffectSelection(FakeFontPreference(stored="none"), lambda _effect: None)
        overlay = _overlay(mock_gamepad, FakeDisplays(), interface_effect_selection=effect)
        assert self.RESTART_NOTICE not in _labels(overlay)

    def test_a_interface_effect_is_worn_at_once_without_a_restart(self, mock_gamepad):
        worn, restarts = [], RestartsBackTo()
        selection = InterfaceEffectSelection(FakeFontPreference(stored="none"), worn.append)
        overlay = _overlay(mock_gamepad, FakeDisplays(), interface_effect_selection=selection, restarts=restarts)
        assert {"Interface effect", "No effect", "Smooth", "Gel"} <= set(_labels(overlay))
        _open(overlay, "Personalization")
        overlay._handle_pad(Event.DOWN)
        overlay._handle_pad(Event.SELECT)
        assert worn == ["none", "smooth"]
        overlay._handle_pad(Event.CANCEL)
        assert restarts.places == []

    def test_is_left_out_without_anything_to_change(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays())
        assert "Personalization" not in _tab_titles(overlay)

    def test_shows_only_what_can_be_changed(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad, theme=False)
        assert "Theme" not in _labels(overlay)
        assert "Rounded corners" in _labels(overlay)

    def test_opens_on_the_worn_theme(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _open(overlay, "Personalization")
        assert overlay._row_cursor.index == self.SIMPLE

    def test_up_and_down_cross_between_its_sections(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _open(overlay, "Personalization")
        visited = []
        for event in (Event.DOWN, Event.DOWN, Event.UP):
            _press(overlay, event)
            visited.append(overlay._row_cursor.index)
        assert visited == [self.CORNERS, self.ACCENT, self.CORNERS]

    def test_bumpers_walk_its_sections_before_the_next_tab(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _open(overlay, "Personalization")
        visited = []
        for event in [Event.SECTION_NEXT] * 3 + [Event.SECTION_PREV] * 4:
            _press(overlay, event)
            visited.append((overlay._tab_cursor.index, overlay._row_cursor.index))
        assert visited == [(1, self.CORNERS), (1, self.ACCENT), (2, 0),
                           (1, self.ACCENT), (1, self.CORNERS), (1, self.SIMPLE), (0, 0)]
        assert overlay._in_section is True

    def test_bumpers_come_back_to_the_row_left_in_a_section(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad)
        _open(overlay, "Personalization")
        _press(overlay, Event.UP, Event.SECTION_NEXT, Event.SECTION_PREV)
        assert overlay._row_cursor.index == 0

    def test_picking_a_theme_chooses_it_and_stays_open(self, mock_gamepad):
        theme = FakeThemeSelection()
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=theme)
        _open(overlay, "Personalization")
        _press(overlay, Event.UP, Event.SELECT)
        assert theme.choices_made == ["system"]
        assert overlay._handle_pad in mock_gamepad._stack

    def test_the_picked_theme_takes_the_mark(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection())
        _open(overlay, "Personalization")
        _press(overlay, Event.UP, Event.SELECT)
        marks = [row.frame.findChildren(QLabel)[0] for row in overlay._section.content]
        assert [not mark.pixmap().isNull() for mark in marks] == [True, False]

    def test_offers_the_fonts_before_what_waits_for_a_restart(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection(),
                           font_selection=FontSelection(FakeFontPreference(), lambda _font: None))
        labels = _labels(overlay)
        assert labels.index("Fonts") < labels.index(self.RESTART_NOTICE)
        assert {"Inter", "Outfit", "Plus Jakarta Sans"} <= set(labels)

    def test_a_font_is_worn_at_once_without_a_restart(self, mock_gamepad):
        worn, restarts, preference = [], RestartsBackTo(), FakeFontPreference()
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           font_selection=FontSelection(preference, worn.append), restarts=restarts)
        _open(overlay, "Personalization")
        _press(overlay, Event.DOWN, Event.DOWN, Event.DOWN, Event.SELECT, Event.CANCEL)
        assert (preference.stored, worn[-1], restarts.places) == (PLUS_JAKARTA_SANS, PLUS_JAKARTA_SANS, [])

    PERSONALIZATION = 1

    def _changed_corners(self, mock_gamepad, restarts):
        overlay = self._overlay(mock_gamepad, restarts=restarts)
        _open(overlay, "Personalization")
        _press(overlay, Event.DOWN, Event.LEFT)
        return overlay

    def _corners_place(self):
        return SettingsPlace(self.PERSONALIZATION, self.CORNERS)

    def test_picking_a_theme_restarts_back_to_its_row(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._overlay(mock_gamepad, restarts=restarts)
        _open(overlay, "Personalization")
        _press(overlay, Event.UP, Event.SELECT)
        assert restarts.places == [SettingsPlace(self.PERSONALIZATION, 0)]

    def test_the_corners_restart_once_the_slider_rests(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        assert (restarts.places, overlay._look_settles.isActive()) == ([], True)
        overlay._look_settles.timeout.emit()
        assert restarts.places == [self._corners_place()]

    def test_leaving_the_section_before_the_slider_rests_restarts_at_once(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        _press(overlay, Event.CANCEL)
        assert restarts.places == [self._corners_place()]
        assert not overlay._look_settles.isActive()

    def test_moving_to_another_tab_before_the_slider_rests_restarts_back_to_the_corners(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        _press(overlay, Event.SECTION_NEXT)
        assert restarts.places == []
        _press(overlay, Event.SECTION_NEXT)
        assert restarts.places == [self._corners_place()]

    def test_picking_a_theme_after_moving_the_slider_restarts_once(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        _press(overlay, Event.UP, Event.UP, Event.UP, Event.SELECT, Event.CANCEL)
        assert len(restarts.places) == 1

    def test_leaving_it_untouched_restarts_nothing(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._overlay(mock_gamepad, restarts=restarts)
        _open(overlay, "Personalization")
        _press(overlay, Event.CANCEL, Event.CANCEL)
        assert restarts.places == []

    def test_coming_back_to_the_worn_corners_restarts_nothing(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        _press(overlay, Event.RIGHT, Event.CANCEL)
        assert restarts.places == []

    def test_closing_from_inside_before_the_slider_rests_restarts(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._changed_corners(mock_gamepad, restarts)
        overlay._on_outside_click()
        assert restarts.places == [self._corners_place()]

    def test_other_sections_never_restart(self, mock_gamepad):
        restarts = RestartsBackTo()
        overlay = self._overlay(mock_gamepad, restarts=restarts)
        _press(overlay, Event.SELECT, Event.CANCEL, Event.CANCEL)
        assert restarts.places == []


class TestComingBackAfterARestart:
    def _overlay(self, mock_gamepad, place):
        return _overlay(mock_gamepad, FakeDisplays(), autostart=FakeAutostart(),
                        theme_selection=FakeThemeSelection(),
                        accent_selection=FakeAccentSelection(),
                        roundness_selection=FakeRoundnessSelection(), return_to=place)

    def test_opens_on_the_row_kept_before_the_restart(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad, SettingsPlace(1, TestAppearance.CORNERS))
        assert (overlay._tab_cursor.index, overlay._in_section, overlay._row_cursor.index) == (
            1, True, TestAppearance.CORNERS)

    def test_a_row_no_longer_offered_leaves_the_cursor_on_the_tab(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad, SettingsPlace(1, 99))
        assert (overlay._tab_cursor.index, overlay._in_section) == (1, False)

    def test_a_section_no_longer_offered_opens_as_usual(self, mock_gamepad):
        overlay = self._overlay(mock_gamepad, SettingsPlace(99, 0))
        assert (overlay._tab_cursor.index, overlay._in_section) == (0, False)


class TestAccentColour:
    def test_is_left_out_without_an_accent_to_choose(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        assert "Accent colour" not in _labels(overlay)

    def test_shows_that_the_system_accent_is_followed(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           accent_selection=FakeAccentSelection())
        assert {"Accent colour", "System"} <= set(_labels(overlay))

    def test_shows_that_a_palette_colour_is_worn(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           accent_selection=FakeAccentSelection("#dc2626"))
        assert "From the palette" in _labels(overlay)

    def test_shows_that_the_default_is_worn(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           accent_selection=FakeAccentSelection(DEFAULT_ACCENT))
        assert "Default" in _labels(overlay)

    def _picker_over(self, mock_gamepad, selection):
        overlay = _overlay(mock_gamepad, FakeDisplays(), accent_selection=selection)
        closed = []
        overlay.closed.connect(lambda: closed.append(True))
        _open(overlay, "Personalization")
        _press(overlay, Event.SELECT)
        return overlay, closed

    def test_selecting_it_opens_the_picker_over_the_configuration(self, mock_gamepad):
        overlay, closed = self._picker_over(mock_gamepad, FakeAccentSelection())
        assert closed == []
        assert mock_gamepad.top_handler() != overlay._handle_pad

    def test_the_picker_offers_the_system_and_the_default_before_the_palette(self, mock_gamepad):
        overlay, _closed = self._picker_over(mock_gamepad, FakeAccentSelection())
        picker = overlay._above
        assert [extra.value for extra in picker._extras] == [SYSTEM_ACCENT, DEFAULT_ACCENT]
        assert picker.palette == FakeAccentSelection.palette

    def test_picking_chooses_and_shows_the_new_colour_in_the_configuration(self, mock_gamepad):
        selection = FakeAccentSelection()
        overlay, closed = self._picker_over(mock_gamepad, selection)
        mock_gamepad.top_handler()(Event.RIGHT)
        mock_gamepad.top_handler()(Event.SELECT)
        assert (selection.choices, closed) == ([DEFAULT_ACCENT], [])
        assert mock_gamepad.top_handler() == overlay._handle_pad
        assert "Default" in _labels(overlay)

    def test_backing_out_of_the_picker_returns_to_the_configuration(self, mock_gamepad):
        selection = FakeAccentSelection()
        overlay, closed = self._picker_over(mock_gamepad, selection)
        mock_gamepad.top_handler()(Event.CANCEL)
        assert (selection.choices, closed) == ([], [])
        assert mock_gamepad.top_handler() == overlay._handle_pad


LIBRARY = (LibrarySound("Drops.mp3", "Drops", "Rain Maker",
                        License("Free License", "https://example.org/free"),
                        "https://example.org/drops"),)


class TestBackgroundSound:
    @pytest.fixture
    def home(self, tmp_path, monkeypatch):
        (tmp_path / "Music").mkdir()
        (tmp_path / "rain.ogg").write_bytes(b"")
        monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
        return tmp_path

    def _on_the_sound(self, mock_gamepad):
        from test_background_sound import FakePreference
        selection = BackgroundSoundSelection(FakePreference(), lambda file: f"/lib/{file}",
                                             lambda _path: True, LIBRARY)
        overlay = _overlay(mock_gamepad, FakeDisplays(), background_sound=selection)
        shown = []
        overlay.hints_changed.connect(shown.append)
        _open(overlay, "Sound")
        return overlay, selection, shown

    def _marked(self, overlay):
        return [index for index, row in enumerate(overlay._section.content)
                if row.adjust is None and not row.frame.findChildren(QLabel)[0].pixmap().isNull()]

    def _slider(self, overlay):
        from PyQt6.QtWidgets import QSlider
        return overlay.findChild(QSlider)

    def test_sits_under_the_audio_output_in_the_sound_tab(self, mock_gamepad):
        from test_background_sound import FakePreference
        sound = BackgroundSoundSelection(FakePreference(), lambda file: file, lambda _path: True)
        overlay = _overlay(mock_gamepad, FakeDisplays(), FakeOutputPicker([SPEAKERS, HDMI]),
                           theme_selection=FakeThemeSelection(), background_sound=sound)
        _open(overlay, "Sound")
        labels = _labels(overlay._section.page)
        assert labels.index("Audio output") < labels.index("HDMI Audio") < labels.index("Background sound")
        assert _tab_titles(overlay) == ["Screen", "Sound", "Personalization"]

    def test_keeps_the_sound_tab_without_audio_outputs(self, mock_gamepad):
        from test_background_sound import FakePreference
        sound = BackgroundSoundSelection(FakePreference(), lambda file: file, lambda _path: True)
        overlay = _overlay(mock_gamepad, FakeDisplays(), background_sound=sound)
        assert _tab_titles(overlay) == ["Screen", "Sound"]
        assert "Audio output" not in _labels(overlay)

    def test_offers_silence_the_library_an_own_sound_and_the_volume(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_sound(mock_gamepad)
        assert {"Background sound", "No background sound", "Drops – Rain Maker", "Own sound…",
                "50%"} <= set(_labels(overlay))
        assert self._marked(overlay) == [0]
        assert self._slider(overlay).value() == 50

    def test_a_library_sound_plays_at_once_and_the_overlay_stays(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_sound(mock_gamepad)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert selection.heard().path == f"/lib/{LIBRARY[0].file}"
        assert self._marked(overlay) == [1]
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_only_the_library_sounds_have_credits(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_sound(mock_gamepad)
        assert [len(row.sides) for row in overlay._section.content] == [0, *[1] * len(LIBRARY), 0, 0]

    def test_the_button_beside_a_library_sound_shows_its_credits(self, mock_gamepad):
        overlay, selection, shown = self._on_the_sound(mock_gamepad)
        _press(overlay, Event.DOWN, Event.RIGHT, Event.SELECT)
        assert {"Drops", "Rain Maker", "Free License", "https://example.org/free",
                "https://example.org/drops"} <= set(_labels(overlay._above))
        assert shown[-1] == hints.SOUND_CREDITS
        assert selection.heard().path is None

    @pytest.mark.parametrize("event", [Event.SELECT, Event.CANCEL])
    def test_closing_the_credits_returns_to_the_configuration(self, mock_gamepad, event):
        overlay, _selection, shown = self._on_the_sound(mock_gamepad)
        _press(overlay, Event.DOWN, Event.RIGHT, Event.SELECT)
        mock_gamepad.top_handler()(event)
        assert mock_gamepad.top_handler() == overlay._handle_pad
        assert shown[-1] == hints.CONFIGURATION_WITH_BUTTONS

    def test_left_and_right_step_the_volume(self, mock_gamepad):
        overlay, selection, shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 2), Event.LEFT, Event.LEFT, Event.RIGHT)
        assert selection.volume() == 45
        assert "45%" in _labels(overlay)
        assert self._slider(overlay).value() == 45
        assert shown[-1] == hints.CONFIGURATION_SLIDER

    def test_the_volume_stops_at_full(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 2), *[Event.RIGHT] * 16)
        assert selection.volume() == 100

    def test_dragging_the_slider_sets_the_volume(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_sound(mock_gamepad)
        self._slider(overlay).setValue(80)
        assert selection.volume() == 80
        assert "80%" in _labels(overlay)

    def test_own_sound_opens_a_picker_of_sounds(self, mock_gamepad, home):
        overlay, _selection, shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 1), Event.SELECT)
        picker = overlay._above
        assert picker.folder == home
        assert [row.path.name for row in picker._rows] == [home.parent.name, "Music", "rain.ogg"]
        assert shown[-1] == hints.FILE_PICKER

    def test_a_picked_sound_plays_and_is_named(self, mock_gamepad, home):
        overlay, selection, shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 1), Event.SELECT)
        mock_gamepad.top_handler()(Event.DOWN)
        mock_gamepad.top_handler()(Event.SELECT)
        assert selection.heard().path == str(home / "rain.ogg")
        assert "Own sound: rain.ogg" in _labels(overlay)
        assert self._marked(overlay) == [len(LIBRARY) + 1]
        assert shown[-1] == hints.CONFIGURATION

    def test_closing_the_picker_ends_the_audition(self, mock_gamepad, home):
        overlay, selection, _shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 1), Event.SELECT)
        selection.audition(str(home / "rain.ogg"))
        mock_gamepad.top_handler()(Event.CANCEL)
        assert selection.heard().path is None
        assert self._marked(overlay) == [0]

    def test_cancelling_the_picker_ends_the_audition(self, mock_gamepad, home):
        overlay, selection, _shown = self._on_the_sound(mock_gamepad)
        _press(overlay, *[Event.DOWN] * (len(LIBRARY) + 1), Event.SELECT)
        selection.audition(str(home / "rain.ogg"))
        overlay.cancel()
        assert selection.heard().path is None


class TestRoundedCorners:
    def _on_the_slider(self, mock_gamepad, selection):
        overlay = _overlay(mock_gamepad, FakeDisplays(), roundness_selection=selection)
        shown = []
        overlay.hints_changed.connect(shown.append)
        _open(overlay, "Personalization")
        return overlay, shown

    def _slider(self, overlay):
        from PyQt6.QtWidgets import QSlider
        return overlay.findChild(QSlider)

    def test_is_left_out_without_corners_to_choose(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays())
        assert "Rounded corners" not in _labels(overlay)

    def test_shows_the_worn_level(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(),
                           roundness_selection=FakeRoundnessSelection(Roundness.MEDIUM))
        assert {"Rounded corners", "Medium"} <= set(_labels(overlay))
        assert self._slider(overlay).value() == Roundness.MEDIUM

    def test_left_and_right_step_through_the_levels(self, mock_gamepad):
        selection = FakeRoundnessSelection()
        overlay, _shown = self._on_the_slider(mock_gamepad, selection)
        _press(overlay, Event.LEFT, Event.LEFT, Event.RIGHT)
        assert selection.chosen() is Roundness.MEDIUM
        assert "Medium" in _labels(overlay)
        assert self._slider(overlay).value() == Roundness.MEDIUM

    def test_stepping_stops_at_square_corners(self, mock_gamepad):
        selection = FakeRoundnessSelection(Roundness.MINIMAL)
        overlay, _shown = self._on_the_slider(mock_gamepad, selection)
        _press(overlay, Event.LEFT, Event.LEFT)
        assert selection.chosen() is Roundness.OFF

    def test_left_and_right_leave_the_other_rows_alone(self, mock_gamepad):
        selection = FakeRoundnessSelection()
        overlay = _overlay(mock_gamepad, FakeDisplays(), roundness_selection=selection)
        _press(overlay, Event.LEFT)
        assert selection.chosen() is Roundness.MAXIMAL

    def test_dragging_the_slider_chooses_the_level(self, mock_gamepad):
        selection = FakeRoundnessSelection()
        overlay = _overlay(mock_gamepad, FakeDisplays(), roundness_selection=selection)
        self._slider(overlay).setValue(Roundness.OFF)
        assert selection.chosen() is Roundness.OFF
        assert "Off" in _labels(overlay)

    def test_the_hint_bar_offers_adjusting_on_the_slider(self, mock_gamepad):
        _overlay_, shown = self._on_the_slider(mock_gamepad, FakeRoundnessSelection())
        assert shown == [hints.CONFIGURATION_SLIDER]

    def test_going_back_offers_the_tabs_again(self, mock_gamepad):
        overlay, shown = self._on_the_slider(mock_gamepad, FakeRoundnessSelection())
        _press(overlay, Event.CANCEL)
        assert shown == [hints.CONFIGURATION_SLIDER, hints.CONFIGURATION_SECTIONS]


class FakeWallpaperPreference:
    def __init__(self, own_picture=None):
        self._source = WallpaperSource.OWN if own_picture else WallpaperSource.SYSTEM
        self._own_picture = own_picture
        self._own_video = None
        self._animation = Animation.DRIFTING_LIGHTS
        self._palettes = {}
        self._palette_folders = {}
        self._tunings = {}

    def source(self):
        return self._source

    def set_source(self, source):
        self._source = source

    def own_picture(self):
        return self._own_picture

    def set_own_picture(self, path):
        self._own_picture = path

    def own_video(self):
        return self._own_video

    def set_own_video(self, path):
        self._own_video = path

    def animation(self):
        return self._animation

    def set_animation(self, animation):
        self._animation = animation

    def animation_palette(self, animation):
        return self._palettes.get(animation)

    def set_animation_palette(self, animation, palette):
        self._palettes[animation] = palette

    def palette_folder(self, animation):
        return self._palette_folders.get(animation)

    def set_palette_folder(self, animation, folder):
        self._palette_folders[animation] = folder

    def animation_tuning(self, animation):
        return self._tunings.get(animation, Tuning())

    def set_animation_tuning(self, animation, tuning):
        self._tunings[animation] = tuning


class FakeSystemWallpaper:
    def current(self):
        return Wallpaper("/usr/share/backgrounds/default.jpg")


TO_THE_DRIFTING_LIGHTS = [Event.DOWN] * 3


class TestWallpaper:
    @pytest.fixture
    def home(self, tmp_path, monkeypatch):
        (tmp_path / "Pictures").mkdir()
        (tmp_path / "Pictures" / "lake.png").write_bytes(b"")
        (tmp_path / "beach.jpg").write_bytes(b"")
        monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
        return tmp_path

    def _on_the_wallpaper(self, mock_gamepad, own_picture=None, pixels_of=lambda _path: []):
        selection = WallpaperSelection(FakeWallpaperPreference(own_picture), FakeSystemWallpaper(),
                                       lambda _path: True, pixels_of)
        overlay = _overlay(mock_gamepad, FakeDisplays(), wallpaper_selection=selection)
        shown = []
        overlay.hints_changed.connect(shown.append)
        _open(overlay, "Personalization")
        return overlay, selection, shown

    def _marked(self, overlay):
        return [not row.frame.findChildren(QLabel)[0].pixmap().isNull()
                for row in overlay._section.content]

    def test_offers_the_system_wallpaper_an_own_picture_and_an_own_video(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        assert {"Wallpaper", "System wallpaper", "Own picture…", "Own video…"} <= set(_labels(overlay))
        assert self._marked(overlay) == [True, False, False, False, False, False]

    def test_comes_first_above_the_theme(self, mock_gamepad):
        selection = WallpaperSelection(FakeWallpaperPreference(), FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection(),
                           wallpaper_selection=selection)
        labels = _labels(overlay)
        assert labels.index("Wallpaper") < labels.index("Theme")

    def test_the_appearance_opens_on_the_worn_wallpaper(self, mock_gamepad):
        preference = FakeWallpaperPreference()
        preference.set_source(WallpaperSource.ANIMATED)
        selection = WallpaperSelection(preference, FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection(),
                           wallpaper_selection=selection)
        _open(overlay, "Personalization")
        assert overlay._row.frame.findChildren(QLabel)[-1].text() == "Animation: drifting lights"

    def test_own_picture_opens_the_picker_at_home(self, mock_gamepad, home):
        overlay, _selection, shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert overlay._above.folder == home
        assert mock_gamepad.top_handler() == overlay._above._handle_pad
        assert shown[-1] == hints.FILE_PICKER

    def test_a_picked_picture_is_worn_and_named(self, mock_gamepad, home):
        overlay, selection, shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.DOWN, Event.SELECT)
        mock_gamepad.top_handler()(Event.DOWN)
        mock_gamepad.top_handler()(Event.SELECT)
        assert selection.current() == Wallpaper(str(home / "beach.jpg"))
        assert "Own picture: beach.jpg" in _labels(overlay)
        assert self._marked(overlay) == [False, True, False, False, False, False]
        assert mock_gamepad.top_handler() == overlay._handle_pad
        assert shown[-1] == hints.CONFIGURATION

    def test_the_picker_starts_where_the_last_picture_was_found(self, mock_gamepad, home):
        overlay, _selection, _shown = self._on_the_wallpaper(
            mock_gamepad, str(home / "Pictures" / "lake.png"))
        _press(overlay, Event.SELECT)
        assert overlay._above.folder == home / "Pictures"

    def test_a_vanished_folder_starts_the_picker_at_home(self, mock_gamepad, home):
        overlay, _selection, _shown = self._on_the_wallpaper(
            mock_gamepad, str(home / "gone" / "lake.png"))
        _press(overlay, Event.SELECT)
        assert overlay._above.folder == home

    def test_closing_the_picker_keeps_the_wallpaper(self, mock_gamepad, home):
        overlay, selection, shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.DOWN, Event.SELECT)
        mock_gamepad.top_handler()(Event.CANCEL)
        assert selection.current() == FakeSystemWallpaper().current()
        assert self._marked(overlay) == [True, False, False, False, False, False]
        assert shown[-1] == hints.CONFIGURATION

    def test_a_picked_video_is_worn_and_named(self, mock_gamepad, home):
        (home / "city.mp4").write_bytes(b"")
        overlay, selection, shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.DOWN, Event.DOWN, Event.SELECT)
        assert shown[-1] == hints.FILE_PICKER
        mock_gamepad.top_handler()(Event.DOWN)
        mock_gamepad.top_handler()(Event.SELECT)
        assert selection.current() == VideoWallpaper(str(home / "city.mp4"),
                                                     FakeSystemWallpaper().current())
        assert "Own video: city.mp4" in _labels(overlay)
        assert self._marked(overlay) == [False, False, True, False, False, False]

    def test_the_system_wallpaper_comes_back_and_stays_open(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_wallpaper(mock_gamepad, "/home/user/lake.png")
        _press(overlay, Event.UP, Event.SELECT)
        assert selection.current() == FakeSystemWallpaper().current()
        assert self._marked(overlay) == [True, False, False, False, False, False]
        assert "Own picture: lake.png" in _labels(overlay)
        assert overlay._handle_pad in mock_gamepad._stack

    def test_the_animation_is_worn_at_once_and_stays_open(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.SELECT)
        assert isinstance(selection.current(), AnimatedWallpaper)
        assert "Animation: drifting lights" in _labels(overlay)
        assert self._marked(overlay) == [False, False, False, True, False, False]
        assert overlay._handle_pad in mock_gamepad._stack

    def test_the_light_waves_take_over_from_the_drifting_lights(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.SELECT, Event.DOWN, Event.SELECT)
        assert selection.current().animation is Animation.LIGHT_WAVES
        assert self._marked(overlay) == [False, False, False, False, True, False]

    def test_the_nebula_is_the_last_animation(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.DOWN, Event.DOWN, Event.SELECT)
        assert selection.current().animation is Animation.NEBULA
        assert self._marked(overlay) == [False, False, False, False, False, True]

    def _on_the_light_waves_colours(self, mock_gamepad, pixels_of=lambda _path: []):
        overlay, selection, shown = self._on_the_wallpaper(mock_gamepad, pixels_of=pixels_of)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.DOWN, Event.ACTIONS)
        return overlay, overlay._above, selection, shown

    def test_only_the_animations_have_options(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        assert [row.options is not None for row in overlay._section.content] == [
            False, False, False, True, True, True]

    def test_an_animation_hints_at_its_options(self, mock_gamepad):
        overlay, _selection, shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS)
        assert shown[-1] == hints.CONFIGURATION_WITH_OPTIONS
        assert Button.Y in [action.button for action in shown[-1].actions]

    def test_y_elsewhere_still_goes_back(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.ACTIONS)
        assert overlay._above is None
        assert not overlay._in_section

    def test_y_opens_the_colours_of_the_animation(self, mock_gamepad):
        from infrastructure.common.qt.overlays.animation_settings import AnimationSettings
        _overlay, colors, _selection, shown = self._on_the_light_waves_colours(mock_gamepad)
        assert isinstance(colors, AnimationSettings)
        assert mock_gamepad.top_handler() == colors._handle_pad
        assert shown[-1] == hints.ANIMATION_SETTINGS
        assert [field.label for field in colors.fields] == [
            "Background", "Light 1", "Light 2", "Light 3", "Light 4", "Light 5"]

    def test_right_steps_onto_the_options_and_a_opens_them(self, mock_gamepad):
        from infrastructure.common.qt.overlays.animation_settings import AnimationSettings
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.RIGHT, Event.SELECT)
        assert isinstance(overlay._above, AnimationSettings)

    def test_left_steps_back_from_the_options_to_the_animation(self, mock_gamepad):
        overlay, selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.RIGHT, Event.LEFT, Event.SELECT)
        assert overlay._above is None
        assert isinstance(selection.current(), AnimatedWallpaper)

    def test_the_options_stay_chosen_from_one_animation_to_the_next(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.RIGHT, Event.DOWN)
        assert (overlay._side > 0)

    def test_a_row_without_options_takes_the_choice_back(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, *TO_THE_DRIFTING_LIGHTS, Event.RIGHT, Event.UP)
        assert not (overlay._side > 0)

    def test_right_where_there_are_no_options_stays_put(self, mock_gamepad):
        overlay, _selection, _shown = self._on_the_wallpaper(mock_gamepad)
        _press(overlay, Event.RIGHT)
        assert overlay._in_section and not (overlay._side > 0)

    def test_a_colour_picked_from_the_palette_recolours_the_animation(self, mock_gamepad):
        overlay, colors, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(colors, Event.DOWN, Event.SELECT)
        mock_gamepad.top_handler()(Event.SELECT)
        assert selection.colors_of(Animation.LIGHT_WAVES).lights[0] == from_hex(TILE_COLORS[0])
        assert selection.colors_of(Animation.DRIFTING_LIGHTS) == NIGHT_SKY
        assert mock_gamepad.top_handler() == colors._handle_pad

    def test_the_colours_of_a_picture_are_taken(self, mock_gamepad, home):
        sea = [(10, 60, 140)] * 30 + [(200, 220, 240)] * 10
        overlay, colors, selection, shown = self._on_the_light_waves_colours(
            mock_gamepad, pixels_of=lambda path: sea if path.endswith("beach.jpg") else [])
        _press(colors, Event.UP, Event.RIGHT, Event.SELECT)
        assert colors._above.folder == home
        assert shown[-1] == hints.FILE_PICKER
        mock_gamepad.top_handler()(Event.DOWN)
        mock_gamepad.top_handler()(Event.SELECT)
        assert selection.colors_of(Animation.LIGHT_WAVES) == palette_of(sea)
        assert colors.fields[0].label == "Background"
        assert mock_gamepad.top_handler() == colors._handle_pad
        assert shown[-1] == hints.ANIMATION_SETTINGS

    def test_the_system_wallpaper_gives_its_colours_back(self, mock_gamepad):
        overlay, colors, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        selection.recolor(Animation.LIGHT_WAVES, 0, (200, 0, 0))
        _press(colors, Event.UP, Event.SELECT)
        assert selection.colors_of(Animation.LIGHT_WAVES) == NIGHT_SKY

    TO_THE_SPEED = [Event.DOWN] * 6

    def test_offers_a_few_sliders_speed_first(self, mock_gamepad):
        _overlay, settings, _selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        assert [slider.label for slider in settings.sliders] == [
            "Speed", "Wave height", "Glow", "Sparkles"]
        assert [slider.level for slider in settings.sliders] == [100] * 4

    def test_right_on_a_slider_speeds_the_animation_up(self, mock_gamepad):
        _overlay, settings, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(settings, *self.TO_THE_SPEED, Event.RIGHT, Event.RIGHT)
        assert selection.tuning_of(Animation.LIGHT_WAVES).level(Setting.SPEED) == 150
        assert settings.sliders[0].level == 150
        assert selection.tuning_of(Animation.DRIFTING_LIGHTS) == Tuning()

    def test_left_on_a_lower_slider_slows_what_it_sets(self, mock_gamepad):
        _overlay, settings, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(settings, *self.TO_THE_SPEED, Event.DOWN, Event.DOWN, Event.DOWN, Event.LEFT)
        assert selection.tuning_of(Animation.LIGHT_WAVES).level(Setting.SPARKLES) == 75

    def test_a_slider_stops_at_its_end(self, mock_gamepad):
        _overlay, settings, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(settings, *self.TO_THE_SPEED, *[Event.LEFT] * 10)
        assert selection.tuning_of(Animation.LIGHT_WAVES).level(Setting.SPEED) == 25

    def test_a_on_a_slider_opens_nothing(self, mock_gamepad):
        _overlay, settings, _selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(settings, *self.TO_THE_SPEED, Event.SELECT)
        assert settings._above is None

    def test_a_slider_hints_at_adjusting_and_the_colours_at_picking(self, mock_gamepad):
        _overlay, settings, _selection, shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(settings, *self.TO_THE_SPEED)
        assert shown[-1] == hints.ANIMATION_SLIDER
        _press(settings, Event.UP)
        assert shown[-1] == hints.ANIMATION_SETTINGS

    def test_dragging_a_slider_tunes_to_the_nearest_step(self, mock_gamepad):
        _overlay, settings, selection, _shown = self._on_the_light_waves_colours(mock_gamepad)
        settings.sliders[2]._slider.setValue(160)
        assert selection.tuning_of(Animation.LIGHT_WAVES).level(Setting.GLOW) == 150
        assert settings.sliders[2].level == 150

    def test_closing_the_colours_goes_back_to_the_wallpaper(self, mock_gamepad):
        overlay, colors, _selection, shown = self._on_the_light_waves_colours(mock_gamepad)
        _press(colors, Event.CANCEL)
        assert mock_gamepad.top_handler() == overlay._handle_pad
        assert shown[-1] == hints.CONFIGURATION_WITH_OPTIONS

    def test_back_at_the_top_shows_the_title_of_the_panel(self, mock_gamepad):
        selection = WallpaperSelection(FakeWallpaperPreference(), FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection(),
                           accent_selection=FakeAccentSelection(),
                           roundness_selection=FakeRoundnessSelection(),
                           wallpaper_selection=selection)
        overlay.show()
        _open(overlay, "Personalization")
        scrollbar = overlay._section.page.verticalScrollBar()
        _press(overlay, *[Event.DOWN] * len(overlay._section.content))
        assert scrollbar.value() > 0
        _press(overlay, *[Event.UP] * len(overlay._section.content))
        assert scrollbar.value() == 0

    def test_the_right_stick_scrolls_and_the_cursor_follows(self, mock_gamepad):
        selection = WallpaperSelection(FakeWallpaperPreference(), FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        overlay = _overlay(mock_gamepad, FakeDisplays(), theme_selection=FakeThemeSelection(),
                           accent_selection=FakeAccentSelection(),
                           roundness_selection=FakeRoundnessSelection(),
                           wallpaper_selection=selection)
        overlay.show()
        _open(overlay, "Personalization")
        scrollbar = overlay._section.page.verticalScrollBar()
        _press(overlay, *[Event.SCROLL_DOWN] * 10)
        assert scrollbar.value() == scrollbar.maximum() > 0
        assert overlay._row_cursor.index > 0
        _press(overlay, *[Event.SCROLL_UP] * 10)
        assert scrollbar.value() == 0

    def test_never_asks_to_restart(self, mock_gamepad):
        restarts = RestartsBackTo()
        selection = WallpaperSelection(FakeWallpaperPreference("/a/b.png"), FakeSystemWallpaper(),
                                       lambda _path: True, lambda _path: [])
        overlay = _overlay(mock_gamepad, FakeDisplays(), wallpaper_selection=selection, restarts=restarts)
        _open(overlay, "Personalization")
        _press(overlay, Event.UP, Event.SELECT, Event.CANCEL, Event.CANCEL)
        assert restarts.places == []


class TestHovering:
    def _rows(self, overlay, section=0):
        return overlay._sections[section].content

    def test_moves_the_selection_into_the_section(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        enter(self._rows(overlay)[2].frame)
        assert (overlay._in_section, overlay._row_cursor.index) == (True, 2)
        assert overlay.hints is hints.CONFIGURATION

    def test_does_not_choose_anything(self, mock_gamepad):
        displays = FakeDisplays(MONITORS)
        overlay = _overlay(mock_gamepad, displays)
        enter(self._rows(overlay)[2].frame)
        assert displays.choices == []

    def test_sounds_once_per_row(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        overlay._feedback.reset_mock()
        enter(self._rows(overlay)[1].frame)
        enter(self._rows(overlay)[1].frame)
        overlay._feedback.play.assert_called_once()

    def test_the_pad_carries_on_from_the_hovered_row(self, mock_gamepad):
        displays = FakeDisplays(MONITORS)
        overlay = _overlay(mock_gamepad, displays)
        enter(self._rows(overlay)[1].frame)
        _press(overlay, Event.DOWN, Event.SELECT)
        assert displays.choices == ["HDMI-A-1"]

    def test_skips_a_screen_that_is_not_connected(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays([*MONITORS, ABSENT]))
        enter(self._rows(overlay)[3].frame)
        assert overlay._in_section is False

    def test_lands_on_the_side_button_under_the_pointer(self, mock_gamepad):
        overlay, *_ = TestLibrariesSection()._overlay(mock_gamepad)
        section = _tab_titles(overlay).index("Libraries")
        overlay._sections[section].tab.frame.mousePressEvent(None)
        enter(self._rows(overlay, section)[1].side_buttons[0])
        assert (overlay._row_cursor.index, overlay._side) == (1, 1)

    def test_leaves_the_list_where_it_is_scrolled(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        overlay._scroll_to = MagicMock()
        enter(self._rows(overlay)[2].frame)
        overlay._scroll_to.assert_not_called()

    def test_a_pointer_parked_since_the_last_pad_press_changes_nothing(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS))
        _press(overlay, Event.SELECT)
        enter(self._rows(overlay)[2].frame, at=QCursor.pos())
        assert overlay._row_cursor.index == 0

    def test_a_tab_under_the_pointer_lights_up_without_switching(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), autostart=FakeAutostart())
        overlay.resize(1300, 800)
        tab = overlay._sections[1].tab.frame

        def background():
            return overlay.grab().toImage().pixelColor(tab.mapTo(overlay, tab.rect().center()))

        resting = background()
        enter(tab)
        tab.setAttribute(Qt.WidgetAttribute.WA_UnderMouse)
        assert tab.testAttribute(Qt.WidgetAttribute.WA_Hover)
        assert background() != resting
        assert overlay._tab_cursor.index == 0

    def test_another_tab_sounds_and_the_current_one_stays_silent(self, mock_gamepad):
        overlay = _overlay(mock_gamepad, FakeDisplays(MONITORS), autostart=FakeAutostart())
        overlay._feedback.reset_mock()
        enter(overlay._sections[0].tab.frame)
        overlay._feedback.play.assert_not_called()
        enter(overlay._sections[1].tab.frame)
        overlay._feedback.play.assert_called_once_with(Cue.CURSOR)

    def test_reaches_the_colours_of_an_animation(self, mock_gamepad):
        _overlay, colors, *_ = TestWallpaper()._on_the_light_waves_colours(mock_gamepad)
        colors._feedback.reset_mock()
        enter(colors.fields[3])
        assert colors._cursor.index == 3
        colors._feedback.play.assert_called_once()

    def test_a_parked_pointer_leaves_the_colours_of_an_animation_alone(self, mock_gamepad):
        _overlay, colors, *_ = TestWallpaper()._on_the_light_waves_colours(mock_gamepad)
        _press(colors, Event.DOWN)
        enter(colors.fields[3], at=QCursor.pos())
        assert colors._cursor.index != 3
