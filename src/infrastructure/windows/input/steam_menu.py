"""Steam's own menu, opened by the Guide press that was meant for Kasual Desktop.

Steam answers the first Guide press after it starts as the button goes down, before
anyone can tell a click from a hold. Its log says whether it did.
"""

import ctypes
import logging
import time
from pathlib import Path

from infrastructure.windows import steam

logger = logging.getLogger(__name__)

_ANSWERED = b"Guide button sent to JS"
_VK_ESCAPE = 0x1B
_KEYEVENTF_KEYUP = 0x0002
_STEAM_NOTICES_A_KEY_HELD_FOR_S = 0.05


class SteamMenu:
    def __init__(self) -> None:
        self._size_when_guide_went_down: int | None = None

    def guide_went_down(self) -> None:
        log = _log()
        self._size_when_guide_went_down = _size(log) if log else None

    def forget_guide(self) -> None:
        self._size_when_guide_went_down = None

    def close_if_guide_opened_it(self) -> None:
        if self._steam_answered():
            logger.info("Steam opened its menu on the same Guide press; closing it")
            _press_escape()
        self.forget_guide()

    def _steam_answered(self) -> bool:
        log = _log()
        if log is None or self._size_when_guide_went_down is None:
            return False
        started_anew = _size(log) < self._size_when_guide_went_down
        try:
            with open(log, "rb") as entries:
                entries.seek(0 if started_anew else self._size_when_guide_went_down)
                return _ANSWERED in entries.read()
        except OSError:
            return False


def _log() -> Path | None:
    folder = steam.steam_dir()
    return folder / "logs" / "controller_ui.txt" if folder else None


def _size(log: Path) -> int:
    try:
        return log.stat().st_size
    except OSError:
        return 0


def _press_escape() -> None:
    user32 = ctypes.windll.user32
    scan_code = user32.MapVirtualKeyW(_VK_ESCAPE, 0)
    user32.keybd_event(_VK_ESCAPE, scan_code, 0, 0)
    time.sleep(_STEAM_NOTICES_A_KEY_HELD_FOR_S)
    user32.keybd_event(_VK_ESCAPE, scan_code, _KEYEVENTF_KEYUP, 0)
