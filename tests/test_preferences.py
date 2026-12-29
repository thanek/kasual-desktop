"""Tests for the JSON-backed scalar preferences."""

import json
import sys

import pytest

from domain.input.recall_buttons import RecallButton
from domain.input.vocabulary import GlobalTrigger, OwnTrigger, Trigger
from domain.system.clock_display import ClockOption
from domain.system.actions import SLEEP, RESTART, SHUTDOWN
from domain.audio.output import AudioOutput
from infrastructure.common.catalog.preferences import (
    DesktopAccentPreference, DesktopBackgroundHintMemory, DesktopBackgroundSoundPreference,
    DesktopBorrowedOutputMemory,
    DesktopClockPreference, DesktopDisplayPreference, DesktopFontPreference, DesktopLibraryPreference,
    DesktopLibraryShortcutPreference,
    DesktopOutputPreference, DesktopPowerPreference,
    DesktopRecallShortcutPreference, DesktopRoundnessPreference,
    DesktopThemePreference, DesktopWallpaperPreference,
)
from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.accent import DEFAULT_ACCENT, SYSTEM_ACCENT
from domain.appearance.font import OUTFIT, PLUS_JAKARTA_SANS
from domain.appearance.roundness import Roundness
from domain.appearance.theme import GLASS, SIMPLE
from domain.appearance.palette import NIGHT_SKY
from domain.appearance.wallpaper import Animation, WallpaperSource
from domain.audio.background_sound import DEFAULT_VOLUME, THE_LONG_PAUSE, PlaybackPoint, SoundSource
from domain.menu.palette import TILE_COLORS


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    """Point the preferences store at a temp config root."""
    monkeypatch.setattr(
        "infrastructure.common.catalog.preferences.config_root", lambda: tmp_path)
    return tmp_path


class TestWriting:
    def test_an_interrupted_write_keeps_the_earlier_preferences(self, cfg, monkeypatch):
        DesktopPowerPreference().set_default(RESTART)

        def power_cut(*_args):
            raise OSError("interrupted")
        monkeypatch.setattr("infrastructure.common.catalog.preferences.os.replace", power_cut)
        DesktopPowerPreference().set_default(SHUTDOWN)
        assert DesktopPowerPreference().default() == RESTART

    @pytest.mark.skipif(sys.platform == "win32", reason="symlinks need a privilege on Windows")
    def test_a_symlinked_file_stays_a_symlink(self, cfg):
        real = cfg / "dotfiles.json"
        real.write_text("{}")
        (cfg / "preferences.json").symlink_to(real)
        DesktopPowerPreference().set_default(RESTART)
        assert (cfg / "preferences.json").is_symlink()
        assert json.loads(real.read_text()) == {"power_default": RESTART}


class TestDefault:
    def test_falls_back_to_sleep_when_unset(self, cfg):
        assert DesktopPowerPreference().default() == SLEEP

    def test_reads_persisted_value(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"power_default": RESTART}))
        assert DesktopPowerPreference().default() == RESTART

    def test_ignores_non_power_value(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"power_default": "volume"}))
        assert DesktopPowerPreference().default() == SLEEP

    def test_falls_back_on_corrupt_file(self, cfg):
        (cfg / "preferences.json").write_text("{not json")
        assert DesktopPowerPreference().default() == SLEEP


class TestSetDefault:
    def test_persists_and_reads_back(self, cfg):
        DesktopPowerPreference().set_default(SHUTDOWN)
        assert DesktopPowerPreference().default() == SHUTDOWN
        assert json.loads((cfg / "preferences.json").read_text())["power_default"] == SHUTDOWN

    def test_creates_config_dir_if_missing(self, tmp_path, monkeypatch):
        nested = tmp_path / "a" / "b"
        monkeypatch.setattr(
            "infrastructure.common.catalog.preferences.config_root", lambda: nested)
        DesktopPowerPreference().set_default(RESTART)
        assert (nested / "preferences.json").is_file()

    def test_ignores_invalid_action(self, cfg):
        DesktopPowerPreference().set_default("brightness")
        assert not (cfg / "preferences.json").exists()

    def test_preserves_other_keys(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"other": 1}))
        DesktopPowerPreference().set_default(RESTART)
        data = json.loads((cfg / "preferences.json").read_text())
        assert data == {"other": 1, "power_default": RESTART}


