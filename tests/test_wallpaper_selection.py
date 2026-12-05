"""The wallpaper Kasual Desktop shows: the system's own, or a picture the user picked."""

from domain.appearance.wallpaper import WallpaperSelection, WallpaperSource
from domain.shell.wallpaper import Wallpaper

SYSTEM_PICTURE = Wallpaper("/usr/share/backgrounds/default.jpg")


class FakeWallpaperPreference:
    def __init__(self, source=WallpaperSource.SYSTEM, own_picture=None):
        self._source = source
        self._own_picture = own_picture

    def source(self):
        return self._source

    def set_source(self, source):
        self._source = source

    def own_picture(self):
        return self._own_picture

    def set_own_picture(self, path):
        self._own_picture = path


class FakeSystemWallpaper:
    def current(self):
        return SYSTEM_PICTURE


def _selection(preference=None, missing=()):
    changes = []
    selection = WallpaperSelection(preference or FakeWallpaperPreference(), FakeSystemWallpaper(),
                                   lambda path: path not in missing)
    selection.on_change(lambda: changes.append(selection.current()))
    return selection, changes


def _chosen(selection):
    return [choice.value for choice in selection.choices() if choice.chosen]


class TestWallpaperSelection:
    def test_shows_the_system_wallpaper_until_told_otherwise(self):
        selection, _changes = _selection()
        assert selection.current() == SYSTEM_PICTURE
        assert _chosen(selection) == [WallpaperSource.SYSTEM]

    def test_offers_the_system_wallpaper_and_an_own_picture(self):
        selection, _changes = _selection()
        assert [choice.label for choice in selection.choices()] == [
            "System wallpaper", "Own picture…"]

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
