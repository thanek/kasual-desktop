"""The wallpaper Kasual Desktop shows: the system's own, a picture the user picked or one of its animations in the system wallpaper's colours."""

from domain.appearance.palette import NIGHT_SKY, palette_of
from domain.appearance.wallpaper import Animation, AnimatedWallpaper, WallpaperSelection, WallpaperSource
from domain.shell.wallpaper import Wallpaper

SYSTEM_PICTURE = Wallpaper("/usr/share/backgrounds/default.jpg")
SUNSET = [(200, 80, 20)] * 30 + [(60, 20, 90)] * 10


class FakeWallpaperPreference:
    def __init__(self, source=WallpaperSource.SYSTEM, own_picture=None, animation=Animation.DRIFTING_LIGHTS):
        self._source = source
        self._own_picture = own_picture
        self._animation = animation

    def source(self):
        return self._source

    def set_source(self, source):
        self._source = source

    def own_picture(self):
        return self._own_picture

    def set_own_picture(self, path):
        self._own_picture = path

    def animation(self):
        return self._animation

    def set_animation(self, animation):
        self._animation = animation


class FakeSystemWallpaper:
    def __init__(self, picture=SYSTEM_PICTURE):
        self._picture = picture

    def current(self):
        return self._picture


def _pixels_of(path):
    return SUNSET if path == SYSTEM_PICTURE.image_path else []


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

    def test_offers_the_system_wallpaper_an_own_picture_and_every_animation(self):
        selection, _changes = _selection()
        assert [choice.label for choice in selection.choices()] == [
            "System wallpaper", "Own picture…", "Animation: drifting lights", "Animation: light waves"]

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
        assert selection.folder_to_pick_from() == "/home/user/Pictures"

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
        assert selection.folder_to_pick_from() == "/mnt/photos/2026"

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
        assert selection.folder_to_pick_from() == "/home/user"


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
