"""Pad frames from Kasual Desktop, which holds the pad and hands it to the app in front."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtDBus import (
    QDBusConnection, QDBusMessage, QDBusPendingCallWatcher, QDBusPendingReply,
    QDBusServiceWatcher,
)

from kasual_kit.kasual_bus import (
    APPS_INTERFACE, APPS_PATH, PAD_CHANGED_SIGNAL, PAD_FRAME_SIGNAL, PAD_HOLDER_SIGNAL, SERVICE,
)
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame

logger = logging.getLogger(__name__)


class KasualDesktopPadSource(QObject):
    def __init__(self, app_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._app_id = app_id
        self._bus = QDBusConnection.sessionBus()
        self._handlers: list[Callable[[PadFrame], None]] = []
        self._family_handlers: list[Callable[[PadFamily], None]] = []
        self._in_front_handlers: list[Callable[[bool], None]] = []
        self._fed_handlers: list[Callable[[bool], None]] = []
        self._kasual_desktop_appearing = QDBusServiceWatcher(
            SERVICE, self._bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self,
        )
        self._kasual_desktop_appearing.serviceRegistered.connect(self._attach)

    def on_frame(self, handler: Callable[[PadFrame], None]) -> None:
        self._handlers.append(handler)

    def on_family(self, handler: Callable[[PadFamily], None]) -> None:
        self._family_handlers.append(handler)

    def on_kasual_desktop_in_front(self, handler: Callable[[bool], None]) -> None:
        self._in_front_handlers.append(handler)

    def on_fed(self, handler: Callable[[bool], None]) -> None:
        self._fed_handlers.append(handler)

    def start(self) -> None:
        self._bus.connect(SERVICE, APPS_PATH, APPS_INTERFACE, PAD_FRAME_SIGNAL, self._receive)
        self._bus.connect(SERVICE, APPS_PATH, APPS_INTERFACE, PAD_CHANGED_SIGNAL, self._receive_pad)
        self._bus.connect(SERVICE, APPS_PATH, APPS_INTERFACE, PAD_HOLDER_SIGNAL, self._receive_holder)
        self._attach()

    def _attach(self, *_service: str) -> None:
        call = QDBusMessage.createMethodCall(SERVICE, APPS_PATH, APPS_INTERFACE, "Attach")
        call.setArguments([self._app_id])
        pending = QDBusPendingCallWatcher(self._bus.asyncCall(call), self)
        pending.finished.connect(self._report_attach)

    def _report_attach(self, pending: QDBusPendingCallWatcher) -> None:
        reply = QDBusPendingReply(pending)
        pending.deleteLater()
        if reply.isError():
            logger.warning("Kasual Desktop did not take the pad attach: %s", reply.error().message())
            return
        self._receive_attach_answer(reply.argumentAt(0))

    def _receive_attach_answer(self, answer_json: str) -> None:
        answer = json.loads(answer_json)
        self._announce_family(answer.get("pad_family"))
        fed = bool(answer.get("feeds_pad", False))
        for handler in self._fed_handlers:
            handler(fed)

    @pyqtSlot(str)
    def _receive_holder(self, holder_json: str) -> None:
        in_front = bool(json.loads(holder_json).get("kasual_desktop_holds_it", False))
        for handler in self._in_front_handlers:
            handler(in_front)

    @pyqtSlot(str)
    def _receive_pad(self, pad_json: str) -> None:
        self._announce_family(json.loads(pad_json).get("pad_family"))

    def _announce_family(self, name: str | None) -> None:
        if name not in PadFamily.__members__.values():
            return
        for handler in self._family_handlers:
            handler(PadFamily(name))

    @pyqtSlot(str)
    def _receive(self, frame_json: str) -> None:
        frame = PadFrame.from_json(frame_json)
        for handler in self._handlers:
            handler(frame)
