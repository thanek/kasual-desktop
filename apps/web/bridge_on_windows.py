"""What the bridge uses on Windows: the pad read straight off the controller, and a hint bar of its own."""

import ctypes
import os
import threading
from collections.abc import Callable, Iterable
from ctypes import wintypes
from functools import partial
from string import ascii_lowercase

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import psutil
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QWindow
from PyQt6.QtWidgets import QApplication, QWidget

from kasual_kit.glyph_set import KEYBOARD
from kasual_kit.hint_bar import HintBarWidget
from kasual_kit.hint_bar_geometry import BAR_HEIGHT, kasual_desktop_bottom_margin
from kasual_kit.hints import Hints
from kasual_kit.menu_shortcut import MenuShortcut
from kasual_kit.menu_shortcut_pipe import ask_for_the_menu_shortcut
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame
from kasual_kit.pygame_pad_source import PygamePadSource

STDIN = 0
READ_CHUNK = 65536
WATCH_THE_FOREGROUND_EVERY_MS = 100
VK_ALT = 0x12
KEY_UP = 0x0002


def firefox_above(process: psutil.Process) -> int | None:
    return next((parent.pid for parent in process.parents() if parent.name().lower() == "firefox.exe"), None)


class ForegroundFirefox:
    def __init__(self, pid: int | None) -> None:
        self._pid = pid

    def window(self) -> int | None:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        handle = user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(handle), ctypes.byref(pid))
        return handle if handle and pid.value == self._pid else None

    def is_in_front(self) -> bool:
        return self.window() is not None


class WindowsPadSource(PygamePadSource):
    def __init__(self, firefox: ForegroundFirefox, parent: QObject) -> None:
        super().__init__(firefox.is_in_front, parent)
        self._firefox = firefox
        self._fed_handlers: list[Callable[[bool], None]] = []
        self._holder_handlers: list[Callable[[bool], None]] = []
        self._firefox_was_in_front: bool | None = None
        self._watch = QTimer(self)
        self._watch.setInterval(WATCH_THE_FOREGROUND_EVERY_MS)
        self._watch.timeout.connect(self._announce_a_new_foreground)

    def on_fed(self, handler: Callable[[bool], None]) -> None:
        self._fed_handlers.append(handler)

    def on_kasual_desktop_in_front(self, handler: Callable[[bool], None]) -> None:
        self._holder_handlers.append(handler)

    def start(self) -> None:
        for handler in self._fed_handlers:
            handler(True)
        super().start()
        self._watch.start()

    def _announce_a_new_foreground(self) -> None:
        in_front = self._firefox.is_in_front()
        if in_front == self._firefox_was_in_front:
            return
        self._firefox_was_in_front = in_front
        for handler in self._holder_handlers:
            handler(not in_front)


