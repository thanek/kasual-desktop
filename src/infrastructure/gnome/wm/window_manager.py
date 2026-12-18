"""WindowManager over the Kasual Helper GNOME Shell extension (D-Bus), since Mutter exposes no window list to clients."""

from __future__ import annotations

from infrastructure.gnome import helper
from infrastructure.linux.wm.shell_extension import ShellExtensionWindowManager


class GnomeWindowManager(ShellExtensionWindowManager):
    def __init__(self) -> None:
        super().__init__(helper)
