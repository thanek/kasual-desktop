"""The wallpaper Kasual Desktop shows: the system's own, a picture the user picked or one of its animations in the system wallpaper's colours."""

from pathlib import PurePath

from domain.appearance.animation_tuning import AS_MADE, Setting, Tuning, level_label, setting_label
from domain.appearance.palette import NIGHT_SKY, Palette, from_hex, palette_of, to_hex
from domain.appearance.wallpaper import (
    SETTINGS, Animation, AnimatedWallpaper, VideoWallpaper, WallpaperSelection, WallpaperSource,
)
from domain.shell.wallpaper import Wallpaper

SYSTEM_PICTURE = Wallpaper("/usr/share/backgrounds/default.jpg")
SUNSET = [(200, 80, 20)] * 30 + [(60, 20, 90)] * 10


class FakeWallpaperPreference:
    def __init__(self, source=WallpaperSource.SYSTEM, own_picture=None, animation=Animation.DRIFTING_LIGHTS,
                 own_video=None):
        self._source = source
        self._own_picture = own_picture
        self._own_video = own_video
        self._animation = animation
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
    def __init__(self, picture=SYSTEM_PICTURE):
        self._picture = picture

    def current(self):
        return self._picture


SEA = [(10, 60, 140)] * 30 + [(200, 220, 240)] * 10
SEA_PICTURE = "/home/user/Pictures/sea.png"
RED = (200, 0, 0)


def _pixels_of(path):
    return {SYSTEM_PICTURE.image_path: SUNSET, SEA_PICTURE: SEA}.get(path, [])


def _selection(preference=None, missing=(), system=None):
    changes = []
    selection = WallpaperSelection(preference or FakeWallpaperPreference(),
                                   system or FakeSystemWallpaper(),
                                   lambda path: path not in missing, _pixels_of)
    selection.on_change(lambda: changes.append(selection.current()))
    return selection, changes


def _chosen(selection):
    return [choice.value for choice in selection.choices() if choice.chosen]


class TestWallpaperSelection:
    def test_shows_the_system_wallpaper_until_told_otherwise(self):
        selection, _changes = _selection()
        assert selection.current() == SYSTEM_PICTURE
        assert _chosen(selection) == [WallpaperSource.SYSTEM]

    def test_offers_the_system_wallpaper_an_own_picture_or_video_and_every_animation(self):
        selection, _changes = _selection()
        assert [choice.label for choice in selection.choices()] == [
            "System wallpaper", "Own picture…", "Own video…", "Animation: drifting lights",
            "Animation: light waves", "Animation: nebula"]

    def test_wearing_an_own_picture_shows_it_at_once(self):
        selection, changes = _selection()
        selection.wear_own("/home/user/Pictures/lake.png")
        assert changes == [Wallpaper("/home/user/Pictures/lake.png")]
        assert _chosen(selection) == [WallpaperSource.OWN]

    def test_names_the_worn_picture(self):
        selection, _changes = _selection()
        selection.wear_own("/home/user/Pictures/lake.png")
        assert selection.choices()[1].label == "Own picture: lake.png"

    def test_going_back_to_the_system_keeps_the_picture_in_mind(self):
        selection, changes = _selection()
        selection.wear_own("/home/user/Pictures/lake.png")
        selection.wear_system()
        assert changes[-1] == SYSTEM_PICTURE
        assert selection.choices()[1].label == "Own picture: lake.png"
        assert selection.folder_to_pick_from() == str(PurePath("/home/user/Pictures"))

    def test_wearing_what_is_already_worn_changes_nothing(self):
        selection, changes = _selection()
        selection.wear_system()
        selection.wear_own("/home/user/lake.png")
        selection.wear_own("/home/user/lake.png")
        assert changes == [Wallpaper("/home/user/lake.png")]

    def test_picks_from_where_the_last_picture_was_found(self):
        selection, _changes = _selection()
        assert selection.folder_to_pick_from() is None
        selection.wear_own("/mnt/photos/2026/lake.png")
        assert selection.folder_to_pick_from() == str(PurePath("/mnt/photos/2026"))

    def test_an_own_source_without_a_picture_falls_back_to_the_system(self):
        selection, _changes = _selection(FakeWallpaperPreference(WallpaperSource.OWN))
        assert selection.current() == SYSTEM_PICTURE
        assert _chosen(selection) == [WallpaperSource.SYSTEM]

    def test_a_vanished_picture_gives_way_to_the_system_wallpaper(self):
        preference = FakeWallpaperPreference(WallpaperSource.OWN, "/home/user/lake.png")
        selection, _changes = _selection(preference, missing={"/home/user/lake.png"})
        assert selection.current() == SYSTEM_PICTURE
        assert _chosen(selection) == [WallpaperSource.SYSTEM]

    def test_a_vanished_picture_still_shows_where_to_pick_from(self):
        preference = FakeWallpaperPreference(WallpaperSource.OWN, "/home/user/lake.png")
        selection, _changes = _selection(preference, missing={"/home/user/lake.png"})
        assert selection.folder_to_pick_from() == str(PurePath("/home/user"))


