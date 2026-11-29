#!/usr/bin/env python3
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from PyQt6.QtCore import QCoreApplication, QSocketNotifier

from kasual_kit.hint_bar_geometry import kasual_desktop_bottom_margin
from kasual_kit.kd_pad_source import KasualDesktopPadSource
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame

APP_ID = "kasual-vod"
STDIN = 0
READ_CHUNK = 65536


def native_message(payload: dict) -> bytes:
    body = json.dumps(payload).encode()
    return struct.pack("=I", len(body)) + body


def tell_the_extension(payload: dict) -> None:
    sys.stdout.buffer.write(native_message(payload))
    sys.stdout.buffer.flush()


def announce_the_pad_holder(kasual_desktop_holds_it: bool) -> None:
    tell_the_extension({"holdsThePad": kasual_desktop_holds_it})


def announce_the_pad_family(family: PadFamily) -> None:
    tell_the_extension({"padFamily": family.value})


def announce_whether_the_pad_comes(fed: bool) -> None:
    tell_the_extension({"feedsThePad": fed})


def pass_the_frame_on(frame: PadFrame) -> None:
    tell_the_extension({"padFrame": json.loads(frame.to_json())})


def kasual_desktop_is_under_test() -> bool:
    return os.environ.get("KD_TEST_API") == "1"


def quit_when_the_extension_leaves(app: QCoreApplication) -> QSocketNotifier:
    notifier = QSocketNotifier(STDIN, QSocketNotifier.Type.Read, app)

    def drain() -> None:
        if not os.read(STDIN, READ_CHUNK):
            app.quit()

    notifier.activated.connect(drain)
    return notifier


def main() -> int:
    app = QCoreApplication(sys.argv)
    pad_source = KasualDesktopPadSource(APP_ID, app)
    pad_source.on_kasual_desktop_in_front(announce_the_pad_holder)
    pad_source.on_family(announce_the_pad_family)
    pad_source.on_fed(announce_whether_the_pad_comes)
    pad_source.on_frame(pass_the_frame_on)
    tell_the_extension({"hintBarMargin": kasual_desktop_bottom_margin()})
    if kasual_desktop_is_under_test():
        tell_the_extension({"testApi": True})
    pad_source.start()
    quit_when_the_extension_leaves(app)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