class TestBackgroundHintMemory:
    def test_unshown_until_marked(self, cfg):
        assert DesktopBackgroundHintMemory().was_ever_shown() is False

    def test_the_mark_outlives_the_process(self, cfg):
        DesktopBackgroundHintMemory().mark_shown()
        assert DesktopBackgroundHintMemory().was_ever_shown() is True

    def test_forgetting_leaves_the_other_preferences(self, cfg):
        DesktopPowerPreference().set_default(RESTART)
        DesktopBackgroundHintMemory().mark_shown()
        DesktopBackgroundHintMemory().forget()
        assert DesktopBackgroundHintMemory().was_ever_shown() is False
        assert DesktopPowerPreference().default() == RESTART

    def test_shares_the_file_with_the_power_default(self, cfg):
        DesktopPowerPreference().set_default(RESTART)
        DesktopBackgroundHintMemory().mark_shown()
        data = json.loads((cfg / "preferences.json").read_text())
        assert data == {"power_default": RESTART, "background_hint_shown": True}


class TestDisplayPreference:
    def test_the_system_decides_when_unset(self, cfg):
        assert DesktopDisplayPreference().preferred() is None

    def test_persists_and_reads_back(self, cfg):
        DesktopDisplayPreference().set_preferred("HDMI-A-1")
        assert DesktopDisplayPreference().preferred() == "HDMI-A-1"

    def test_clearing_returns_the_choice_to_the_system(self, cfg):
        DesktopDisplayPreference().set_preferred("HDMI-A-1")
        DesktopDisplayPreference().set_preferred(None)
        assert DesktopDisplayPreference().preferred() is None

    def test_keeps_the_other_preferences(self, cfg):
        DesktopPowerPreference().set_default(SHUTDOWN)
        DesktopDisplayPreference().set_preferred("DP-1")
        assert DesktopPowerPreference().default() == SHUTDOWN

    def test_ignores_a_value_that_names_no_screen(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"display": 3}))
        assert DesktopDisplayPreference().preferred() is None


HDMI = AudioOutput("alsa_card.pci-0000_01_00.1:hdmi-output-0", "HDMI/DisplayPort – SAMSUNG")


class TestOutputPreference:
    def test_the_system_decides_when_unset(self, cfg):
        assert DesktopOutputPreference().preferred() is None

    def test_persists_the_output_with_its_label(self, cfg):
        DesktopOutputPreference().set_preferred(HDMI)
        assert DesktopOutputPreference().preferred() == HDMI

    def test_clearing_returns_the_choice_to_the_system(self, cfg):
        DesktopOutputPreference().set_preferred(HDMI)
        DesktopOutputPreference().set_preferred(None)
        assert DesktopOutputPreference().preferred() is None

    def test_keeps_the_other_preferences(self, cfg):
        DesktopPowerPreference().set_default(RESTART)
        DesktopOutputPreference().set_preferred(HDMI)
        assert DesktopPowerPreference().default() == RESTART


class TestBorrowedOutputMemory:
    def test_nothing_borrowed_until_remembered(self, cfg):
        assert DesktopBorrowedOutputMemory().borrowed_from_system() is None

    def test_the_loan_outlives_the_process(self, cfg):
        DesktopBorrowedOutputMemory().remember_borrowed_from_system("usb:speaker")
        assert DesktopBorrowedOutputMemory().borrowed_from_system() == "usb:speaker"

    def test_forgetting_clears_it(self, cfg):
        DesktopBorrowedOutputMemory().remember_borrowed_from_system("usb:speaker")
        DesktopBorrowedOutputMemory().remember_borrowed_from_system(None)
        assert DesktopBorrowedOutputMemory().borrowed_from_system() is None


