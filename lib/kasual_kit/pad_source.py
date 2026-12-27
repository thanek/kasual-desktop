"""Where a bundled app gets its pad frames from, whichever platform it runs on."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Protocol

from PyQt6.QtWidgets import QWidget

from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame


class PadSource(Protocol):
    def on_frame(self, handler: Callable[[PadFrame], None]) -> None: ...
    def on_family(self, handler: Callable[[PadFamily], None]) -> None: ...
    def on_kasual_desktop_in_front(self, handler: Callable[[bool], None]) -> None: ...
    def start(self) -> None: ...


def pad_source_for(app_id: str, window: QWidget) -> PadSource:
    if sys.platform == "win32":
        from kasual_kit.pygame_pad_source import PygamePadSource
        return PygamePadSource(window.isActiveWindow, parent=window)
    from kasual_kit.kd_pad_source import KasualDesktopPadSource
    return KasualDesktopPadSource(app_id, parent=window)
