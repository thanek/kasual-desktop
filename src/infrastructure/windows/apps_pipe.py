from collections.abc import Callable

from PyQt6.QtCore import QObject

from kasual_kit.menu_shortcut import MenuShortcut
from kasual_kit.menu_shortcut_pipe import APPS_PIPE_NAME, MENU_SHORTCUT_METHOD
from kasual_kit.named_pipe_api import NamedPipeApi


class AppsPipe(NamedPipeApi):
    def __init__(self, menu_shortcut: Callable[[], MenuShortcut], parent: QObject | None = None,
                 name: str = APPS_PIPE_NAME) -> None:
        super().__init__(name, {MENU_SHORTCUT_METHOD: lambda: menu_shortcut().to_json()}, parent, title="Apps pipe")
