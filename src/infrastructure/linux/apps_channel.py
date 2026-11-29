"""Hands the pad to the bundled app in front, over the session bus, once it has attached."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from domain.input.frame_batcher import FrameBatcher
from domain.shared.event_emitter import Unsubscribe
from kasual_kit.kasual_bus import APPS_INTERFACE, APPS_PATH, PAD_FRAME_SIGNAL, SERVICE
from kasual_kit.pad_frame import PadFrame

logger = logging.getLogger(__name__)

PROTOCOL_VERSION = 1


@pyqtClassInfo("D-Bus Interface", APPS_INTERFACE)
class AppsChannel(QObject):
    def __init__(
        self,
        on_app_frame: Callable[[Callable[[PadFrame], None]], Unsubscribe],
        foreground_pid: Callable[[], int | None],
        parent: QObject | None = None,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(parent)
        self._foreground_pid = foreground_pid
        self._now = now
        self._bus = QDBusConnection.sessionBus()
        self._attached: dict[int, str] = {}
        self._batcher = FrameBatcher()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._send_due_motion)
        self._unsubscribe = on_app_frame(self._queue)
        self._publish()

    def _publish(self) -> None:
        published = (
            self._bus.registerObject(APPS_PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)
            and self._bus.registerService(SERVICE)
        )
        if published:
            logger.info("Apps channel published (%s %s)", SERVICE, APPS_PATH)
        else:
            logger.warning("Apps channel unavailable: %s", self._bus.lastError().message())

    @pyqtSlot(str, QDBusMessage, result=str)
    def Attach(self, app_id: str, message: QDBusMessage) -> str:
        sender = message.service()
        pid = self._bus.interface().servicePid(sender).value()
        self._attached[pid] = sender
        logger.info("App %s attached as %s (pid %s)", app_id, sender, pid)
        return json.dumps({"version": PROTOCOL_VERSION})

    def _queue(self, frame: PadFrame) -> None:
        ready = self._batcher.add(frame, self._now())
        if ready is not None:
            self._send(ready)
            return
        due_in = self._batcher.due_in(self._now())
        if due_in is not None and not self._timer.isActive():
            self._timer.start(max(1, round(due_in * 1000)))

    def _send_due_motion(self) -> None:
        ready = self._batcher.take(self._now())
        if ready is not None:
            self._send(ready)

    def _send(self, frame: PadFrame) -> None:
        target = self._attached.get(self._foreground_pid())
        if target is None:
            return
        message = QDBusMessage.createTargetedSignal(target, APPS_PATH, APPS_INTERFACE, PAD_FRAME_SIGNAL)
        message.setArguments([frame.to_json()])
        self._bus.send(message)
