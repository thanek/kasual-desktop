from __future__ import annotations

import json
import time
from typing import Protocol

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import report

_GNOME_HELPER = ('org.consoledesktop.GnomeHelper', '/org/consoledesktop/GnomeHelper',
                 'org.consoledesktop.GnomeHelper')
_CINNAMON_HELPER = ('org.consoledesktop.CinnamonHelper', '/org/consoledesktop/CinnamonHelper',
                    'org.consoledesktop.CinnamonHelper')
_KD_DESKTOP_TITLE = 'Kasual Desktop'
_POLL_S = 0.2
_STEP = 'no desktop bar over KD under the {what}'
_NO_WAY_TO_PUT_BARS_AWAY = 'this desktop offers no way to put its bars away'
_KWIN_CANNOT_HIDE_PANELS = "KWin lets no script hide Plasma's panels, only fade them out"


class DesktopBarSource(Protocol):
    def shown(self) -> list[str]: ...


def _answer(target: tuple[str, str, str], method: str) -> dict:
    reply = QDBusConnection.sessionBus().call(QDBusMessage.createMethodCall(*target, method))
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        raise RuntimeError(f'{target[0]}.{method}: {reply.errorMessage()}')
    return json.loads(reply.arguments()[0])


def bars_over_kd(shell_state: dict) -> list[str]:
    desktops = [w['frame'] for w in shell_state['stack']
                if w['wm_class'] == shell_state['appClass'] and w['title'] == _KD_DESKTOP_TITLE]
    return [bar['name'] for bar in shell_state['panels']
            if bar['visible'] and any(_overlap(bar, desktop) for desktop in desktops)]


def _overlap(a: dict, b: dict) -> bool:
    return (a['x'] < b['x'] + b['width'] and b['x'] < a['x'] + a['width']
            and a['y'] < b['y'] + b['height'] and b['y'] < a['y'] + a['height'])


class _GnomeBars:
    def shown(self) -> list[str]:
        return bars_over_kd(_answer(_GNOME_HELPER, 'Debug'))


class _CinnamonPanels:
    def shown(self) -> list[str]:
        return [] if _answer(_CINNAMON_HELPER, 'Panels')['hidden'] else ['panels']


def build_desktop_bar_source() -> DesktopBarSource | None:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    compositor = detect_compositor()
    if compositor is Compositor.GNOME:
        return _GnomeBars()
    if compositor is Compositor.CINNAMON:
        return _CinnamonPanels()
    return None


def check_none_over_kd(what: str) -> None:
    step = _STEP.format(what=what)
    source = build_desktop_bar_source()
    if source is None:
        report(step, 'SKIP', _why_no_source())
        return
    shown = _shown_after_waiting(source, step)
    report(step, 'FAIL' if shown else 'PASS', f'still on screen: {", ".join(shown)}' if shown else '')


def _shown_after_waiting(source: DesktopBarSource, step: str) -> list[str]:
    deadline = time.monotonic() + timeouts.CEDE
    with progress.waiting(step, timeouts.CEDE) as bar:
        while (shown := source.shown()) and time.monotonic() < deadline:
            bar.tick()
            time.sleep(_POLL_S)
    return shown


def _why_no_source() -> str:
    from infrastructure.linux.compositor import Compositor, detect_compositor
    if detect_compositor() is Compositor.KDE:
        return _KWIN_CANNOT_HIDE_PANELS
    return _NO_WAY_TO_PUT_BARS_AWAY