class TestThemePreference:
    def test_wears_simple_until_another_is_chosen(self, cfg):
        assert DesktopThemePreference().chosen() == SIMPLE

    def test_remembers_the_chosen_theme(self, cfg):
        DesktopThemePreference().set_chosen(GLASS)
        assert DesktopThemePreference().chosen() == GLASS

    def test_the_theme_once_called_liquid_glass_is_still_worn_as_glass(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"theme": "liquid_glass"}))
        assert DesktopThemePreference().chosen() == GLASS

    def test_an_unknown_theme_falls_back_to_simple(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"theme": "neon"}))
        assert DesktopThemePreference().chosen() == SIMPLE


class TestAccentPreference:
    def test_follows_the_system_until_a_colour_is_chosen(self, cfg):
        assert DesktopAccentPreference().chosen() == SYSTEM_ACCENT

    def test_remembers_the_chosen_colour(self, cfg):
        DesktopAccentPreference().set_chosen(TILE_COLORS[3])
        assert DesktopAccentPreference().chosen() == TILE_COLORS[3]

    def test_remembers_the_default_accent(self, cfg):
        DesktopAccentPreference().set_chosen(DEFAULT_ACCENT)
        assert DesktopAccentPreference().chosen() == DEFAULT_ACCENT

    def test_a_colour_outside_the_palette_falls_back_to_the_system(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"accent": "#123456"}))
        assert DesktopAccentPreference().chosen() == SYSTEM_ACCENT


class TestFontPreference:
    def test_writes_with_plus_jakarta_sans_until_another_is_chosen(self, cfg):
        assert DesktopFontPreference().chosen() == PLUS_JAKARTA_SANS

    def test_remembers_the_chosen_font(self, cfg):
        DesktopFontPreference().set_chosen(OUTFIT)
        assert DesktopFontPreference().chosen() == OUTFIT

    def test_an_unknown_font_falls_back_to_plus_jakarta_sans(self, cfg):
        (cfg / "preferences.json").write_text(json.dumps({"font": "comic_sans"}))
        assert DesktopFontPreference().chosen() == PLUS_JAKARTA_SANS


class TestLibraryPreference:
    def test_keeps_no_order_and_hides_nothing_at_first(self, cfg):
        assert (DesktopLibraryPreference().order(), DesktopLibraryPreference().hidden()) == ([], set())

    def test_remembers_the_order_and_the_hidden_libraries(self, cfg):
        DesktopLibraryPreference().set_order(["Heroic", "Steam"])
        DesktopLibraryPreference().set_hidden({"Steam"})
        assert DesktopLibraryPreference().order() == ["Heroic", "Steam"]
        assert DesktopLibraryPreference().hidden() == {"Steam"}

    def test_ignores_what_is_not_a_list_of_names(self, cfg):
        (cfg / "preferences.json").write_text(
            json.dumps({"library_order": "Steam", "hidden_libraries": [1, "Heroic"]}))
        assert DesktopLibraryPreference().order() == []
        assert DesktopLibraryPreference().hidden() == {"Heroic"}

    def test_shows_the_shelf_labels_until_turned_off(self, cfg):
        assert DesktopLibraryPreference().titles_shown()
        DesktopLibraryPreference().set_titles_shown(False)
        assert not DesktopLibraryPreference().titles_shown()


class TestRecallShortcutPreference:
    def test_is_a_press_of_home_until_chosen(self, cfg):
        assert DesktopRecallShortcutPreference().chosen() is Trigger.HOME_PRESS

    def test_is_remembered(self, cfg):
        DesktopRecallShortcutPreference().set_chosen(Trigger.SELECT_START_HOLD)
        assert DesktopRecallShortcutPreference().chosen() is Trigger.SELECT_START_HOLD

    def test_an_own_one_is_remembered(self, cfg):
        own = OwnTrigger(frozenset({RecallButton.LB, RecallButton.DOWN}), is_hold=False)
        DesktopRecallShortcutPreference().set_chosen(own)
        assert DesktopRecallShortcutPreference().chosen() == own

    def test_an_impossible_one_counts_as_not_chosen(self, cfg):
        (cfg / "preferences.json").write_text('{"recall_shortcut": "A_HOLD"}')
        assert DesktopRecallShortcutPreference().chosen() is Trigger.HOME_PRESS


