"""Frosted panes on GNOME: the Kasual Helper extension refracts and blurs what lies beneath."""

import json
from dataclasses import asdict

from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.glass import Backdrop, Pane
from infrastructure.common.qt.ui.theme import Glass
from infrastructure.gnome.helper import set_glass


class GnomeBackdrop(Backdrop):
    refracts = True

    def __init__(self, look: Glass) -> None:
        self._look = asdict(look)

    def prepare(self, window: QWidget) -> None:
        pass

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        set_glass(window.windowTitle(), json.dumps({
            "panes": [_spec(pane) for pane in panes],
            "look": self._look,
        }))


def _spec(pane: Pane) -> dict[str, int]:
    rect = pane.rect
    return {"x": rect.x(), "y": rect.y(), "w": rect.width(), "h": rect.height(), "r": pane.radius}
