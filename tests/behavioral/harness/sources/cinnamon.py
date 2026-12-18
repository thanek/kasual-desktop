"""WindowSource for Cinnamon: the Kasual Helper Cinnamon extension pushes the same window stack as the GNOME one."""

from tests.behavioral.harness.sources.gnome import GnomeWindowSource


class CinnamonWindowSource(GnomeWindowSource):
    _SVC = 'org.consoledesktop.CinnamonHelper'
    _PATH = '/org/consoledesktop/CinnamonHelper'
    _IFACE = 'org.consoledesktop.CinnamonHelper'
    _EXTENSION_INFO = 'gsettings get org.cinnamon enabled-extensions'
    _SHELL_LOG = '~/.xsession-errors'
