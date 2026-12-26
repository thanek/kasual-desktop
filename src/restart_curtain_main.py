"""The restart curtain's own process: it holds the wallpaper over the screen while Kasual Desktop restarts behind it."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

os.environ.setdefault("QT_QPA_PLATFORM", "wayland")

from PyQt6.QtCore import QSocketNotifier, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.curtain_window import CurtainWindow
from infrastructure.common.qt.ui.target_screen import aim_at
from infrastructure.linux.backend import backend_for
from infrastructure.linux.compositor import detect_compositor
from kasual_kit.screen import kasual_screen_name

_ANNOUNCEMENT = "shown"
_LIFTED_AT_THE_LATEST_MS = 15000
_KASUAL_DESKTOP_APP_ID = "kasual-desktop"


def _announce_shown() -> None:
    print(_ANNOUNCEMENT, flush=True)


def _lift_when_kasual_desktop_lets_go(curtain: CurtainWindow) -> QSocketNotifier:
    let_go = QSocketNotifier(sys.stdin.fileno(), QSocketNotifier.Type.Read)

    def lift() -> None:
        let_go.setEnabled(False)
        curtain.lift()

    let_go.activated.connect(lift)
    QTimer.singleShot(_LIFTED_AT_THE_LATEST_MS, lift)
    return let_go


def main() -> None:
    picture = sys.argv[1]
    app = QApplication(sys.argv)
    app.setDesktopFileName(_KASUAL_DESKTOP_APP_ID)
    top_surface.use(backend_for(detect_compositor()).overlay_surfaces())
    aim_at(kasual_screen_name())
    curtain = CurtainWindow(QPixmap(picture))
    curtain.shown.connect(_announce_shown)
    curtain.lifted.connect(app.quit)
    let_go = _lift_when_kasual_desktop_lets_go(curtain)  # noqa: F841
    curtain.hold()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
