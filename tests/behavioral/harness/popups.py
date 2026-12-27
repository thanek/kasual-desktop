"""The popups the desktop environment shows for notifications, and the steps against them."""

from __future__ import annotations

import subprocess
import sys
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report

if TYPE_CHECKING:
    from tests.behavioral.harness.window_source import WindowSource

NORMAL   = 'normal'
CRITICAL = 'critical'

POP_UP_OVER_KD = sys.platform != 'win32'

_POLL_S = 0.2
_IDLE_ENOUGH_TO_KEEP_A_POPUP_WAITING_S = 2.0
_IDLE_CLOCK_SLACK_S = 0.5


class PopupSource(Protocol):
    history: list[dict]

    def is_available(self) -> bool: ...
    def on_screen(self) -> list[str]: ...
    def waiting(self) -> list[str]: ...
    def keyboard_and_mouse_idle_s(self) -> float | None: ...


def build_popup_source(sent: SentNotifications, windows: WindowSource) -> PopupSource | None:
    if sys.platform == 'win32':
        from tests.behavioral.harness.sources.windows_popups import WindowsPopupSource
        return WindowsPopupSource()
    from infrastructure.linux.compositor import Compositor, detect_compositor
    compositor = detect_compositor()
    if compositor is Compositor.KDE:
        from tests.behavioral.harness.sources.plasma_popups import PlasmaPopupSource
        return PlasmaPopupSource(sent, windows)
    if compositor is Compositor.GNOME:
        from tests.behavioral.harness.sources.gnome_popups import GnomePopupSource
        return GnomePopupSource()
    if compositor is Compositor.CINNAMON:
        from tests.behavioral.harness.sources.cinnamon_popups import CinnamonPopupSource
        return CinnamonPopupSource()
    if compositor in (Compositor.SWAY, Compositor.HYPRLAND, Compositor.LABWC, Compositor.WAYFIRE):
        from tests.behavioral.harness.sources.daemon_popups import DaemonPopupSource
        return DaemonPopupSource(sent)
    return None


class SentNotifications:
    def __init__(self) -> None:
        self._summaries: dict[int, str] = {}

    def summaries(self) -> dict[int, str]:
        return dict(self._summaries)

    def send(self, summary: str, urgency: str) -> None:
        if sys.platform == 'win32':
            from tests.behavioral.harness.sources.windows_popups import send_toast
            tag = len(self._summaries) + 1
            send_toast(tag, summary, lasting=urgency == CRITICAL)
            self._summaries[tag] = summary
            return
        sent = subprocess.run(
            ['notify-send', '--print-id', '--app-name=Kasual behavioral tests',
             f'--urgency={urgency}', summary, 'sent by the behavioral tests'],
            capture_output=True, text=True, check=True)
        self._summaries[int(sent.stdout.strip())] = summary

    def withdraw(self) -> None:
        if sys.platform == 'win32':
            from tests.behavioral.harness.sources.windows_popups import withdraw_toasts
            withdraw_toasts()
            return
        for sent_id in self._summaries:
            subprocess.run(
                ['gdbus', 'call', '--session', '--dest', 'org.freedesktop.Notifications',
                 '--object-path', '/org/freedesktop/Notifications', '--method',
                 'org.freedesktop.Notifications.CloseNotification', str(sent_id)],
                capture_output=True)


def _wait_until(condition: Callable[[], bool], timeout_s: float, description: str) -> bool:
    deadline = time.monotonic() + timeout_s
    with progress.waiting(description, timeout_s) as bar:
        while not condition():
            if time.monotonic() >= deadline:
                return False
            bar.tick()
            time.sleep(_POLL_S)
    return True


def expect_no_popup(popups: PopupSource, when: str) -> None:
    def nothing_shown_or_waiting() -> bool:
        return not popups.on_screen() and not popups.waiting()

    what = f'no popup on screen or waiting {when}'
    if _wait_until(nothing_shown_or_waiting, timeouts.POPUP, what):
        report(what, 'PASS')
        return
    report(what, 'FAIL', _seen(popups))
    raise ScenarioAborted('popups are in the way')


def expect_popup(popups: PopupSource, summary: str) -> None:
    if _wait_until(lambda: summary in popups.on_screen(), timeouts.POPUP,
                   f'{summary!r} popping up'):
        report(f'{summary!r} popped up', 'PASS')
        return
    report(f'{summary!r} popped up', 'FAIL', f'{_seen(popups)} — is Do Not Disturb on?')
    raise ScenarioAborted(f'{summary!r} never popped up')


def expect_popup_pending(popups: PopupSource, summary: str) -> None:
    def pending() -> bool:
        return summary in popups.on_screen() or summary in popups.waiting()

    pends = _wait_until(pending, timeouts.POPUP, f'{summary!r} on screen or waiting')
    report(f'{summary!r} is on screen or waits its turn', 'PASS' if pends else 'FAIL',
           '' if pends else _seen(popups))


def expect_popup_expires(popups: PopupSource, summary: str) -> None:
    what = f'{summary!r} left on its own'
    started = time.monotonic()
    if not _wait_until(lambda: summary not in popups.on_screen(), timeouts.POPUP_EXPIRES,
                       f'{summary!r} to leave on its own'):
        report(what, 'FAIL', f'still on screen after {timeouts.POPUP_EXPIRES:.0f}s')
        return
    report(what, 'PASS', f'after {time.monotonic() - started:.1f}s')


def expect_popup_stays(popups: PopupSource, summary: str) -> None:
    what = f'{summary!r} stayed on screen'
    started = time.monotonic()
    if _wait_until(lambda: summary not in popups.on_screen(), timeouts.POPUP_STAYS,
                   f'{summary!r} staying on screen'):
        report(what, 'FAIL', f'gone after {time.monotonic() - started:.1f}s')
        return
    report(what, 'PASS', f'for {timeouts.POPUP_STAYS:.0f}s')


def _seen(popups: PopupSource) -> str:
    return f'on screen: {popups.on_screen()}, waiting: {popups.waiting()}'


class HandsOff:
    def __init__(self, popups: PopupSource) -> None:
        self._popups = popups
        self._since: float | None = None

    def await_idle(self) -> None:
        what = 'the mouse and the keyboard are left alone'
        if self._popups.keyboard_and_mouse_idle_s() is None:
            report(what, 'INFO', 'not read: this desktop times its popups out on its own clock')
            return
        if not _wait_until(self._idle_enough, timeouts.HANDS_OFF, f'{what} — hands off, please'):
            report(what, 'FAIL', 'they are in use — let go of them and run again')
            raise ScenarioAborted(what)
        self._since = time.monotonic()
        report(what, 'PASS')

    def expect_kept(self) -> None:
        if self._since is None:
            return
        what = 'no input reached the desktop meanwhile'
        untouched_for = time.monotonic() - self._since
        if self._popups.keyboard_and_mouse_idle_s() + _IDLE_CLOCK_SLACK_S >= untouched_for:
            report(what, 'PASS', f'{untouched_for:.1f}s')
            return
        report(what, 'FAIL', 'the mouse or the keyboard was used — run again, hands off')
        raise ScenarioAborted('input hides popups by itself, so this run proves nothing')

    def _idle_enough(self) -> bool:
        return (self._popups.keyboard_and_mouse_idle_s()
                >= _IDLE_ENOUGH_TO_KEEP_A_POPUP_WAITING_S)
