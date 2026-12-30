"""Where a bundled app's hint bar is drawn: by Kasual Desktop over the app, or on Windows by the app itself."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Protocol

from PyQt6.QtWidgets import QWidget

from kasual_kit.hints import Hints
from kasual_kit.pad_controls import PadFamily


class AppHintBar(Protocol):
    def show_hints(self, hints: Hints) -> None: ...
    def use_family(self, family: PadFamily) -> None: ...
    def keys_used(self) -> None: ...
    def pad_used(self) -> None: ...
    def setVisible(self, visible: bool) -> None: ...
    def isVisible(self) -> bool: ...


def hint_bar_for(host: QWidget, translate: Callable[[str], str]) -> AppHintBar:
    if sys.platform == "win32":
        from kasual_kit.hint_bar import BottomDock, HintBarWidget
        from kasual_kit.menu_shortcut_pipe import MenuShortcutOfAnActiveWindow
        bar = HintBarWidget(translate=translate)
        BottomDock(bar, host)
        MenuShortcutOfAnActiveWindow(host, bar.use_menu_shortcut)
        return bar
    from kasual_kit.kd_hint_bar import KasualDesktopHintBar
    return KasualDesktopHintBar(translate, parent=host)
