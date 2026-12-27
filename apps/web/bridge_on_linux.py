"""What the bridge uses on Linux: Kasual Desktop's session bus and a virtual keyboard."""

import os
from collections.abc import Callable

from PyQt6.QtCore import QCoreApplication, QSocketNotifier, QTimer

from kasual_kit.kd_hint_bar import KasualDesktopHintBar
from kasual_kit.kd_pad_source import KasualDesktopPadSource

from access_keys import AccessKeys, evdev_keyboard

STDIN = 0
READ_CHUNK = 65536


def as_written(label: str) -> str:
    return label


class LinuxSide:
    def __init__(self, app_id: str, argv: list[str]) -> None:
        self.app = QCoreApplication(argv)
        self.pad_source = KasualDesktopPadSource(app_id, self.app)
        self.access_keys = AccessKeys(evdev_keyboard, QTimer.singleShot)

    def hint_bar(self) -> KasualDesktopHintBar:
        return KasualDesktopHintBar(translate=as_written, parent=self.app)

    def listen(self, take: Callable[[bytes], None]) -> None:
        notifier = QSocketNotifier(STDIN, QSocketNotifier.Type.Read, self.app)

        def read() -> None:
            chunk = os.read(STDIN, READ_CHUNK)
            if not chunk:
                self.app.quit()
                return
            take(chunk)

        notifier.activated.connect(read)
