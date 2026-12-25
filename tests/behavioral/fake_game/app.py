#!/usr/bin/env python3
"""The fake game a tile launches: a launcher window outside the tile's process tree, then a title screen that is fullscreen at once or after a while in a plain window; in the slow mode the launcher comes late and the game after a gap with no window, where the launcher stays, B in the game quits back to it, and a splash may come before the launcher."""

from __future__ import annotations

import json
import os
import signal
import sys
import time
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evdev import InputDevice, ecodes, list_devices  # noqa: E402
from PyQt6.QtCore import QSocketNotifier, Qt, QTimer, pyqtSignal  # noqa: E402
from PyQt6.QtGui import QFont, QWindow  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget  # noqa: E402

from fake_game import (  # noqa: E402
    APP_SCRIPT, GAME, GAME_TITLE, LAUNCH_ROLE, LAUNCHER, LAUNCHER_STAYS, LAUNCHER_TITLE, LOADING,
    SLOW_START, SPLASH, SPLASH_FIRST, SPLASH_TITLE, STARTING, WINDOWED_FIRST,
    WINDOWED_GAME, FakeTile, tile_for,
)

KD_REEMITTED_PAD = 'kasual-vpad'
_PAD_SEARCH_INTERVAL_MS = 500
_PYTHON_SIGNAL_HANDLERS_RUN_EVERY_MS = 200
_LAUNCH_WATCH_INTERVAL_S = 0.5
_LAUNCH_EXIT_WAIT_S = 5.0
_LAUNCHER_SIZE = (720, 420)
_WINDOWED_GAME_SIZE = (960, 540)
_WINDOWED_FOR_MS = 5000
_LAUNCHER_LATE_BY_MS = 8000
_GAME_LATE_BY_MS = 3000
_SPLASH_SIZE = (480, 270)
_SPLASH_FOR_MS = 3000
_PRESSED = 1


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _start_detached_launch(mode: str) -> int:
    read_end, write_end = os.pipe()
    if os.fork() == 0:
        os.close(read_end)
        os.setsid()
        launch_pid = os.fork()
        if launch_pid:
            os.write(write_end, str(launch_pid).encode())
            os._exit(0)
        os.close(write_end)
        os.execv(sys.executable, [sys.executable, str(APP_SCRIPT), LAUNCH_ROLE, mode])
    os.close(write_end)
    launch_pid = int(os.read(read_end, 32))
    os.close(read_end)
    os.wait()
    return launch_pid