class TestLibraryShortcutPreference:
    def test_nothing_is_chosen_at_first(self, cfg):
        assert DesktopLibraryShortcutPreference().chosen() == {}

    def test_is_remembered(self, cfg):
        triggers = {"Steam": GlobalTrigger.AS_SET, "Heroic": Trigger.SELECT_START_HOLD}
        DesktopLibraryShortcutPreference().set_chosen(triggers)
        assert DesktopLibraryShortcutPreference().chosen() == triggers

    def test_an_unknown_value_counts_as_not_chosen(self, cfg):
        (cfg / "preferences.json").write_text('{"library_recall_shortcuts": {"Steam": 7}}')
        assert DesktopLibraryShortcutPreference().chosen() == {"Steam": GlobalTrigger.NOT_CHOSEN}


class TestClockPreference:
    def test_shows_everything_until_turned_off(self, cfg):
        assert all(DesktopClockPreference().is_on(option) for option in ClockOption)

    def test_remembers_each_option_apart(self, cfg):
        DesktopClockPreference().set_on(ClockOption.SECONDS, False)
        assert not DesktopClockPreference().is_on(ClockOption.SECONDS)
        assert DesktopClockPreference().is_on(ClockOption.DATE)


class TestRoundnessPreference:
    def test_keeps_the_themes_own_corners_until_a_level_is_chosen(self, cfg):
        assert DesktopRoundnessPreference().chosen() is Roundness.MAXIMAL

    def test_remembers_the_chosen_level(self, cfg):
        DesktopRoundnessPreference().set_chosen(Roundness.OFF)
        assert DesktopRoundnessPreference().chosen() is Roundness.OFF

    @pytest.mark.parametrize("stored", [7, "medium", True])
    def test_an_unknown_level_keeps_the_themes_own_corners(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"roundness": stored}))
        assert DesktopRoundnessPreference().chosen() is Roundness.MAXIMAL


