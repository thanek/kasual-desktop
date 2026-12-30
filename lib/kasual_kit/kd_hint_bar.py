"""An app's hint bar drawn by Kasual Desktop, in its own style, over the app in front."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from PyQt6.QtCore import QObject
from PyQt6.QtDBus import QDBusConnection, QDBusMessage, QDBusServiceWatcher

from kasual_kit.hints import ButtonHint, Hints
from kasual_kit.kasual_bus import (
    APPS_INTERFACE, APPS_PATH, HIDE_HINTS_METHOD, KEYS_USED_METHOD, SERVICE, SHOW_HINTS_METHOD,
)
from kasual_kit.pad_controls import PadFamily


class KasualDesktopHintBar(QObject):
    def __init__(self, translate: Callable[[str], str], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._translate = translate
        self._bus = QDBusConnection.sessionBus()
        self._hints: Hints | None = None
        self._visible = True
        self._sent: str | None = None
        self._kasual_desktop_appearing = QDBusServiceWatcher(
            SERVICE, self._bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self,
        )
        self._kasual_desktop_appearing.serviceRegistered.connect(self._resend)

    def show_hints(self, hints: Hints) -> None:
        self._hints = hints
        self._send()

    def use_family(self, family: PadFamily) -> None:
        pass

    def keys_used(self) -> None:
        self._bus.send(QDBusMessage.createMethodCall(SERVICE, APPS_PATH, APPS_INTERFACE, KEYS_USED_METHOD))

    def pad_used(self) -> None:
        pass

    def setVisible(self, visible: bool) -> None:
        self._visible = visible
        self._send()

    def isVisible(self) -> bool:
        return self._visible

    def _resend(self, *_service: str) -> None:
        self._sent = None
        self._send()

    def _send(self) -> None:
        if self._visible and self._hints is not None:
            self._call(SHOW_HINTS_METHOD, self._translated(self._hints).to_json())
        else:
            self._call(HIDE_HINTS_METHOD)

    def _call(self, method: str, *arguments: str) -> None:
        said = f"{method}{arguments}"
        if said == self._sent:
            return
        self._sent = said
        call = QDBusMessage.createMethodCall(SERVICE, APPS_PATH, APPS_INTERFACE, method)
        call.setArguments(list(arguments))
        self._bus.send(call)

    def _translated(self, hints: Hints) -> Hints:
        def label(hint: ButtonHint) -> ButtonHint:
            return replace(hint, label=self._translate(hint.label))

        return replace(
            hints,
            overlay=label(hints.overlay) if hints.overlay else None,
            actions=tuple(map(label, hints.actions)),
            bumpers=tuple(map(label, hints.bumpers)),
            triggers=tuple(map(label, hints.triggers)),
            nav_label=self._translate(hints.nav_label),
            adjust_label=self._translate(hints.adjust_label),
        )