def _end_launch(launch_pid: int) -> None:
    if _alive(launch_pid):
        os.kill(launch_pid, signal.SIGTERM)
    deadline = time.monotonic() + _LAUNCH_EXIT_WAIT_S
    while _alive(launch_pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    sys.exit(0)


def run_as_tile(mode: str) -> int:
    launch_pid = _start_detached_launch(mode)
    signal.signal(signal.SIGTERM, lambda *_: _end_launch(launch_pid))
    while _alive(launch_pid):
        time.sleep(_LAUNCH_WATCH_INTERVAL_S)
    return 0


def _find_reemitted_pad() -> InputDevice | None:
    for path in list_devices():
        try:
            device = InputDevice(path)
        except OSError:
            continue
        if device.name == KD_REEMITTED_PAD:
            return device
        device.close()
    return None


class PadReader:
    def __init__(self, on_confirm: Callable[[], None], on_back: Callable[[], None]) -> None:
        self._on_confirm = on_confirm
        self._on_back = on_back
        self._device: InputDevice | None = None
        self._notifier: QSocketNotifier | None = None
        self._search = QTimer()
        self._search.setInterval(_PAD_SEARCH_INTERVAL_MS)
        self._search.timeout.connect(self._attach)
        self._search.start()
        self._attach()

    def _attach(self) -> None:
        if self._device is not None:
            return
        self._device = _find_reemitted_pad()
        if self._device is None:
            return
        self._notifier = QSocketNotifier(self._device.fd, QSocketNotifier.Type.Read)
        self._notifier.activated.connect(self._read)

    def _read(self) -> None:
        try:
            events = list(self._device.read())
        except BlockingIOError:
            return
        except OSError:
            self._detach()
            return
        for event in events:
            if event.type != ecodes.EV_KEY or event.value != _PRESSED:
                continue
            if event.code == ecodes.BTN_SOUTH:
                self._on_confirm()
            elif event.code == ecodes.BTN_EAST:
                self._on_back()

    def _detach(self) -> None:
        self._notifier.setEnabled(False)
        self._notifier = None
        self._device.close()
        self._device = None


class _Screen(QWidget):
    closed = pyqtSignal()

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
        self.closed.emit()


def _screen_text(title: str, subtitle: str, point_size: int) -> _Screen:
    window = _Screen()
    window.setWindowTitle(title)
    window.setStyleSheet('background: #101820; color: #f2aa4c;')
    layout = QVBoxLayout(window)
    for text, size in ((title, point_size), (subtitle, point_size // 2)):
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setFont(QFont('sans', size))
        layout.addWidget(label)
    return window


def _launcher_window() -> _Screen:
    window = _screen_text(LAUNCHER_TITLE, 'Press A to play', 32)
    window.resize(*_LAUNCHER_SIZE)
    return window


def _splash_window() -> _Screen:
    window = _screen_text(SPLASH_TITLE, 'Loading…', 24)
    window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    window.resize(*_SPLASH_SIZE)
    return window


def _game_window() -> _Screen:
    window = _screen_text(GAME_TITLE, 'Title screen', 72)
    window.resize(*_WINDOWED_GAME_SIZE)
    return window


class FakeLaunch:
    def __init__(self, tile: FakeTile) -> None:
        self._tile = tile
        self._mode = tile.mode
        self._state = {'stage': STARTING, 'mode': self._mode, 'pid': os.getpid(),
                       'platform': QApplication.platformName(),
                       'presses_with_focus': 0, 'presses_without_focus': 0,
                       'games_quit': 0, 'backs_without_focus': 0,
                       'focused_window': None}
        self._splash = _splash_window()
        self._launcher = _launcher_window()
        self._game = _game_window()
        self._pad = PadReader(self._on_confirm, self._on_back)
        self._launcher.closed.connect(self._quit_unless_playing)
        self._game.closed.connect(QApplication.quit)
        QApplication.instance().focusWindowChanged.connect(self._on_focus_window_changed)
        self._publish()
        if self._mode == SLOW_START:
            QTimer.singleShot(_LAUNCHER_LATE_BY_MS, self._show_launcher)
        elif self._mode == SPLASH_FIRST:
            self._show_splash()
        else:
            self._show_launcher()

    def _on_focus_window_changed(self, window: QWindow | None) -> None:
        self._state['focused_window'] = window.title() if window else None
        self._publish()

    def _show_splash(self) -> None:
        self._state['stage'] = SPLASH
        self._splash.show()
        self._publish()
        QTimer.singleShot(_SPLASH_FOR_MS, self._replace_the_splash_with_the_launcher)

    def _replace_the_splash_with_the_launcher(self) -> None:
        self._show_launcher()
        self._splash.close()

    def _show_launcher(self) -> None:
        self._state['stage'] = LAUNCHER
        self._launcher.show()
        self._publish()

    def _on_confirm(self) -> None:
        if self._state['stage'] != LAUNCHER:
            return
        if not self._launcher.isActiveWindow():
            self._state['presses_without_focus'] += 1
            self._publish()
            return
        self._state['presses_with_focus'] += 1
        if self._mode == WINDOWED_FIRST:
            self._show_windowed_then_fullscreen()
        elif self._mode == SLOW_START:
            self._load_then_go_fullscreen()
        else:
            self._show_fullscreen()
        if self._mode != LAUNCHER_STAYS:
            self._launcher.close()
        self._publish()

    def _on_back(self) -> None:
        if self._mode != LAUNCHER_STAYS or self._state['stage'] != GAME:
            return
        if not self._game.isActiveWindow():
            self._state['backs_without_focus'] += 1
            self._publish()
            return
        self._game.hide()
        self._state['stage'] = LAUNCHER
        self._state['games_quit'] += 1
        self._launcher.raise_()
        self._launcher.activateWindow()
        self._publish()

    def _quit_unless_playing(self) -> None:
        if self._state['stage'] == LAUNCHER:
            QApplication.quit()

    def _load_then_go_fullscreen(self) -> None:
        self._state['stage'] = LOADING
        QTimer.singleShot(_GAME_LATE_BY_MS, self._go_fullscreen)

    def _show_windowed_then_fullscreen(self) -> None:
        self._state['stage'] = WINDOWED_GAME
        self._game.show()
        QTimer.singleShot(_WINDOWED_FOR_MS, self._go_fullscreen)

    def _go_fullscreen(self) -> None:
        self._show_fullscreen()
        self._publish()

    def _show_fullscreen(self) -> None:
        self._state['stage'] = GAME
        self._game.showFullScreen()

    def _publish(self) -> None:
        target = self._tile.state_file()
        partial = target.with_suffix('.tmp')
        partial.write_text(json.dumps(self._state))
        partial.replace(target)


def run_launch(tile: FakeTile) -> int:
    app = QApplication([tile.app_id])
    app.setApplicationName(tile.app_id)
    app.setDesktopFileName(tile.app_id)
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    lets_python_handle_signals = QTimer()
    lets_python_handle_signals.start(_PYTHON_SIGNAL_HANDLERS_RUN_EVERY_MS)
    launch = FakeLaunch(tile)
    code = app.exec()
    del launch
    return code


def main() -> int:
    role, mode = sys.argv[1], sys.argv[2]
    return run_launch(tile_for(mode)) if role == LAUNCH_ROLE else run_as_tile(mode)


if __name__ == '__main__':
    sys.exit(main())
