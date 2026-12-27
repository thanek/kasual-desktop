"""Windows toasts: sent as PowerShell, read off the shell's own toast window."""

from __future__ import annotations

import subprocess
import time
from xml.sax.saxutils import escape

_GROUP = 'kasual-behavioral-tests'
_POWERSHELL = r'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
_TOASTS = '[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]'
_XML = '[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom,ContentType=WindowsRuntime]'
_LASTING = ' scenario="reminder"'
_LASTING_NEEDS_A_BUTTON = '<actions><action content="OK" arguments="ok"/></actions>'


def _run(script: str) -> None:
    subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script],
                   capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)


def _quoted(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def send_toast(tag: int, summary: str, lasting: bool) -> None:
    content = (f'<toast{_LASTING if lasting else ""}><visual><binding template="ToastGeneric">'
               f'<text>{escape(summary)}</text><text>sent by the behavioral tests</text>'
               f'</binding></visual>{_LASTING_NEEDS_A_BUTTON if lasting else ""}</toast>')
    _run(f'$ErrorActionPreference = "Stop"; $manager = {_TOASTS}; $null = {_XML}; '
         f'$xml = New-Object Windows.Data.Xml.Dom.XmlDocument; $xml.LoadXml({_quoted(content)}); '
         f'$toast = New-Object Windows.UI.Notifications.ToastNotification $xml; '
         f'$toast.Tag = "{tag}"; $toast.Group = "{_GROUP}"; '
         f'$manager::CreateToastNotifier({_quoted(_POWERSHELL)}).Show($toast)')


def withdraw_toasts() -> None:
    _run(f'$manager = {_TOASTS}; $manager::History.RemoveGroup("{_GROUP}", {_quoted(_POWERSHELL)})')


class WindowsPopupSource:
    def __init__(self) -> None:
        self.history: list[dict] = []

    def is_available(self) -> bool:
        from infrastructure.windows.notifications.toasts import toast_windows
        toast_windows()
        return True

    def on_screen(self) -> list[str]:
        from infrastructure.windows.notifications.toasts import toast_windows
        shown = [title for window in toast_windows() for title in window.titles()]
        if not self.history or self.history[-1]['on_screen'] != shown:
            self.history.append({'at': time.time(), 'on_screen': shown})
        return shown

    def waiting(self) -> list[str]:
        return []

    def keyboard_and_mouse_idle_s(self) -> float | None:
        return None
