"""The log viewer's own process: under the main app's layer-shell integration every window becomes an immovable layer surface."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

os.environ.setdefault("QT_QPA_PLATFORM", "wayland")

from PyQt6.QtWidgets import QApplication

from domain.shared.log_provider import LogProvider
from infrastructure.common.qt.i18n import install_translations
from infrastructure.common.qt.ui.log_viewer import LogViewer
from infrastructure.common.log.file_log_source import FileLogSource

_DEFAULT_LOG = Path.home() / ".local" / "cache" / "kasual" / "kasual.log"


def main() -> None:
    log_file = sys.argv[1] if len(sys.argv) > 1 else str(_DEFAULT_LOG)

    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop – Logs")
    app.setDesktopFileName("kasual-desktop-logs")
    install_translations(app, str(Path(__file__).parent.parent / "locale"))

    viewer = LogViewer(LogProvider(FileLogSource(log_file)))
    viewer.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