class TestVideoWallpaper:
    CITY = "/home/user/Videos/city.mp4"

    def test_wearing_an_own_video_plays_it_at_once(self):
        selection, changes = _selection()
        selection.wear_own_video(self.CITY)
        assert changes == [VideoWallpaper(self.CITY, SYSTEM_PICTURE)]
        assert _chosen(selection) == [WallpaperSource.VIDEO]
        assert selection.choices()[2].label == "Own video: city.mp4"

    def test_wearing_it_twice_changes_nothing_the_second_time(self):
        selection, changes = _selection()
        selection.wear_own_video(self.CITY)
        selection.wear_own_video(self.CITY)
        assert len(changes) == 1

    def test_the_picture_and_the_video_are_kept_in_mind_apart(self):
        selection, _changes = _selection()
        assert selection.folder_to_pick_video_from() is None
        selection.wear_own_video(self.CITY)
        selection.wear_own("/home/user/Pictures/lake.png")
        assert selection.folder_to_pick_video_from() == str(PurePath("/home/user/Videos"))
        assert selection.folder_to_pick_from() == str(PurePath("/home/user/Pictures"))

    def test_a_vanished_video_gives_way_to_the_system_wallpaper(self):
        preference = FakeWallpaperPreference(WallpaperSource.VIDEO, own_video=self.CITY)
        selection, _changes = _selection(preference, missing={self.CITY})
        assert selection.current() == SYSTEM_PICTURE
        assert _chosen(selection) == [WallpaperSource.SYSTEM]


