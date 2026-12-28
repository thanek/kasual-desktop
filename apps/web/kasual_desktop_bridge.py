#!/usr/bin/env python3
import base64
import json
import logging
import os
import struct
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Protocol

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from kasual_kit.hint_bar_geometry import kasual_desktop_bottom_margin
from kasual_kit.hints import Hints
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame

from hold_confirmation import HoldConfirmation

APP_ID = "kasual-web"
ADS_OF_YOUTUBE = Path(__file__).with_name("youtube_ads.json")
LENGTH = struct.Struct("=I")

logger = logging.getLogger(__name__)


def native_message(payload: dict) -> bytes:
    body = json.dumps(payload).encode()
    return LENGTH.pack(len(body)) + body


class HintBar(Protocol):
    def show_hints(self, hints: Hints) -> None: ...
    def keys_used(self) -> None: ...
    def setVisible(self, visible: bool) -> None: ...


class AccessKeys(Protocol):
    def press(self, requested: Iterable[str], apart_ms: int = 0) -> None: ...


class ExtensionMessages:
    def __init__(self, on_message: Callable[[dict], None]) -> None:
        self._on_message = on_message
        self._pending = b""

    def take(self, chunk: bytes) -> None:
        self._pending += chunk
        while len(self._pending) >= LENGTH.size:
            (length,) = LENGTH.unpack_from(self._pending)
            end = LENGTH.size + length
            if len(self._pending) < end:
                return
            body, self._pending = self._pending[LENGTH.size:end], self._pending[end:]
            self._on_message(json.loads(body))


def follow_the_extension(hint_bar: HintBar, access_keys: AccessKeys) -> Callable[[dict], None]:
    def follow(message: dict) -> None:
        if message.get("keysUsed"):
            hint_bar.keys_used()
        elif "pressAccessKeys" in message:
            press_access_keys(access_keys, message["pressAccessKeys"], message.get("apartMs", 0))
        elif "showHints" in message:
            try:
                hint_bar.show_hints(Hints.from_fields(message["showHints"]))
            except (ValueError, KeyError, TypeError, AttributeError):
                logger.warning("Hints from the extension are not readable: %s", message["showHints"])
                return
            hint_bar.setVisible(True)
        elif message.get("hideHints"):
            hint_bar.setVisible(False)
    return follow


def press_access_keys(access_keys: AccessKeys, requested: object, apart_ms: object = 0) -> None:
    if not isinstance(requested, list) or not isinstance(apart_ms, int):
        logger.warning("Access keys from the extension are not readable: %s, %s ms apart", requested, apart_ms)
        return
    try:
        access_keys.press(requested, apart_ms)
    except OSError as error:
        logger.warning("No virtual keyboard for Firefox's access keys: %s", error)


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


def announce_a_hold() -> None:
    tell_the_extension({"stillHeld": True})


def kasual_desktop_is_under_test() -> bool:
    return os.environ.get("KD_TEST_API") == "1"


def firefox_is_the_kasual_desktop_kiosk() -> bool:
    return os.environ.get("KASUAL_DESKTOP_KIOSK") == "1"


def kiosk_home_page() -> str | None:
    return os.environ.get("KASUAL_DESKTOP_HOME_PAGE") or None


def wallpaper_of_kasual_desktop() -> str | None:
    path = os.environ.get("KASUAL_DESKTOP_WALLPAPER")
    if not path:
        return None
    try:
        picture = Path(path).read_bytes()
    except OSError as error:
        logger.warning("No wallpaper to put behind the bookmarks: %s", error)
        return None
    return "data:image/jpeg;base64," + base64.b64encode(picture).decode()


def ads_of_youtube() -> list[str]:
    try:
        return json.loads(ADS_OF_YOUTUBE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.warning("YouTube keeps its ads: %s", error)
        return []


def where_the_kiosk_starts() -> dict | None:
    if home_page := kiosk_home_page():
        return {"homePage": home_page}
    if firefox_is_the_kasual_desktop_kiosk():
        return {"showBookmarks": True}
    return None


def this_system():
    if sys.platform == "win32":
        from bridge_on_windows import WindowsSide
        return WindowsSide(APP_ID, sys.argv)
    from bridge_on_linux import LinuxSide
    return LinuxSide(APP_ID, sys.argv)


def main() -> int:
    system = this_system()
    pad_source = system.pad_source
    pad_source.on_kasual_desktop_in_front(announce_the_pad_holder)
    pad_source.on_family(announce_the_pad_family)
    pad_source.on_fed(announce_whether_the_pad_comes)
    pad_source.on_frame(pass_the_frame_on)
    hold_confirmation = HoldConfirmation(announce_a_hold, system.app)
    pad_source.on_frame(hold_confirmation.follow)
    pad_source.on_kasual_desktop_in_front(hold_confirmation.follow_the_pad_holder)
    tell_the_extension({"hintBarMargin": kasual_desktop_bottom_margin()})
    if kasual_desktop_is_under_test():
        tell_the_extension({"testApi": True})
    if firefox_is_the_kasual_desktop_kiosk():
        tell_the_extension({"adsOfYouTube": ads_of_youtube()})
        tell_the_extension({"browseTheWeb": True})
    if wallpaper := wallpaper_of_kasual_desktop():
        tell_the_extension({"wallpaper": wallpaper})
    if start := where_the_kiosk_starts():
        tell_the_extension(start)
    hint_bar = system.hint_bar()
    pad_source.start()
    system.listen(ExtensionMessages(follow_the_extension(hint_bar, system.access_keys)).take)
    return system.app.exec()


if __name__ == "__main__":
    sys.exit(main())