class TestWallpaperPreference:
    def test_follows_the_system_until_told_otherwise(self, cfg):
        assert DesktopWallpaperPreference().source() is WallpaperSource.SYSTEM
        assert DesktopWallpaperPreference().own_picture() is None

    def test_remembers_the_source_and_the_own_picture_apart(self, cfg):
        DesktopWallpaperPreference().set_own_picture("/home/user/lake.png")
        DesktopWallpaperPreference().set_source(WallpaperSource.OWN)
        DesktopWallpaperPreference().set_source(WallpaperSource.SYSTEM)
        assert DesktopWallpaperPreference().source() is WallpaperSource.SYSTEM
        assert DesktopWallpaperPreference().own_picture() == "/home/user/lake.png"

    def test_remembers_an_own_video_next_to_the_picture(self, cfg):
        assert DesktopWallpaperPreference().own_video() is None
        DesktopWallpaperPreference().set_own_picture("/home/user/lake.png")
        DesktopWallpaperPreference().set_own_video("/home/user/city.mp4")
        DesktopWallpaperPreference().set_source(WallpaperSource.VIDEO)
        assert DesktopWallpaperPreference().source() is WallpaperSource.VIDEO
        assert DesktopWallpaperPreference().own_video() == "/home/user/city.mp4"
        assert DesktopWallpaperPreference().own_picture() == "/home/user/lake.png"

    @pytest.mark.parametrize("stored", ["hologram", 3, None])
    def test_an_unknown_source_follows_the_system(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"wallpaper": stored}))
        assert DesktopWallpaperPreference().source() is WallpaperSource.SYSTEM

    @pytest.mark.parametrize("stored", ["", 3, ["/a.png"]])
    def test_an_unusable_own_picture_is_none(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"own_wallpaper": stored}))
        assert DesktopWallpaperPreference().own_picture() is None

    def test_remembers_the_animation(self, cfg):
        assert DesktopWallpaperPreference().animation() is Animation.DRIFTING_LIGHTS
        DesktopWallpaperPreference().set_animation(Animation.LIGHT_WAVES)
        assert DesktopWallpaperPreference().animation() is Animation.LIGHT_WAVES

    @pytest.mark.parametrize("stored", ["aurora", 3, None])
    def test_an_unknown_animation_is_the_drifting_lights(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"wallpaper_animation": stored}))
        assert DesktopWallpaperPreference().animation() is Animation.DRIFTING_LIGHTS

    def test_an_animation_follows_the_system_colours_until_given_its_own(self, cfg):
        assert DesktopWallpaperPreference().animation_palette(Animation.LIGHT_WAVES) is None

    def test_remembers_each_animations_colours_apart(self, cfg):
        DesktopWallpaperPreference().set_animation_palette(Animation.LIGHT_WAVES, NIGHT_SKY)
        assert DesktopWallpaperPreference().animation_palette(Animation.LIGHT_WAVES) == NIGHT_SKY
        assert DesktopWallpaperPreference().animation_palette(Animation.DRIFTING_LIGHTS) is None

    def test_forgets_the_colours_given_back_to_the_system(self, cfg):
        DesktopWallpaperPreference().set_animation_palette(Animation.LIGHT_WAVES, NIGHT_SKY)
        DesktopWallpaperPreference().set_animation_palette(Animation.LIGHT_WAVES, None)
        assert DesktopWallpaperPreference().animation_palette(Animation.LIGHT_WAVES) is None

    def test_remembers_each_animations_picture_folder_apart(self, cfg):
        assert DesktopWallpaperPreference().palette_folder(Animation.LIGHT_WAVES) is None
        DesktopWallpaperPreference().set_palette_folder(Animation.LIGHT_WAVES, "/home/user/Pictures")
        DesktopWallpaperPreference().set_palette_folder(Animation.NEBULA, "/mnt/photos")
        assert DesktopWallpaperPreference().palette_folder(Animation.LIGHT_WAVES) == "/home/user/Pictures"
        assert DesktopWallpaperPreference().palette_folder(Animation.NEBULA) == "/mnt/photos"
        assert DesktopWallpaperPreference().palette_folder(Animation.DRIFTING_LIGHTS) is None

    @pytest.mark.parametrize("stored", ["/home/user", ["/home/user"], {"light_waves": 7}])
    def test_an_unusable_picture_folder_is_forgotten(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"wallpaper_palette_folders": stored}))
        assert DesktopWallpaperPreference().palette_folder(Animation.LIGHT_WAVES) is None

    @pytest.mark.parametrize("stored", [
        "#ffffff", ["#ffffff"] * 5, ["#ffffff"] * 5 + ["blue"], ["#ffffff"] * 5 + [7], {"a": 1}])
    def test_unusable_colours_follow_the_system(self, cfg, stored):
        (cfg / "preferences.json").write_text(
            json.dumps({"wallpaper_palettes": {"light_waves": stored}}))
        assert DesktopWallpaperPreference().animation_palette(Animation.LIGHT_WAVES) is None

    def test_each_animation_moves_as_made_until_tuned(self, cfg):
        assert DesktopWallpaperPreference().animation_tuning(Animation.NEBULA) == Tuning()

    def test_remembers_the_tuning_of_each_animation_apart(self, cfg):
        DesktopWallpaperPreference().set_animation_tuning(
            Animation.NEBULA, Tuning().with_level(Setting.SPEED, 50).with_level(Setting.SWIRL, 150))
        assert DesktopWallpaperPreference().animation_tuning(Animation.NEBULA).level(Setting.SPEED) == 50
        assert DesktopWallpaperPreference().animation_tuning(Animation.NEBULA).level(Setting.SWIRL) == 150
        assert DesktopWallpaperPreference().animation_tuning(Animation.LIGHT_WAVES) == Tuning()

    @pytest.mark.parametrize("stored", [
        "fast", {"nebula": "fast"}, {"nebula": {"speed": "fast"}}, {"nebula": {"speed": True}}])
    def test_an_unusable_tuning_moves_as_made(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"wallpaper_tunings": stored}))
        assert DesktopWallpaperPreference().animation_tuning(Animation.NEBULA) == Tuning()

    def test_a_tuning_out_of_range_is_brought_back_into_it(self, cfg):
        (cfg / "preferences.json").write_text(
            json.dumps({"wallpaper_tunings": {"nebula": {"speed": 900}}}))
        assert DesktopWallpaperPreference().animation_tuning(Animation.NEBULA).level(Setting.SPEED) == 200


