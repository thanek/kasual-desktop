"""PointerSource for Cinnamon: whether Muffin draws the pointer, as the Kasual Helper extension reports it."""

from tests.behavioral.harness.sources.gnome_pointer import GnomePointerSource


class CinnamonPointerSource(GnomePointerSource):
    _HELPER = ('org.consoledesktop.CinnamonHelper', '/org/consoledesktop/CinnamonHelper',
               'org.consoledesktop.CinnamonHelper')
