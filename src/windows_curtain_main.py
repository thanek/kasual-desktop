#!/usr/bin/env python3
"""The restart curtain's own process on Windows: it holds the wallpaper over the screen while Kasual Desktop restarts behind it."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.curtain_window import CurtainWindow
from infrastructure.common.qt.ui.target_screen import aim_at
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper
from infrastructure.windows.qt.overlay_surfaces import TopmostOverlays
from infrastructure.windows.restart_curtain import CurtainPipe
from kasual_kit.screen import kasual_screen_name

_LIFTED_AT_THE_LATEST_MS = 15000
_RAISE_EVERY_MS = 10


def main() -> None:
    picture, pipe_name = sys.argv[1:]
    app = QApplication(sys.argv)
    top_surface.use(TopmostOverlays(ForegroundKeeper(), desktop=lambda: None))
    aim_at(kasual_screen_name())
    curtain = CurtainWindow(QPixmap(picture))
    _keep_out_of_the_window_list(curtain)
    pipe = CurtainPipe(pipe_name, curtain.lift, parent=app)
    curtain.shown.connect(pipe.announce_the_curtain_is_up)
    curtain.lifted.connect(app.quit)
    QTimer.singleShot(_LIFTED_AT_THE_LATEST_MS, curtain.lift)
    curtain.hold()
    _keep_above_the_desktop_appearing_behind(curtain)
    sys.exit(app.exec())


def _keep_out_of_the_window_list(curtain: CurtainWindow) -> None:
    curtain.setWindowFlag(Qt.WindowType.Tool)


def _keep_above_the_desktop_appearing_behind(curtain: CurtainWindow) -> None:
    timer = QTimer(curtain)
    timer.timeout.connect(curtain.raise_)
    timer.start(_RAISE_EVERY_MS)


if __name__ == "__main__":
    main()