class TestBackgroundSoundPreference:
    def test_plays_the_long_pause_at_half_volume_until_told_otherwise(self, cfg):
        preference = DesktopBackgroundSoundPreference()
        assert preference.source() is SoundSource.LIBRARY
        assert preference.library_sound() == THE_LONG_PAUSE.file
        assert preference.own_sound() is None
        assert preference.volume() == DEFAULT_VOLUME == 50

    def test_remembers_the_source_the_sounds_and_the_volume_apart(self, cfg):
        DesktopBackgroundSoundPreference().set_library_sound("drone.mp3")
        DesktopBackgroundSoundPreference().set_own_sound("/home/user/rain.ogg")
        DesktopBackgroundSoundPreference().set_source(SoundSource.OWN)
        DesktopBackgroundSoundPreference().set_volume(35)
        preference = DesktopBackgroundSoundPreference()
        assert preference.source() is SoundSource.OWN
        assert preference.library_sound() == "drone.mp3"
        assert preference.own_sound() == "/home/user/rain.ogg"
        assert preference.volume() == 35

    @pytest.mark.parametrize("stored", ["radio", 3, None])
    def test_an_unknown_source_is_the_default(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"background_sound": stored}))
        assert DesktopBackgroundSoundPreference().source() is SoundSource.LIBRARY

    @pytest.mark.parametrize("stored", [-5, 101, 50.5, "50", True, None])
    def test_an_unusable_volume_is_the_default(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"background_sound_volume": stored}))
        assert DesktopBackgroundSoundPreference().volume() == DEFAULT_VOLUME

    @pytest.mark.parametrize("stored", ["", 3, ["/a.mp3"]])
    def test_an_unusable_sound_is_forgotten(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps(
            {"own_background_sound": stored, "library_background_sound": stored}))
        assert DesktopBackgroundSoundPreference().own_sound() is None
        assert DesktopBackgroundSoundPreference().library_sound() == THE_LONG_PAUSE.file

    def test_remembers_where_the_sound_was_left(self, cfg):
        DesktopBackgroundSoundPreference().set_playback_point(PlaybackPoint("/home/user/rain.ogg", 61_000))
        assert DesktopBackgroundSoundPreference().playback_point() == PlaybackPoint(
            "/home/user/rain.ogg", 61_000)

    def test_knows_no_playback_point_until_one_is_kept(self, cfg):
        assert DesktopBackgroundSoundPreference().playback_point() is None

    @pytest.mark.parametrize("stored", [
        "/a.ogg", {"path": "", "position_ms": 5}, {"path": "/a.ogg", "position_ms": -1},
        {"path": "/a.ogg", "position_ms": 5.5}, {"path": "/a.ogg", "position_ms": True},
        {"path": 3, "position_ms": 5}, {"path": "/a.ogg"}])
    def test_an_unusable_playback_point_is_forgotten(self, cfg, stored):
        (cfg / "preferences.json").write_text(json.dumps({"background_sound_playback": stored}))
        assert DesktopBackgroundSoundPreference().playback_point() is None