class HintBarOverFirefox(QObject):
    def __init__(self, firefox: ForegroundFirefox, pad_source: WindowsPadSource, parent: QObject) -> None:
        super().__init__(parent)
        self._firefox = firefox
        self._wanted = False
        self._covered = True
        self._pad_family = PadFamily.XBOX
        self._window = QWidget(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                               | Qt.WindowType.WindowStaysOnTopHint
                               | Qt.WindowType.WindowTransparentForInput
                               | Qt.WindowType.WindowDoesNotAcceptFocus)
        self._window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._bar = HintBarWidget(parent=self._window)
        pad_source.on_family(self._take_family)
        pad_source.on_frame(self._pad_used)
        pad_source.on_kasual_desktop_in_front(self._take_covered)

    def show_hints(self, hints: Hints) -> None:
        self._bar.show_hints(hints)
        self._refresh()

    def keys_used(self) -> None:
        self._bar.use_family(KEYBOARD)

    def setVisible(self, visible: bool) -> None:
        self._wanted = visible
        self._refresh()

    def _take_family(self, family: PadFamily) -> None:
        self._pad_family = family
        self._bar.use_family(family)

    def _pad_used(self, frame: PadFrame) -> None:
        if frame.pressed:
            self._bar.use_family(self._pad_family)

    def _take_covered(self, covered: bool) -> None:
        self._covered = covered
        if not covered:
            ask_for_the_menu_shortcut(self._take_menu_shortcut, self)
        self._refresh()

    def _take_menu_shortcut(self, shortcut: MenuShortcut) -> None:
        self._bar.use_menu_shortcut(shortcut)
        self._refresh()

    def _refresh(self) -> None:
        if not self._wanted or self._covered:
            self._window.hide()
            return
        self._place()
        self._window.show()

    def _place(self) -> None:
        handle = self._firefox.window()
        if handle is None:
            return
        width = self._bar.width_that_fits()
        self._bar.resize(width, BAR_HEIGHT)
        self._window.resize(width, BAR_HEIGHT)
        area = QWindow.fromWinId(handle).screen().geometry()
        self._window.move(area.center().x() - width // 2,
                          area.bottom() + 1 - BAR_HEIGHT - kasual_desktop_bottom_margin())


class WindowsAccessKeys:
    def __init__(self, is_in_front: Callable[[], bool], later: Callable[[int, Callable[[], None]], None],
                 send_key: Callable[[int, bool], None]) -> None:
        self._is_in_front = is_in_front
        self._later = later
        self._send_key = send_key

    def press(self, requested: Iterable[str], apart_ms: int = 0) -> None:
        keys = [ord(letter.upper()) for letter in requested
                if isinstance(letter, str) and len(letter) == 1 and letter.lower() in ascii_lowercase]
        for place, key in enumerate(keys):
            self._later(place * apart_ms, partial(self._press_with_alt, key))

    def _press_with_alt(self, key: int) -> None:
        if not self._is_in_front():
            return
        for pressed, is_down in ((VK_ALT, True), (key, True), (key, False), (VK_ALT, False)):
            self._send_key(pressed, is_down)


def send_key(key: int, is_down: bool) -> None:
    ctypes.windll.user32.keybd_event(key, 0, 0 if is_down else KEY_UP, 0)


def read_stdin() -> bytes:
    return os.read(STDIN, READ_CHUNK)


class ExtensionStdin(QObject):
    closed = pyqtSignal()
    _chunk_read = pyqtSignal(bytes)

    def __init__(self, read_chunk: Callable[[], bytes], parent: QObject) -> None:
        super().__init__(parent)
        self._read_chunk = read_chunk
        self._take: Callable[[bytes], None] = lambda _chunk: None
        self._chunk_read.connect(self._hand_on)

    def read_on_its_own_thread(self, take: Callable[[bytes], None]) -> None:
        self._take = take
        threading.Thread(target=self._read, daemon=True, name="extension-messages").start()

    def _read(self) -> None:
        while chunk := self._read_chunk():
            self._chunk_read.emit(chunk)
        self.closed.emit()

    def _hand_on(self, chunk: bytes) -> None:
        self._take(chunk)


class WindowsSide:
    def __init__(self, _app_id: str, argv: list[str]) -> None:
        self.app = QApplication(argv)
        self.app.setQuitOnLastWindowClosed(False)
        self._firefox = ForegroundFirefox(firefox_above(psutil.Process()))
        self.pad_source = WindowsPadSource(self._firefox, self.app)
        self.access_keys = WindowsAccessKeys(self._firefox.is_in_front, QTimer.singleShot, send_key)
        self._stdin = ExtensionStdin(read_stdin, self.app)

    def hint_bar(self) -> HintBarOverFirefox:
        return HintBarOverFirefox(self._firefox, self.pad_source, self.app)

    def listen(self, take: Callable[[bytes], None]) -> None:
        self._stdin.closed.connect(self.app.quit)
        self._stdin.read_on_its_own_thread(take)
