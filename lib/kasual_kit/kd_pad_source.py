"""Pad frames from Kasual Desktop, which holds the pad and hands it to the app in front."""

from __future__ import annotations

import logging
from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtDBus import (
    QDBusConnection, QDBusMessage, QDBusPendingCallWatcher, QDBusPendingReply,
    QDBusServiceWatcher,
)

from kasual_kit.kasual_bus import APPS_INTERFACE, APPS_PATH, PAD_FRAME_SIGNAL, SERVICE
from kasual_kit.pad_frame import PadFrame

logger = logging.getLogger(__name__)


class KasualDesktopPadSource(QObject):
    def __init__(self, app_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._app_id = app_id
        self._bus = QDBusConnection.sessionBus()
        self._handlers: list[Callable[[PadFrame], None]] = []
        self._kasual_desktop_appearing = QDBusServiceWatcher(
            SERVICE, self._bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self,
        )
        self._kasual_desktop_appearing.serviceRegistered.connect(self._attach)

    def on_frame(self, handler: Callable[[PadFrame], None]) -> None:
        self._handlers.append(handler)

    def start(self) -> None:
        self._bus.connect(SERVICE, APPS_PATH, APPS_INTERFACE, PAD_FRAME_SIGNAL, self._receive)
        self._attach()

    def _attach(self, *_service: str) -> None:
        call = QDBusMessage.createMethodCall(SERVICE, APPS_PATH, APPS_INTERFACE, "Attach")
        call.setArguments([self._app_id])
        pending = QDBusPendingCallWatcher(self._bus.asyncCall(call), self)
        pending.finished.connect(self._report_attach)

    @staticmethod
    def _report_attach(pending: QDBusPendingCallWatcher) -> None:
        reply = QDBusPendingReply(pending)
        if reply.isError():
            logger.warning("Kasual Desktop did not take the pad attach: %s", reply.error().message())
        pending.deleteLater()

    @pyqtSlot(str)
    def _receive(self, frame_json: str) -> None:
        frame = PadFrame.from_json(frame_json)
        for handler in self._handlers:
            handler(frame)