class TestAnimatedWallpaper:
    def test_glows_in_the_colours_of_the_system_wallpaper(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        assert changes == [AnimatedWallpaper(Animation.DRIFTING_LIGHTS, palette_of(SUNSET),
                                             SYSTEM_PICTURE)]
        assert _chosen(selection) == [Animation.DRIFTING_LIGHTS]

    def test_wears_the_animation_picked(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.LIGHT_WAVES)
        assert changes == [AnimatedWallpaper(Animation.LIGHT_WAVES, palette_of(SUNSET), SYSTEM_PICTURE)]
        assert _chosen(selection) == [Animation.LIGHT_WAVES]

    def test_one_animation_gives_way_to_another(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        selection.wear_animated(Animation.LIGHT_WAVES)
        assert [change.animation for change in changes] == [Animation.DRIFTING_LIGHTS, Animation.LIGHT_WAVES]

    def test_the_animation_is_kept_in_mind_while_another_wallpaper_is_worn(self):
        selection, _changes = _selection()
        selection.wear_animated(Animation.LIGHT_WAVES)
        selection.wear_system()
        assert _chosen(selection) == [WallpaperSource.SYSTEM]
        selection.wear_animated(Animation.LIGHT_WAVES)
        assert selection.current().animation is Animation.LIGHT_WAVES

    def test_without_a_system_wallpaper_glows_in_the_night_sky(self):
        selection, _changes = _selection(system=FakeSystemWallpaper(None))
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        assert selection.current() == AnimatedWallpaper(Animation.DRIFTING_LIGHTS, NIGHT_SKY, None)

    def test_does_not_lean_on_the_own_picture(self):
        preference = FakeWallpaperPreference(WallpaperSource.ANIMATED, "/home/user/lake.png")
        selection, _changes = _selection(preference, missing={"/home/user/lake.png"})
        assert _chosen(selection) == [Animation.DRIFTING_LIGHTS]

    def test_wearing_it_twice_changes_nothing_the_second_time(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.LIGHT_WAVES)
        selection.wear_animated(Animation.LIGHT_WAVES)
        assert len(changes) == 1

    def test_the_system_wallpaper_takes_over_again(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        selection.wear_system()
        assert changes[-1] == SYSTEM_PICTURE


class TestAnimationColours:
    def test_follow_the_system_wallpaper_at_first(self):
        selection, _changes = _selection()
        assert selection.colors_of(Animation.LIGHT_WAVES) == palette_of(SUNSET)

    def test_a_recoloured_light_shows_at_once_on_the_worn_animation(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.LIGHT_WAVES)
        selection.recolor(Animation.LIGHT_WAVES, 2, RED)
        assert changes[-1].palette.lights[1] == RED
        assert changes[-1].palette.ground == palette_of(SUNSET).ground

    def test_the_background_is_the_first_colour(self):
        selection, _changes = _selection()
        selection.recolor(Animation.LIGHT_WAVES, 0, RED)
        assert selection.colors_of(Animation.LIGHT_WAVES).ground == RED

    def test_each_animation_keeps_its_own_colours(self):
        selection, changes = _selection()
        selection.recolor(Animation.LIGHT_WAVES, 1, RED)
        assert selection.colors_of(Animation.DRIFTING_LIGHTS) == palette_of(SUNSET)
        assert changes == []

    def test_can_be_taken_from_a_picture(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        selection.take_colors_from_picture(Animation.DRIFTING_LIGHTS, SEA_PICTURE)
        assert changes[-1].palette == palette_of(SEA)

    def test_each_animation_picks_from_where_its_own_picture_was_found(self):
        selection, _changes = _selection()
        selection.wear_own("/mnt/photos/lake.png")
        assert selection.folder_to_pick_colors_from(Animation.LIGHT_WAVES) is None
        selection.take_colors_from_picture(Animation.LIGHT_WAVES, SEA_PICTURE)
        assert selection.folder_to_pick_colors_from(Animation.LIGHT_WAVES) == str(PurePath("/home/user/Pictures"))
        assert selection.folder_to_pick_colors_from(Animation.NEBULA) is None
        assert selection.folder_to_pick_from() == str(PurePath("/mnt/photos"))

    def test_go_back_to_the_system_wallpaper(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.DRIFTING_LIGHTS)
        selection.take_colors_from_picture(Animation.DRIFTING_LIGHTS, SEA_PICTURE)
        selection.take_colors_from_system(Animation.DRIFTING_LIGHTS)
        assert changes[-1].palette == palette_of(SUNSET)



class TestAnimationTuning:
    def test_every_animation_moves_as_made_at_first(self):
        selection, _changes = _selection()
        assert selection.tuning_of(Animation.NEBULA).level(Setting.SPEED) == AS_MADE

    def test_a_tuned_setting_shows_at_once_on_the_worn_animation(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.NEBULA)
        selection.tune(Animation.NEBULA, Setting.SWIRL, 150)
        assert changes[-1].tuning.level(Setting.SWIRL) == 150
        assert changes[-1].palette == palette_of(SUNSET)

    def test_each_animation_keeps_its_own_tuning(self):
        selection, changes = _selection()
        selection.tune(Animation.LIGHT_WAVES, Setting.SPEED, 50)
        assert selection.tuning_of(Animation.LIGHT_WAVES).level(Setting.SPEED) == 50
        assert selection.tuning_of(Animation.NEBULA).level(Setting.SPEED) == AS_MADE
        assert changes == []

    def test_tuning_to_the_same_level_changes_nothing(self):
        selection, changes = _selection()
        selection.wear_animated(Animation.NEBULA)
        selection.tune(Animation.NEBULA, Setting.SPEED, AS_MADE)
        assert len(changes) == 1

    def test_every_animation_has_speed_first_and_at_most_four_settings(self):
        assert all(settings[0] is Setting.SPEED and len(settings) <= 4
                   for settings in SETTINGS.values())
        assert set(SETTINGS) == set(Animation)


class TestTuning:
    def test_steps_a_quarter_at_a_time(self):
        assert Tuning().stepped(Setting.SPEED, 1).level(Setting.SPEED) == 125
        assert Tuning().stepped(Setting.SPEED, -2).level(Setting.SPEED) == 50

    def test_stays_between_a_quarter_and_double(self):
        assert Tuning().stepped(Setting.SPEED, -10).level(Setting.SPEED) == 25
        assert Tuning().with_level(Setting.SPEED, 900).level(Setting.SPEED) == 200

    def test_snaps_to_the_nearest_step(self):
        assert Tuning().with_level(Setting.GLOW, 61).level(Setting.GLOW) == 50

    def test_back_as_made_is_the_same_as_never_tuned(self):
        assert Tuning().stepped(Setting.SIZE, 1).stepped(Setting.SIZE, -1) == Tuning()

    def test_gives_the_share_of_the_animation_as_made(self):
        assert Tuning().with_level(Setting.SIZE, 150).share(Setting.SIZE) == 1.5

    def test_names_each_setting_and_level(self):
        assert setting_label(Setting.SPEED) == "Speed"
        assert level_label(75) == "75%"


class TestPalette:
    def test_lists_the_background_before_the_lights(self):
        palette = Palette((1, 2, 3), ((4, 5, 6), (7, 8, 9)))
        assert palette.colors == ((1, 2, 3), (4, 5, 6), (7, 8, 9))

    def test_changes_one_colour_at_a_time(self):
        assert NIGHT_SKY.with_color(1, RED).lights == (RED, *NIGHT_SKY.lights[1:])

    def test_writes_and_reads_hex(self):
        assert to_hex((255, 8, 160)) == "#ff08a0"
        assert from_hex("#FF08A0") == (255, 8, 160)

    def test_rejects_what_is_not_a_colour(self):
        assert from_hex("#fff") is None
        assert from_hex("blue12") is None
