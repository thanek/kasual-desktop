"""A NotificationSource whose notifications arrive on a worker thread and reach subscribers on the GUI thread."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtSignal

from domain.notifications.notification import Notification
from domain.notifications.source import NotificationSource
from domain.shared.event_emitter import EventEmitter, Unsubscribe
from infrastructure.common.qt._meta import ProtocolQtMeta


class WorkerThreadNotificationSource(QObject, NotificationSource, metaclass=ProtocolQtMeta):
    _arrived = pyqtSignal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._emitter: EventEmitter[Notification] = EventEmitter()
        self._arrived.connect(self._deliver_on_gui_thread)

    def on_notification(
        self, handler: Callable[[Notification], None]
    ) -> Unsubscribe:
        return self._emitter.subscribe(handler)

    def _publish(self, notification: Notification) -> None:
        self._arrived.emit(notification)

    def _deliver_on_gui_thread(self, notification: Notification) -> None:
        # PyQt cannot weak-reference the slotted EventEmitter, so a method of this QObject relays.
        self._emitter.emit(notification)
