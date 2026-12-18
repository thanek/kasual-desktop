"""The Kasual Helper Cinnamon extension on the session bus."""

from infrastructure.linux.shell_extension import ShellExtensionBus

EXTENSION_UUID = "kasual-helper@consoledesktop.org"

bus = ShellExtensionBus(
    "org.consoledesktop.CinnamonHelper",
    "/org/consoledesktop/CinnamonHelper",
    "org.consoledesktop.CinnamonHelper",
)
