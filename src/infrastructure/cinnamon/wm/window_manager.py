"""WindowManager over the Kasual Helper Cinnamon extension, since Muffin exposes no window list to clients."""

from infrastructure.cinnamon.helper import bus
from infrastructure.linux.wm.shell_extension import ShellExtensionWindowManager


class CinnamonWindowManager(ShellExtensionWindowManager):
    def __init__(self) -> None:
        super().__init__(bus)
