"""SystemWallpaper from Cinnamon's gsettings background key."""

from infrastructure.gnome.display.wallpaper import GnomeSystemWallpaper


class CinnamonSystemWallpaper(GnomeSystemWallpaper):
    _DESKTOP = "Cinnamon"
    _BACKGROUND_SCHEMA = "org.cinnamon.desktop.background"
    _DARK_KEY = None
